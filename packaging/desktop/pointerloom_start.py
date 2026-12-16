"""Portable entry point and a display-independent self-check."""

import os
import sys
from pathlib import Path

if sys.platform == "win32" and not getattr(sys, "frozen", False):
    here = Path(__file__).resolve().parent
    if (here / "tcl").is_dir():
        os.environ["TCL_LIBRARY"] = str(here / "tcl" / "tcl8.6")
        os.environ["TK_LIBRARY"] = str(here / "tcl" / "tk8.6")


def audio_runtime():
    # CFFI's sounddevice loader asks find_library even for a private copy.
    if sys.platform != "linux" or not getattr(sys, "frozen", False):
        return
    import ctypes.util

    lib = Path(sys._MEIPASS) / "libportaudio.so.2"
    if not lib.is_file():
        return
    saved = ctypes.util.find_library
    try:
        ctypes.util.find_library = lambda name: str(lib) if name == "portaudio" else saved(name)
        import sounddevice  # noqa: F401
    except (OSError, ImportError):
        pass
    finally:
        ctypes.util.find_library = saved


def check():
    import asyncio

    if sys.platform == "win32":
        from pointerloom._win32 import ensure_dpi_aware

        ensure_dpi_aware()
    import tkinter
    from pointerloom.desktop.session import DesktopRun, Request, EXAMPLE, SessionConfig, DEMO
    from pointerloom.desktop.ui import PROVIDERS
    from pointerloom.providers import get_provider
    from pointerloom.act.backend import make_input_backend
    from pointerloom.audio.stt import make_stt
    from pointerloom.desktop import view

    assert view.paint and tkinter.Tcl().eval("info patchlevel")
    for vendor, model in PROVIDERS.values():
        if vendor not in (DEMO, "instant"):
            get_provider(vendor + ":" + (model or "local-check"), SessionConfig())
    if sys.platform == "win32":
        from pointerloom.act import windows, interrupt_win
        from pointerloom.capture import displays_win

        assert windows.WindowsBackend and interrupt_win.run_hook and displays_win.list_displays
    else:
        from pointerloom.act import linux
        from pointerloom.desktop import portal

        assert linux.LinuxBackend and portal.screenshot
    assert make_input_backend(False).name == "dry-run"
    assert make_stt("whisper-local", SessionConfig())
    results = []
    job = DesktopRun(Request("demo", SessionConfig(provider=DEMO), image=EXAMPLE), lambda k, v: results.append((k, v)))
    status, detail = asyncio.run(job.run())
    actions = [v[0].verb for k, v in results if k == "action"]
    if status != "Preview" or actions != ["say", "move", "click", "type", "done"]:
        raise RuntimeError((status, detail, actions))
    print("Pointerloom offline check passed. Demo completed without real input.")
    try:
        import sounddevice

        print("PortAudio loaded", sounddevice.get_portaudio_version()[0])
    except Exception as exc:
        print("Optional microphone support unavailable:", exc)
    if "--screen-check" in sys.argv:
        from pointerloom.capture.backends import make_backend
        from pointerloom.capture.displays import pick_display
        from pointerloom.act.interrupt import UserInputMonitor
        from pointerloom.safety import KillSwitch

        display = pick_display()
        img = make_backend().grab(display, 1280)
        print("Screen capture OK", img.size)
        monitor = UserInputMonitor(KillSwitch()).start()
        try:
            if monitor.error:
                raise RuntimeError(monitor.error)
            print("Input monitor OK")
        finally:
            monitor.stop()
        root = tkinter.Tk()
        from pointerloom.desktop.ui import Desktop

        ui = Desktop(root)
        root.update()
        root.destroy()
        print("Window OK", bool(ui))


if __name__ == "__main__":
    audio_runtime()
    if "--self-test" in sys.argv:
        check()
    else:
        from pointerloom.desktop import main

        main()
