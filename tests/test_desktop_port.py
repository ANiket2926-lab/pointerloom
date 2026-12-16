"""Portable in-process desktop contract. Never touches a physical screen."""

import asyncio
import json
import struct
import sys
from types import SimpleNamespace

import httpx
import pytest

from pointerloom import instant
from pointerloom.act.interrupt import UserInputMonitor
from pointerloom.commands import parse_line
from pointerloom.desktop import session
from pointerloom.desktop.session import SessionConfig, DesktopRun, Request, DEMO, OFFLINE, EXAMPLE
from pointerloom.providers import _http
from pointerloom.safety import KillSwitch
from pointerloom.types import DisplayGeometry

LINUX = pytest.mark.skipif(sys.platform != "linux", reason="Linux adapter")
DISPLAY = DisplayGeometry(1, 0, 0, 800, 600, 1, True)


def example(spec=DEMO, mode="Dry run", text="Preview", send=None):
    events = []
    job = DesktopRun(
        Request(text, SessionConfig(provider=spec), mode, image=EXAMPLE),
        send or (lambda kind, data: events.append((kind, data))),
    )
    return job, events


def test_demo_never_calls_model_or_input(monkeypatch):
    monkeypatch.setattr(_http, "client", lambda *a: pytest.fail("Unexpected network"))
    job, events = example()
    assert asyncio.run(job.run())[0] == "Preview"
    assert [value[0].verb for name, value in events if name == "action"] == ["say", "move", "click", "type", "done"]
    assert job.executor.backend.name == "dry-run"
    assert job.executor.backend.posted
    assert "confirm" in str(events[-2:]) or any(k == "note" and "confirm" in v for k, v in events)


def test_guide_marks_a_frame_without_input():
    job, events = example(mode="Guide")
    assert asyncio.run(job.run())[0] == "Preview"
    assert any(k == "action" and v[0].verb == "point_at" for k, v in events)
    assert not job.executor.backend.posted


def test_software_backspace_roundtrip():
    plan = instant.plan(instant.match("press backspace"), 800, 600)
    assert parse_line(plan[0]).args["keys"] == ["delete"]


@pytest.mark.parametrize(
    "mode,spec,source",
    [
        ("Drive", DEMO, dict(display=DISPLAY)),
        ("Drive", OFFLINE, dict(image=EXAMPLE)),
        ("Drive", "openai:model", dict(via_portal=True)),
        ("Drive", "fake:test", dict(display=DISPLAY)),
        ("Drive", OFFLINE, dict(display=DISPLAY, via_portal=True)),
        ("Guide", OFFLINE, dict(display=DISPLAY)),
        ("unknown", OFFLINE, dict(display=DISPLAY)),
    ],
)
def test_modes_refused_before_capture(mode, spec, source):
    with pytest.raises(ValueError):
        Request("scroll down", SessionConfig(provider=spec), mode, **source).validate()


def test_offline_scroll_and_unknown(monkeypatch):
    monkeypatch.setattr(session, "get_provider", lambda *a: pytest.fail("Unexpected model"))
    job, _ = example(OFFLINE, text="scroll down")
    assert asyncio.run(job.run())[0] == "Preview"
    assert job.executor.backend.posted[-1].dy < 0
    with pytest.raises(ValueError):
        example(OFFLINE, text="please complete this long task")[0].req.validate()


def test_secret_is_vendor_scoped_and_not_serialized(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    cfg = SessionConfig()
    cfg.use_key("openai", "abc123-example-value")
    assert cfg.api_key("openai") == "abc123-example-value" and cfg.api_key("gemini") is None
    assert "abc123-example-value" not in str(cfg.public_dict()) + repr(cfg)


def test_openai_compatible_stream_and_request(monkeypatch):
    async def run():
        job, events = example("openai-compatible:vision")
        calls = []

        def respond(request):
            msg = json.loads(request.content)
            calls.append(msg["messages"][-1]["content"])
            data = {"choices": [{"delta": {"content": 'click 50 60\ndone "finished"\n'}}]}
            return httpx.Response(200, text="data: " + json.dumps(data) + "\n\ndata: [DONE]\n\n")

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            monkeypatch.setattr(_http, "client", lambda *a: client)
            assert (await job.run())[0] == "Preview"
        assert calls[0][0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        assert any(k == "action" and v[0].verb == "click" for k, v in events)

    asyncio.run(run())


@pytest.mark.parametrize("answer,changed,expected", [(False, False, False), (True, True, False), (True, False, True)])
def test_approval_must_restore_focus(monkeypatch, answer, changed, expected):
    ids = iter([123, 456 if changed else 123])
    monkeypatch.setattr(session, "focus_id", lambda: next(ids))

    def send(k, v):
        if k == "confirm":
            v[-1].set_result(answer)

    job, _ = example(send=send)
    job.executor = SimpleNamespace(held=SimpleNamespace(keys=[], button=None))
    assert asyncio.run(job._confirm(parse_line('type "hello"'), SimpleNamespace(reason="review"))) is expected


def test_stop_cancels_slow_request(monkeypatch):
    job, _ = example()

    async def work():
        await asyncio.sleep(60)

    monkeypatch.setattr(job, "_perform", work)

    async def run():
        asyncio.get_running_loop().call_later(0.03, job.stop)
        return await asyncio.wait_for(job.run(), 1)

    assert asyncio.run(run())[0] == "Stopped"


@LINUX
def test_raw_double_escape_and_xtest():
    from pointerloom.act.linux import process_raw, xi

    kill = KillSwitch()
    monitor = UserInputMonitor(kill)
    for device in (5, 5, 7, 7):
        process_raw(monitor, xi.RawKeyPress, struct.pack("=HIIH", 3, 0, 9, device), {5}, 9)
        if device == 5:
            assert not kill.stopped and monitor.user_events == 0
    assert kill.stopped


@LINUX
def test_wayland_refuses_xwayland_injection(monkeypatch):
    from pointerloom.act.linux import LinuxBackend
    from pointerloom.capture.displays_linux import list_displays

    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    for check in (list_displays, LinuxBackend):
        with pytest.raises(RuntimeError, match="Wayland"):
            check()


@LINUX
def test_linux_excludes_fail_closed():
    from pointerloom.capture.backends import CaptureError, make_backend

    with pytest.raises(CaptureError, match="exclude-app"):
        make_backend("auto", ["example"])


@LINUX
def test_portal_only_local_files():
    from pointerloom.desktop.portal import local_file

    assert str(local_file("file:///home/test/Screen%20shot.png")) == "/home/test/Screen shot.png"
    for uri in ("https://example.org/foo", "file://remote/path", "data:aaa", "file:relative"):
        with pytest.raises(ValueError):
            local_file(uri)
