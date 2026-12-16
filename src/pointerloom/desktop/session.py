"""One local desktop request. No listening socket, persisted key or task log."""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .. import instant
from ..act.backend import make_input_backend
from ..act.executor import Executor
from ..act.interrupt import UserInputMonitor
from ..act.mapping import Mapping
from ..brain import Brain, BrainConfig
from ..capture.backends import make_backend
from ..capture.capturer import Capturer
from ..capture.displays import cursor_position, list_displays
from ..capture.gate import ChangeGate, downscale, encode_jpeg
from ..capture.ring import FrameRing
from ..clock import SessionClock
from ..commands import Command, describe_command, parse_line
from ..config import Config, split_spec
from ..decide.local import LocalDecider
from ..providers import get_provider
from ..providers._http import aclose_all
from ..safety import KillSwitch, SafetyGate
from ..tasks import TaskStore
from ..types import DisplayGeometry, Frame

DEMO = "fake:demo"
OFFLINE = "instant"
EXAMPLE = Path(__file__).with_name("example.png")


class SessionConfig(Config):
    """Bind an optional key to a single request and vendor."""

    def use_key(self, vendor, value):
        self._vendor = vendor
        self._value = value.strip()

    def api_key(self, vendor):
        if getattr(self, "_vendor", None) == vendor and self._value:
            return self._value
        return super().api_key(vendor)


@dataclass
class Request:
    text: str
    config: SessionConfig
    mode: str = "Dry run"
    display: DisplayGeometry | None = None
    image: Path | None = None
    via_portal: bool = False
    prepare_seconds: float = 0.0

    @property
    def live(self):
        return self.mode == "Drive"

    def validate(self):
        spec = self.config.provider
        if self.mode not in {"Dry run", "Guide", "Drive"}:
            raise ValueError("Unknown control mode")
        if self.live and (self.image or split_spec(spec)[0] == "fake" or not self.display):
            raise ValueError("Drive requires a real display and a model or an offline command.")
        if self.mode == "Guide" and spec == OFFLINE:
            raise ValueError("Use a vision model or Demo for Guide.")
        if not self.text.strip() and spec != DEMO:
            raise ValueError("Enter a request first.")
        if sum((bool(self.image), bool(self.display), self.via_portal)) > 1:
            raise ValueError("Select just one screen source.")
        if not self.image and not self.display and not self.via_portal:
            raise ValueError("Choose a screenshot or display.")
        if spec == OFFLINE:
            intent = instant.match(self.text)
            if not intent or intent.kind == "open":
                raise ValueError(
                    "Try “scroll down”, “next tab”, “press ctrl+f” or “type hello”. For other tasks, select a vision model."
                )


def focus_id():
    """Refuse a pending action if the approval dialog changed its target."""
    if sys.platform == "win32":
        user = ctypes.WinDLL("user32")
        user.GetForegroundWindow.restype = ctypes.c_void_p
        return user.GetForegroundWindow()
    if sys.platform == "linux":
        from Xlib.display import Display

        with contextlib.closing(Display()) as d:
            window = d.get_input_focus().focus
            return getattr(window, "id", None)
    return None


class ObservedExecutor(Executor):
    def __init__(self, backend, clock, job):
        super().__init__(backend, clock, job.kill, live=job.req.live)
        self.job = job

    async def execute(self, cmd, frame):
        result = await super().execute(cmd, frame)
        self.job.send("action", (cmd, result.error))
        return result


class DesktopRun:
    def __init__(self, request, send):
        self.req = request
        self.send = send
        self.kill = KillSwitch()
        self.approving = threading.Event()
        self.preparing = threading.Event()
        self.clock = SessionClock()
        self.ring = FrameRing()
        self.capturer = None

    def stop(self, reason="Stopped by user"):
        self.kill.trigger(reason)

    def _user(self, kind):
        # Takeover is terminal. Do not resume an old plan after the user acts.
        if not self.approving.is_set() and not self.preparing.is_set():
            self.stop("Stopped on manual input")

    async def _confirm(self, cmd, verdict):
        if self.kill.stopped or self.executor.held.keys or self.executor.held.button:
            return False
        self.approving.set()
        try:
            target = focus_id()
            if not target:
                self.send("note", "Could not verify the focused window. Action declined.")
                return False
            decision = asyncio.get_running_loop().create_future()
            self.send("confirm", (describe_command(cmd), verdict.reason, decision))
            if not await asyncio.wait_for(decision, 90):
                return False
            # Let the window manager restore the previous application.
            await asyncio.sleep(0.45)
            if focus_id() != target:
                self.stop("Focus changed during confirmation")
                return False
            return not self.kill.stopped
        finally:
            self.approving.clear()

    def _capture(self):
        req = self.req
        cfg = req.config
        if req.image:
            with Image.open(req.image, formats=("PNG", "JPEG", "WEBP")) as src:
                if src.width * src.height > 40_000_000:
                    raise ValueError("Screenshot is too large")
                img = downscale(src.convert("RGB"), cfg.max_edge)
            return self.ring.push(Frame(encode_jpeg(img, cfg.jpeg_quality), img.width, img.height, self.clock.now()))
        if req.display not in list_displays():
            raise RuntimeError("Display layout changed. Refresh the list and try again.")
        self.capturer = Capturer(
            make_backend(),
            req.display,
            self.clock,
            self.ring,
            fps=cfg.fps,
            max_edge=cfg.max_edge,
            jpeg_quality=cfg.jpeg_quality,
            gate=ChangeGate(cfg.change_threshold, cfg.heartbeat_s),
            on_capture_lost=lambda: self.stop("Screen capture lost"),
        )
        frame = self.capturer.capture_once()
        if frame is None:
            raise RuntimeError("Could not capture a screen frame")
        if req.live:
            self.capturer.start()
        return frame

    async def _instant(self, frame, gate):
        intent = instant.match(self.req.text)
        pointer = Mapping.for_frame(frame).to_shot(*cursor_position()) if self.req.display else None
        for line in instant.plan(intent, frame.width, frame.height, pointer):
            cmd = parse_line(line, width=frame.width, height=frame.height)
            if not isinstance(cmd, Command) or cmd.verb not in {"scroll", "click", "double", "press", "type"}:
                raise ValueError("This shortcut cannot be run here.")
            verdict = await gate.check(cmd, frame, self.req.text)
            if verdict.action == "deny" or self.kill.stopped:
                return "Stopped", verdict.reason
            if verdict.action == "confirm":
                self.send("note", "Drive would ask before this action.")
            result = await self.executor.execute(cmd, frame)
            if result.error:
                return "Stopped", result.error
        return ("Done", "Command sent.") if self.req.live else ("Preview", "No input was posted.")

    def _report(self, line):
        if "DENIED" in line or "rejected" in line or "refused" in line:
            self.send("note", line.strip())
        elif line.strip().startswith("gate: confirm"):
            self.send("note", "Drive would request confirmation.")

    async def _perform(self):
        req = self.req
        req.validate()
        cfg = req.config
        decider = LocalDecider()
        provider = None if cfg.provider == OFFLINE else get_provider(cfg.provider, cfg)
        if cfg.provider == DEMO and req.mode == "Guide":
            from ..providers.fake import FakeProvider

            provider = FakeProvider(
                script='answer "Click the search box, then type field notes."\npoint 305 131 "Search"\ndone "Guide complete"\n'
            )
        gate = SafetyGate(decider, live=req.live, confirm=self._confirm, confirmations=True, mode="mutating")
        backend = make_input_backend(req.live)
        self.executor = ObservedExecutor(backend, self.clock, self)
        monitor = None
        tasks = TaskStore()
        try:
            if req.live:
                self.preparing.set()
                monitor = UserInputMonitor(self.kill, on_user_input=self._user).start()
                if monitor.error:
                    raise RuntimeError("Drive unavailable. " + monitor.error)
                self.executor.user_event_count = lambda: monitor.user_events
                if req.prepare_seconds:
                    await asyncio.sleep(req.prepare_seconds)
                self.preparing.clear()
                if self.kill.stopped:
                    return "Stopped", self.kill.reason
                if not focus_id():
                    raise RuntimeError("Focus an application before Drive starts.")
            if req.via_portal:
                from .portal import screenshot

                req.image = await screenshot()
                req.via_portal = False
            frame = self._capture()
            self.send("captured", frame)
            if self.kill.stopped:
                return "Stopped", self.kill.reason
            if cfg.provider == OFFLINE:
                return await self._instant(frame, gate)
            brain = Brain(
                provider=provider,
                decider=decider,
                ring=self.ring,
                executor=self.executor,
                clock=self.clock,
                tasks=tasks,
                gate=gate,
                killswitch=self.kill,
                printer=self._report,
                cursor=cursor_position if req.display else None,
                config=BrainConfig(
                    dry_run=not req.live,
                    guide=req.mode == "Guide",
                    draw=req.mode == "Guide",
                    max_turns=cfg.turns_for("drive") if req.live else (3 if req.mode == "Guide" else 1),
                    verify_done=req.live,
                    show_events=False,
                ),
            )
            result = await brain.run(req.text.strip() or "Show a demo")
            if not req.live and result.status in {"done", "max_turns", "asked", "unverified"}:
                return "Preview", "No input was posted."
            return result.status.replace("_", " ").capitalize(), result.error or result.summary
        finally:
            self.executor.release_all()
            if monitor:
                monitor.stop()
            if self.capturer:
                self.capturer.stop()
            if hasattr(backend, "close"):
                backend.close()
            tasks.close()

    async def run(self):
        worker = asyncio.create_task(self._perform())
        try:
            while not worker.done():
                if self.kill.stopped:
                    worker.cancel()
                    await asyncio.gather(worker, return_exceptions=True)
                    break
                await asyncio.wait({worker}, timeout=0.05)
            if self.kill.stopped:
                if not worker.cancelled():
                    worker.exception()
                return "Stopped", self.kill.reason
            return worker.result()
        finally:
            if not worker.done():
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
            await aclose_all()


class Dictation:
    """Microphone is off until Record. Only send audio after the user finishes."""

    def __init__(self, cfg, send):
        self.cfg = cfg
        self.send = send
        self.kill = KillSwitch()
        self.finish = threading.Event()

    def stop(self):
        self.kill.trigger("Recording canceled")

    async def run(self):
        from ..audio.stt import make_stt, missing_key
        from ..audio.sources import resample
        import sounddevice as sd

        stt = make_stt(self.cfg.stt, self.cfg)
        if missing_key(stt):
            raise ValueError("Add a speech key or select local Whisper.")
        rate = int(sd.query_devices(kind="input")["default_samplerate"])
        chunks = []

        def callback(data, frames, when, status):
            chunks.append(bytes(data))

        try:
            with sd.RawInputStream(samplerate=rate, channels=1, dtype="int16", callback=callback):
                self.send("recording", None)
                deadline = time.monotonic() + 60
                while not self.finish.is_set() and not self.kill.stopped and time.monotonic() < deadline:
                    await asyncio.sleep(0.05)
            if self.kill.stopped:
                return "Stopped", "Audio discarded."
            if not chunks:
                raise ValueError("No microphone audio was recorded.")
            self.send("transcribing", None)
            audio = resample(b"".join(chunks), rate, 16000)
            transcription = asyncio.create_task(stt.transcribe(audio, 16000))
            while not transcription.done():
                if self.kill.stopped:
                    transcription.cancel()
                    await asyncio.gather(transcription, return_exceptions=True)
                    return "Stopped", "Transcription stopped."
                await asyncio.wait({transcription}, timeout=0.1)
            text = transcription.result().strip()
            if not text:
                raise ValueError("No speech detected. Please try again.")
            self.send("transcript", text)
            return "Ready", "Review the transcript before running it."
        finally:
            await aclose_all()
