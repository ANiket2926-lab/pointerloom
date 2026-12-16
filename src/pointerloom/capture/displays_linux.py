"""Linux X11 geometry, in the same pixel space as MSS and XTEST."""

from contextlib import closing
import os

from ..types import DisplayGeometry


def require_x11():
    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        raise RuntimeError("Wayland session. Choose a screenshot for a preview or sign in to an X11 session for Drive.")
    if not os.environ.get("DISPLAY"):
        raise RuntimeError("No X11 display. Start Pointerloom in your desktop session.")


def list_displays():
    require_x11()
    import mss

    with mss.MSS() as screen:
        monitors = screen.monitors[1:]  # entry zero spans every screen
        main = next((i for i, m in enumerate(monitors) if m.get("is_primary")), 0)
        result = [
            DisplayGeometry(i + 1, m["left"], m["top"], m["width"], m["height"], 1.0, i == main)
            for i, m in enumerate(monitors)
            if m["width"] > 0 and m["height"] > 0
        ]
    return sorted(result, key=lambda d: (not d.is_main, d.x, d.y))


def cursor_position():
    require_x11()
    from Xlib.display import Display

    with closing(Display()) as display:
        point = display.screen().root.query_pointer()
        return float(point.root_x), float(point.root_y)


def check_desktop():
    rows = []
    try:
        if not list_displays():
            raise RuntimeError("No active monitors")
        cursor_position()
    except Exception as exc:
        return [("X11 display", "MISSING", str(exc))]
    rows.append(("X11 display", "ok", "MSS monitor discovery and pointer location"))
    from Xlib.display import Display
    from ..act.linux import subscribe

    try:
        with closing(Display()) as d:
            if not d.has_extension("XTEST"):
                raise RuntimeError("XTEST is unavailable")
            subscribe(d)
        rows.append(("X11 input", "ok", "XTEST and XInput2 available"))
    except Exception as exc:
        rows.append(("X11 input", "MISSING", str(exc)))
    try:
        import sounddevice  # noqa: F401

        rows.append(("Microphone", "installed", "PortAudio loaded, device not tested"))
    except Exception:
        rows.append(("Microphone", "optional", "Install PortAudio and the voice extra for microphone input"))
    return rows
