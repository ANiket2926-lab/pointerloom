"""X11 input and user takeover. No root access, clipboard or keymap changes."""

from __future__ import annotations

from contextlib import closing
import select
import struct

from Xlib import X, XK
from Xlib.display import Display
from Xlib.ext import xinput as xi, xtest

from ..capture.displays_linux import require_x11
from .events import OSEvent

KEY_NAMES = {
    "return": "Return",
    "escape": "Escape",
    "delete": "BackSpace",
    "forwarddelete": "Delete",
    "tab": "Tab",
    "left": "Left",
    "up": "Up",
    "down": "Down",
    "right": "Right",
    "space": "space",
    "home": "Home",
    "end": "End",
    "pageup": "Prior",
    "pagedown": "Next",
    "help": "Help",
    "capslock": "Caps_Lock",
    "cmd": "Super_L",
    "option": "Alt_L",
    "control": "Control_L",
    "shift": "Shift_L",
    "rightcmd": "Super_R",
    "rightoption": "Alt_R",
    "rightcontrol": "Control_R",
    "rightshift": "Shift_R",
    **{f"f{i}": f"F{i}" for i in range(1, 13)},
}
SPECIAL = {"volumeup": 0x1008FF13, "volumedown": 0x1008FF11, "mute": 0x1008FF12}
BUTTONS = {"left": 1, "middle": 2, "right": 3}
MODS = X.ShiftMask | X.ControlMask | X.Mod1Mask | X.Mod4Mask | X.Mod5Mask


def subscribe(d):
    """Negotiate XI 2.1+ for source ids on raw events, even during grabs."""
    if not d.has_extension(xi.extname):
        raise RuntimeError("XInput2 is required for user takeover")
    opcode = d.display.get_extension_major(xi.extname)
    version = xi.XIQueryVersion(display=d.display, opcode=opcode, major_version=2, minor_version=2)
    if (version.major_version, version.minor_version) < (2, 1):
        raise RuntimeError("XInput 2.1 or newer is required")
    synthetic = {
        dev.deviceid
        for dev in d.xinput_query_device(xi.AllDevices).devices
        if dev.name in {"Virtual core XTEST pointer", "Virtual core XTEST keyboard"}
    }
    escape = d.keysym_to_keycode(XK.XK_Escape)
    if not escape:
        raise RuntimeError("No Escape key in this keyboard layout")
    errors = []
    d.set_error_handler(lambda err, request: errors.append(err))
    mask = xi.RawKeyPressMask | xi.RawButtonPressMask | xi.RawMotionMask
    d.screen().root.xinput_select_events([(xi.AllMasterDevices, mask)])
    d.sync()
    if errors:
        raise RuntimeError(f"XInput event subscription failed: {errors[0]}")
    return opcode, synthetic, escape


def process_raw(monitor, kind, data, synthetic, escape):
    # XI2 wire prefix after the 10-byte GenericEvent header, native byte order.
    _, _, detail, source = struct.unpack_from("=HIIH", data)
    if source in synthetic:
        return
    if kind == xi.RawKeyPress:
        from .interrupt import ESC_KEYCODE

        monitor.handle("key_down", ESC_KEYCODE if detail == escape else None, False)
    elif kind == xi.RawButtonPress:
        monitor.handle("scroll" if 4 <= detail <= 7 else "mouse_down", None, False)
    elif kind == xi.RawMotion:
        monitor.handle("mouse_move", None, False)


def run_monitor(monitor):
    require_x11()
    with closing(Display()) as d:
        opcode, synthetic, escape = subscribe(d)
        monitor._ready.set()
        while not monitor._quit.is_set():
            if not d.pending_events() and not select.select([d], [], [], 0.06)[0]:
                continue
            while not monitor._quit.is_set() and d.pending_events():
                event = d.next_event()
                if getattr(event, "extension", None) == opcode and event.evtype in (
                    xi.RawKeyPress,
                    xi.RawButtonPress,
                    xi.RawMotion,
                ):
                    process_raw(monitor, event.evtype, event.data, synthetic, escape)


class LinuxBackend:
    name = "xtest"

    def __init__(self):
        require_x11()
        self.d = Display()
        self.root = self.d.screen().root
        self.down = {}
        self.errors = []
        self.d.set_error_handler(lambda err, request: self.errors.append(err))
        if not self.d.has_extension("XTEST"):
            self.close()
            raise RuntimeError("Drive requires the XTEST extension")

    def close(self):
        self.d.close()

    def _symbol(self, key):
        if len(key) == 1:
            return ord(key) if ord(key) <= 255 else 0x01000000 | ord(key)
        return SPECIAL.get(key) or XK.string_to_keysym(KEY_NAMES.get(key, ""))

    def _code(self, key):
        sym = self._symbol(key)
        code = self.d.keysym_to_keycode(sym) if sym else 0
        if not code:
            raise ValueError(f"Key unavailable on this X11 layout: {key!r}")
        return code

    def _text_keys(self, text):
        out = []
        for c in text:
            if c in "\n\t\r":
                out.append((self._code("tab" if c == "\t" else "return"), False))
                continue
            # Only levels 0/1 of group 1 can be entered with Shift alone.
            for code, level in self.d.keysym_to_keycodes(self._symbol(c)):
                if level in (0, 1) and c.isprintable():
                    out.append((code, bool(level)))
                    break
            else:
                raise ValueError(f"Character U+{ord(c):04X} is unavailable on this keyboard layout")
        return out

    def validate_text(self, text):
        if self.root.query_pointer().mask & (MODS | X.LockMask):
            raise RuntimeError("Release the modifiers and turn off Caps Lock before typing")
        self._text_keys(text)

    def _stroke(self, code, shift=False):
        modifier = self._code("shift") if shift else None
        if modifier:
            xtest.fake_input(self.d, X.KeyPress, modifier)
        try:
            xtest.fake_input(self.d, X.KeyPress, code)
            xtest.fake_input(self.d, X.KeyRelease, code)
        finally:
            if modifier:
                xtest.fake_input(self.d, X.KeyRelease, modifier)

    def post(self, e: OSEvent):
        if e.kind not in {"key_up", "mouse_up"} and not self.down and self.root.query_pointer().mask & MODS:
            raise RuntimeError("Release keyboard modifiers before using Drive")
        if e.kind in {"mouse_move", "mouse_drag"}:
            xtest.fake_input(self.d, X.MotionNotify, root=self.root, x=int(e.x), y=int(e.y))
        elif e.kind in {"mouse_up", "mouse_down"}:
            xtest.fake_input(self.d, X.ButtonPress if e.kind == "mouse_down" else X.ButtonRelease, BUTTONS[e.button])
        elif e.kind == "scroll":
            for delta, button in [(e.dy, 4 if e.dy > 0 else 5), (e.dx, 6 if e.dx > 0 else 7)]:
                for _ in range(abs(delta)):
                    xtest.fake_input(self.d, X.ButtonPress, button)
                    xtest.fake_input(self.d, X.ButtonRelease, button)
        elif e.kind == "key_down":
            code = self._code(e.key)
            self.down[e.key] = code
            xtest.fake_input(self.d, X.KeyPress, code)
        elif e.kind == "key_up":
            xtest.fake_input(self.d, X.KeyRelease, self.down.pop(e.key, None) or self._code(e.key))
        elif e.kind == "unicode":
            for code, shift in self._text_keys(e.text):
                self._stroke(code, shift)
        else:
            raise ValueError(f"Unknown X11 event {e.kind}")
        self.d.sync()
        if self.errors:
            raise RuntimeError(f"XTEST failed: {self.errors.pop(0)}")
