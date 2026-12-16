"""All widgets live on the main thread. Each run owns its own asyncio loop."""

from __future__ import annotations

import asyncio
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, font
from pathlib import Path

from ..capture.displays import list_displays
from ..redact import redact
from .session import DEMO, OFFLINE, EXAMPLE, DesktopRun, Dictation, SessionConfig, Request
from .view import paint

INK = "#1c203b"
SOFT = "#606775"
LINE = "#e1e3e8"
BG = "#f3f4f6"
WHITE = "#ffffff"
ACCENT = "#5141ba"
TINT = "#eeecff"
PROVIDERS = {
    "Demo  ·  offline": (DEMO, ""),
    "Quick commands  ·  offline": (OFFLINE, ""),
    "Ollama": ("ollama", "qwen3-vl:8b"),
    "LM Studio": ("lmstudio", ""),
    "OpenAI": ("openai", "gpt-4.1-mini"),
    "Anthropic": ("anthropic", ""),
    "Gemini": ("gemini", ""),
    "OpenRouter": ("openrouter", ""),
    "OpenAI compatible": ("openai-compatible", ""),
}
STT = {"Local Whisper": "whisper-local", "OpenAI": "openai:gpt-4o-mini-transcribe", "Gemini": "gemini:gemini-2.5-flash"}
MODES = {
    "Dry run": "Preview a plan without clicking or typing.",
    "Guide": "See instructions and highlights on the preview.",
    "Drive": "Control the selected desktop. Manual input stops the run.",
}
DEMO_HINT = "This fixed demo previews a file search."
SHORTCUT_HINT = "Try “scroll down”, “next tab” or “press ctrl+f”."


def box(parent, color=WHITE, **kw):
    return tk.Frame(parent, bg=color, **kw)


def label(parent, text="", size=10, bold=False, fg=INK, **kw):
    return tk.Label(
        parent,
        text=text,
        fg=fg,
        bg=parent.cget("bg"),
        bd=0,
        justify="left",
        anchor="w",
        font=(FAMILY, size, "bold" if bold else "normal"),
        **kw,
    )


def button(parent, text, fn, bg=BG, fg=INK, **kw):
    return tk.Button(
        parent,
        text=text,
        command=fn,
        relief="flat",
        borderwidth=0,
        highlightthickness=0,
        font=(FAMILY, 10, "bold"),
        bg=bg,
        fg=fg,
        disabledforeground="#989ca4",
        activebackground=TINT,
        activeforeground=ACCENT,
        padx=11,
        pady=7,
        cursor="hand2",
        **kw,
    )


def entry(parent, var, secret=False):
    return tk.Entry(
        parent,
        textvariable=var,
        show="*" if secret else "",
        font=(FAMILY, 11),
        bg=WHITE,
        fg=INK,
        insertbackground=INK,
        highlightthickness=1,
        highlightcolor=ACCENT,
        highlightbackground=LINE,
        relief="flat",
        width=14,
        exportselection=False,
    )


def reply(future, answer):
    def complete():
        if not future.done():
            future.set_result(answer)

    try:
        future.get_loop().call_soon_threadsafe(complete)
    except RuntimeError:
        pass


class Desktop:
    def __init__(self, root):
        global FAMILY
        self.root = root
        FAMILY = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
        font.nametofont("TkDefaultFont").configure(family=FAMILY, size=10)
        root.title("Pointerloom")
        root.configure(bg=WHITE)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda e: self.stop())
        root.bind("<Control-Return>", lambda e: self.start())
        self.events = queue.Queue()
        self.job = None
        self.closing = False
        self.pending = None
        self.frame = None
        self.marks = []
        self.source = tk.StringVar()
        self.mode = "Dry run"
        self.provider = tk.StringVar(value=next(iter(PROVIDERS)))
        self.models = {}
        self.keys = {}
        self.voice_provider = "Local Whisper"
        self.voice_key = ""
        self.image = None
        self.screen_error = ""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            font=(FAMILY, 10),
            padding=7,
            arrowsize=13,
            bordercolor=LINE,
            arrowcolor=SOFT,
            fieldbackground=WHITE,
            background=WHITE,
            darkcolor=WHITE,
            lightcolor=WHITE,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", WHITE)],
            selectbackground=[("readonly", WHITE)],
            foreground=[("readonly", INK)],
            selectforeground=[("readonly", INK)],
        )
        top = box(root)
        top.pack(fill="x", padx=23, pady=16)
        mark = tk.Canvas(top, width=36, height=34, bg=WHITE, bd=0, highlightthickness=0)
        mark.pack(side="left", padx=(0, 8))
        mark.create_line(5, 24, 14, 5, 22, 24, 30, 5, fill=ACCENT, width=5, joinstyle="round", capstyle="round")
        mark.create_line(5, 15, 28, 15, fill="#0d9488", width=4, capstyle="round")
        label(top, "Pointerloom", 16, True).pack(side="left")
        self.status = label(top, "Ready", 10, True, "#266a56")
        self.status.pack(side="right")
        box(root, LINE, height=1).pack(fill="x")
        body = box(root)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=10, uniform="pair")
        body.grid_columnconfigure(2, weight=11, uniform="pair")
        body.grid_rowconfigure(0, weight=1)
        left = box(body)
        left.grid(row=0, column=0, sticky="nsew", padx=22, pady=17)
        box(body, LINE, width=1).grid(row=0, column=1, sticky="ns")
        right = box(body)
        right.grid(row=0, column=2, sticky="nsew", padx=22, pady=17)
        label(left, "What should Pointerloom do?", 14, True).pack(fill="x", pady=(0, 9))
        self.task = tk.Text(
            left,
            wrap="word",
            height=3,
            font=(FAMILY, 11),
            bg=BG,
            bd=0,
            fg=INK,
            insertbackground=INK,
            padx=10,
            pady=10,
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=ACCENT,
        )
        self.task.pack(fill="x")
        self.task.insert("1.0", "Search my files for “field notes”")
        row = box(left)
        row.pack(fill="x", pady=(6, 13))
        self.mic = button(row, "Record voice", self.voice, TINT, ACCENT)
        self.mic.pack(side="left")
        self.voice_options = button(row, "Voice settings", lambda: self.configure(True), WHITE, SOFT)
        self.voice_options.pack(side="right")
        self.mode_buttons = {}
        row = box(left, BG)
        row.pack(fill="x")
        for i, name in enumerate(MODES):
            row.grid_columnconfigure(i, weight=1, uniform="modes")
            b = button(row, name, lambda n=name: self.set_mode(n))
            b.grid(row=0, column=i, sticky="ew", padx=3, pady=3)
            self.mode_buttons[name] = b
        self.mode_hint = label(left, size=9, fg=SOFT, wraplength=345)
        self.mode_hint.pack(fill="x", pady=(6, 14))
        label(left, "Model", 10, True).pack(fill="x", pady=(0, 5))
        row = box(left)
        row.pack(fill="x")
        self.edit = button(row, "Set up", self.configure)
        self.edit.pack(side="right", padx=(6, 0))
        self.picker = ttk.Combobox(row, textvariable=self.provider, values=tuple(PROVIDERS), state="readonly", width=10)
        self.picker.pack(side="left", fill="x", expand=True)
        self.picker.bind("<<ComboboxSelected>>", self.choose_model)
        self.hint = label(left, size=9, fg=SOFT, wraplength=345)
        self.hint.pack(fill="x", pady=(6, 14))
        label(left, "Screen source", 10, True).pack(fill="x", pady=(0, 5))
        row = box(left)
        row.pack(fill="x")
        self.file_button = button(row, "Image…", self.choose_image)
        self.file_button.pack(side="right", padx=(6, 0))
        self.screens = ttk.Combobox(row, state="readonly", textvariable=self.source, width=15)
        self.screens.pack(fill="x", expand=True, side="left")
        self.screens.bind("<<ComboboxSelected>>", self.select_screen)
        self.refresh()
        footer = box(left)
        footer.pack(fill="x", side="bottom", pady=(18, 0))
        self.stop_button = button(footer, "Stop", self.stop, TINT, ACCENT, width=6)
        self.stop_button.pack(side="right", padx=(8, 0))
        self.go = button(footer, "Preview plan", self.start, INK, WHITE)
        self.go.pack(side="left", expand=True, fill="x")
        self.stop_button.config(state="disabled")
        row = box(right)
        row.pack(fill="x", pady=(0, 8))
        label(row, "Screen preview", 11, True).pack(side="left")
        self.zoom = button(row, "Enlarge", self.enlarge, WHITE, SOFT)
        self.zoom.pack(side="right")
        self.zoom.config(state="disabled")
        self.canvas = tk.Canvas(right, bg=BG, bd=0, highlightthickness=0, height=205, width=240, cursor="hand2")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.repaint())
        self.canvas.bind("<Button-1>", lambda e: self.enlarge())
        row = box(right)
        row.pack(fill="x", pady=(12, 5))
        label(row, "Activity", 11, True).pack(side="left")
        self.clear_button = button(row, "Clear", self.clear, WHITE, SOFT)
        self.clear_button.pack(side="right")
        pane = box(right)
        pane.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(pane)
        scroll.pack(side="right", fill="y")
        self.log = tk.Text(
            pane,
            font=(FAMILY, 10),
            height=7,
            width=1,
            bd=0,
            wrap="word",
            spacing3=5,
            state="disabled",
            yscrollcommand=scroll.set,
            bg=WHITE,
            fg=INK,
            highlightthickness=0,
        )
        self.log.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.log.yview)
        self.log.tag_config("strong", foreground=INK, font=(FAMILY, 10, "bold"))
        self.log.tag_config("note", foreground=SOFT)
        self.log.tag_config("error", foreground=ACCENT)
        self.log.tag_config("action", foreground="#255e50")
        box(root, LINE, height=1).pack(fill="x")
        self.privacy = label(root, "", 9, False, SOFT, wraplength=775)
        self.privacy.pack(fill="x", padx=23, pady=12)
        self.set_mode(self.mode)
        self.choose_model()
        self.note("Try the offline demo", "strong")
        self.note("See where a search would click and what it would type. No account or API key is needed.", "note")
        if self.screen_error:
            self.note(self.screen_error, "note")
        root.update_idletasks()
        pixels = max(1.0, root.winfo_fpixels("1i") / 100)
        width = min(round(860 * pixels), root.winfo_screenwidth() - 24)
        height = min(root.winfo_screenheight() - 68, max(round(635 * pixels), root.winfo_reqheight() + 30))
        root.minsize(min(760, width), min(height, root.winfo_reqheight()))
        root.geometry(f"{width}x{height}")
        root.after(40, self.poll)

    def refresh(self):
        try:
            monitors = list_displays()
        except Exception as exc:
            monitors = []
            self.screen_error = str(exc)
        self.sources = {"Sample screen": EXAMPLE}
        if sys.platform == "linux" and not monitors:
            self.sources["Choose via desktop portal"] = None
        for i, d in enumerate(monitors, 1):
            self.sources[f"Display {i}  ·  {d.width_pt:.0f} × {d.height_pt:.0f}"] = d
        if self.image:
            self.sources["Image  ·  " + self.image.name] = self.image
        self.screens["values"] = (*self.sources, "Refresh displays")
        if self.source.get() not in self.sources:
            self.source.set("Sample screen")

    def select_screen(self, event=None):
        if self.source.get() == "Refresh displays":
            self.refresh()

    def choose_image(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Choose a screenshot", filetypes=[("Screenshot", "*.jpg *.jpeg *.png *.webp")]
        )
        if path:
            self.image = Path(path)
            self.refresh()
            self.source.set("Image  ·  " + self.image.name)
            if self.mode == "Drive":
                self.set_mode("Dry run")

    def set_mode(self, name):
        if self.job:
            return
        self.mode = name
        for n, b in self.mode_buttons.items():
            b.config(bg=WHITE if n == name else BG, fg=ACCENT if n == name else SOFT)
        self.mode_hint.config(text=MODES[name])
        self.go.config(
            text={"Dry run": "Preview plan", "Guide": "Show guide", "Drive": "Start Drive"}[name],
            bg=ACCENT if name == "Drive" else INK,
        )
        if name == "Drive" and isinstance(self.sources.get(self.source.get()), Path):
            self.pick_display()

    def pick_display(self):
        first = next((n for n, d in self.sources.items() if not isinstance(d, Path)), None)
        if first:
            self.source.set(first)

    def choose_model(self, event=None):
        vendor, default = PROVIDERS[self.provider.get()]
        offline = vendor in (DEMO, OFFLINE)
        self.edit.config(state="disabled" if offline else "normal")
        self.hint.config(
            text=DEMO_HINT
            if vendor == DEMO
            else SHORTCUT_HINT
            if offline
            else (self.models.get(vendor, default) or "Select Set up and enter a vision model ID.")
        )
        self.privacy.config(
            text="Screen and request stay on this device. Voice uses the service in Voice settings."
            if offline
            else "The selected model receives your request and screen image. Check the destination before starting."
        )
        if event:
            if vendor != DEMO and self.task.get("1.0", "end").strip() == "Search my files for “field notes”":
                self.task.delete("1.0", "end")
            if vendor == DEMO:
                self.set_mode("Dry run")
                self.source.set("Sample screen")
            elif self.source.get() == "Sample screen":
                self.pick_display()
            if not offline and vendor not in self.models:
                self.configure()

    def configure(self, voice=False):
        name = self.provider.get()
        vendor, default = PROVIDERS[name]
        if self.job or (not voice and vendor in (DEMO, OFFLINE)):
            return
        win = tk.Toplevel(self.root, bg=WHITE)
        win.title("Voice settings" if voice else name)
        win.transient(self.root)
        area = box(win)
        area.pack(fill="both", expand=True, padx=22, pady=20)
        var = tk.StringVar(value=self.voice_provider if voice else self.models.get(vendor, default))
        key = tk.StringVar(value=self.voice_key if voice else self.keys.get(vendor, ""))
        label(area, "Speech recognition" if voice else "Vision model ID", 12, True).pack(fill="x", pady=(0, 8))
        if voice:
            picker = ttk.Combobox(area, state="readonly", textvariable=var, values=tuple(STT))
            picker.pack(fill="x")
            picker.bind("<<ComboboxSelected>>", lambda e: key.set(""))
            label(
                area,
                "Local Whisper needs a running server on 127.0.0.1:8178. Cloud transcription sends your recording to the chosen service.",
                9,
                False,
                SOFT,
                wraplength=320,
            ).pack(fill="x", pady=9)
        else:
            entry(area, var).pack(fill="x", ipady=6)
            try:
                endpoint = SessionConfig().base_url(vendor)
            except ValueError as exc:
                endpoint = str(exc)
            label(area, endpoint, 9, False, SOFT, wraplength=320).pack(fill="x", pady=9)
        label(area, "API key", 10, True).pack(fill="x", pady=(8, 5))
        entry(area, key, True).pack(fill="x", ipady=6)
        label(
            area,
            "Keys stay in memory until you close Pointerloom. Leave blank to use the environment or a keyless local server.",
            9,
            False,
            SOFT,
            wraplength=320,
        ).pack(fill="x", pady=10)

        def save():
            if voice:
                self.voice_provider = var.get()
                self.voice_key = key.get().strip() if var.get() != "Local Whisper" else ""
            else:
                self.models[vendor] = var.get().strip()
                self.keys[vendor] = key.get().strip()
            self.choose_model()
            win.destroy()

        button(area, "Apply", save, INK, WHITE).pack(fill="x", pady=(8, 0))
        win.bind("<Escape>", lambda e: win.destroy())
        win.grab_set()

    def voice(self):
        if isinstance(self.job, Dictation):
            self.job.finish.set()
            self.mic.config(state="disabled")
            return
        if self.job:
            return
        cfg = SessionConfig(stt=STT[self.voice_provider])
        vendor = cfg.stt.split(":")[0]
        cfg.use_key(vendor, self.voice_key or self.keys.get(vendor, ""))
        try:
            url = cfg.base_url(vendor)
            if not messagebox.askokcancel(
                "Record a request",
                f"Record up to 60 seconds and send the audio to {url} for transcription?\n\nChoose Finish to transcribe or Stop to discard the recording. Review the text before running it.",
                parent=self.root,
            ):
                return
        except Exception as exc:
            return self.note(str(exc), "error")
        self.begin(Dictation(cfg, self.emit))

    def start(self):
        if self.job:
            return
        try:
            vendor, default = PROVIDERS[self.provider.get()]
            model = self.models.get(vendor, default)
            external = vendor not in {OFFLINE, DEMO}
            if external and not model:
                return self.configure()
            cfg = SessionConfig(provider=vendor + ":" + model if external else vendor, decider="local")
            cfg.use_key(vendor, self.keys.get(vendor, ""))
            if external and vendor not in ("ollama", "lmstudio", "openai-compatible") and not cfg.api_key(vendor):
                raise ValueError("Add a key in Set up or use an environment variable.")
            source = self.sources[self.source.get()]
            req = Request(self.task.get("1.0", "end").strip(), cfg, self.mode)
            if source is None:
                req.via_portal = True
            elif isinstance(source, Path):
                req.image = source
            else:
                req.display = source
            req.validate()
            if external or req.live:
                disclosure = f"{self.source.get()}\n\n"
                if external:
                    disclosure += f"Send your request and {'screen frames' if req.live else 'a screenshot'} to {cfg.base_url(vendor)} for {model}?\n\n"
                if req.live:
                    disclosure += "Drive moves the pointer and types in the foreground app. After this window hides, you have 3 seconds to focus your target. Manual input stops Drive once it starts. Press Esc twice to stop during the countdown.\n\nContinue?"
                if not messagebox.askyesno("Allow this run?", disclosure, default="no", parent=self.root):
                    return
            self.clear()
            self.note(self.mode + "  ·  " + self.provider.get(), "strong")
            self.begin(DesktopRun(req, self.emit))
        except Exception as exc:
            self.note(str(exc), "error")

    def emit(self, event, data):
        self.events.put((event, data))

    def begin(self, job):
        self.job = job
        self.busy(True)
        delay = 0
        if isinstance(job, DesktopRun):
            if job.req.display or job.req.via_portal:
                self.root.iconify()
                if job.req.live:
                    job.req.prepare_seconds = 3.0
                else:
                    delay = 550
            self.status.config(text="Preparing…")
        else:
            self.status.config(text="Opening microphone…")
        self.pending = self.root.after(delay, self.run_job)

    def run_job(self):
        self.pending = None
        job = self.job
        self.status.config(text="Working…", fg="#276250")

        def run():
            try:
                result = asyncio.run(job.run())
            except Exception as exc:
                result = ("Error", str(exc) or type(exc).__name__)
            self.emit("end", result)

        threading.Thread(target=run, name="pointerloom-request", daemon=True).start()

    def busy(self, value):
        for w in [
            self.go,
            self.edit,
            self.file_button,
            self.voice_options,
            self.clear_button,
            self.mic,
            *self.mode_buttons.values(),
        ]:
            w.config(state="disabled" if value else "normal")
        for w in (self.picker, self.screens):
            w.config(state="disabled" if value else "readonly")
        self.task.config(state="disabled" if value else "normal")
        self.stop_button.config(state="normal" if value else "disabled")
        if not value:
            self.mic.config(text="Record voice")
            self.choose_model()

    def poll(self):
        try:
            while True:
                event, data = self.events.get_nowait()
                if event == "captured":
                    self.frame = data
                    self.zoom.config(state="normal")
                    self.repaint()
                    if not self.job.req.live:
                        self.root.deiconify()
                    self.status.config(text="Working…")
                elif event == "action":
                    self.action(*data)
                elif event == "note":
                    self.note(data, "note")
                elif event == "confirm":
                    command, why, future = data
                    if future.done() or self.job.kill.stopped:
                        continue
                    self.root.deiconify()
                    self.root.lift()
                    ok = messagebox.askyesno(
                        "Approve one action?",
                        f"{command}\n\n{why}\n\nAllow this action in the previous window?",
                        parent=self.root,
                        default="no",
                    )
                    self.root.iconify()
                    reply(future, ok)
                elif event == "recording":
                    self.status.config(text="Recording…")
                    self.mic.config(text="Finish", state="normal")
                elif event == "transcribing":
                    self.status.config(text="Transcribing…")
                    self.mic.config(state="disabled")
                elif event == "transcript":
                    self.task.config(state="normal")
                    self.task.delete("1.0", "end")
                    self.task.insert("1.0", data)
                elif event == "end":
                    status, summary = data
                    self.job = None
                    if self.closing:
                        self.root.destroy()
                        return
                    self.root.deiconify()
                    self.busy(False)
                    self.status.config(text=status, fg=ACCENT if status in ("Error", "Stopped") else "#276250")
                    if summary:
                        self.note(summary, "error" if status in ("Stopped", "Error") else "strong")
        except queue.Empty:
            pass
        self.root.after(40, self.poll)

    def action(self, cmd, error):
        if error:
            self.note(error, "error")
            return
        if cmd.verb in {"say", "answer"}:
            self.note(cmd.args["text"], "strong")
        elif cmd.verb not in {"done", "inspect", "note", "task", "wait"}:
            self.note(cmd.raw, "action")
        if cmd.verb == "clear":
            self.marks = []
        if cmd.verb == "erase" or "id" in cmd.args:
            name = cmd.args.get("id")
            self.marks = [m for m in self.marks if m.args.get("id") != name] if name else []
        if cmd.verb in {
            "move",
            "click",
            "double",
            "drag",
            "scroll",
            "point_at",
            "step",
            "box",
            "highlight",
            "ellipse",
            "circle",
            "arrow",
            "line",
            "pen",
            "marker",
            "stroke",
            "text",
            "card",
            "label",
        }:
            self.marks.append(cmd)
        self.repaint()

    def note(self, text, tag="note"):
        clean = redact(str(text), [*self.keys.values(), self.voice_key])
        self.log.config(state="normal")
        self.log.insert("end", clean.strip() + "\n", tag)
        self.log.see("end")
        self.log.config(state="disabled")

    def repaint(self):
        paint(self.canvas, self.frame, self.marks)

    def enlarge(self):
        if self.frame is None or (isinstance(self.job, DesktopRun) and self.job.req.live):
            return
        win = tk.Toplevel(self.root)
        win.title("Pointerloom  ·  Screen preview")
        win.geometry(f"{int(self.root.winfo_screenwidth() * 0.84)}x{int(self.root.winfo_screenheight() * 0.8)}")
        frame, marks = self.frame, self.marks.copy()
        c = tk.Canvas(win, bg=INK, highlightthickness=0)
        c.pack(fill="both", expand=True)
        c.bind("<Configure>", lambda e: paint(c, frame, marks))
        win.bind("<Escape>", lambda e: win.destroy())

    def clear(self):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self.frame = None
        self.marks = []
        self.zoom.config(state="disabled")
        self.repaint()

    def stop(self):
        if self.job:
            self.job.stop()
            self.status.config(text="Stopping…")
            if self.pending:
                self.root.after_cancel(self.pending)
                self.pending = None
                self.emit("end", ("Stopped", "Canceled before capture."))

    def close(self):
        if self.job:
            self.closing = True
            self.stop()
        else:
            self.root.destroy()


def launch():
    root = tk.Tk()
    Desktop(root)
    root.mainloop()
