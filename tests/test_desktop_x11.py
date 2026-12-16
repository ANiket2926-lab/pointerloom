"""Opt-in test. Only run on a disposable virtual desktop such as Xvfb."""

import asyncio
import os
import sys

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or os.getenv("POINTERLOOM_TEST_VIRTUAL_X11") != "1", reason="needs an isolated Xvfb display"
)


def test_virtual_desktop_and_drive():
    from tkinter import Tk, Entry
    from pointerloom.capture.displays import list_displays
    from pointerloom.desktop.session import DesktopRun, Request, SessionConfig, OFFLINE
    from pointerloom.act.linux import LinuxBackend
    from pointerloom.act.executor import Executor
    from pointerloom.act.interrupt import UserInputMonitor
    from pointerloom.clock import SessionClock
    from pointerloom.commands import parse_line
    from pointerloom.safety import KillSwitch
    from pointerloom.types import Frame

    root = Tk()
    root.geometry("500x280+80+40")
    field = Entry(root)
    field.pack(fill="both", expand=True)
    root.update()
    root.focus_force()
    root.update()
    display = list_displays()[0]
    frame = Frame(b"", int(display.width_pt), int(display.height_pt), 0, display=display)
    ks = KillSwitch()
    mon = UserInputMonitor(ks).start()
    backend = LinuxBackend()
    executor = Executor(backend, SessionClock(), ks, True)
    try:
        assert not mon.error
        for line in ("click 200 100", 'type "Hello X11!"', "press backspace"):
            result = asyncio.run(executor.execute(parse_line(line), frame))
            assert not result.error
            root.update()
        assert field.get() == "Hello X11"
        assert not mon.user_events
        result = asyncio.run(executor.execute(parse_line('type "abcdefghijklmnopqrstuvwxyz🙂"'), frame))
        root.update()
        assert result.error and field.get() == "Hello X11"
        for approve in [False, True]:

            def emit(kind, data, allow=approve):
                if kind == "confirm":
                    data[-1].set_result(allow)

            job = DesktopRun(Request("type OK now", SessionConfig(provider=OFFLINE), "Drive", display=display), emit)
            status, why = asyncio.run(job.run())
            root.update()
            assert status == ("Done" if approve else "Stopped"), why
            assert field.get() == ("Hello X11OK now" if approve else "Hello X11")
    finally:
        executor.release_all()
        mon.stop()
        backend.close()
        root.destroy()
