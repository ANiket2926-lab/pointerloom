"""Show planned locations and Guide annotations on a frozen screenshot."""

import io
from PIL import Image, ImageTk


def paint(canvas, frame, marks):
    canvas.delete("all")
    canvas.photo = None
    w, h = canvas.winfo_width(), canvas.winfo_height()
    if min(w, h) < 10:
        return
    if frame is None:
        canvas.create_rectangle(w / 2 - 23, h / 2 - 24, w / 2 + 23, h / 2 + 5, outline="#9b9eaa", width=2)
        canvas.create_line(w / 2, h / 2 + 5, w / 2, h / 2 + 11, fill="#9b9eaa", width=2)
        canvas.create_line(w / 2 - 9, h / 2 + 11, w / 2 + 9, h / 2 + 11, fill="#9b9eaa", width=2)
        canvas.create_text(
            w / 2, h / 2 + 33, text="Your preview will appear here", fill="#626573", font=("TkDefaultFont", 10)
        )
        return
    scale = min(w / frame.width, h / frame.height)
    width, height = max(1, round(frame.width * scale)), max(1, round(frame.height * scale))
    with Image.open(io.BytesIO(frame.jpeg)) as img:
        canvas.photo = ImageTk.PhotoImage(img.resize((width, height), Image.Resampling.LANCZOS))
    ox, oy = (w - width) / 2, (h - height) / 2
    canvas.create_image(ox, oy, anchor="nw", image=canvas.photo)

    def xy(x, y):
        return (ox + x * scale, oy + y * scale)

    for cmd in marks:
        a, v = cmd.args, cmd.verb
        color = "#ff5229"
        x, y = xy(a.get("x", 0), a.get("y", 0))
        label = a.get("label", "")
        if v in {"move", "click", "double", "scroll", "point_at", "step"}:
            canvas.create_oval(x - 10, y - 10, x + 10, y + 10, outline="white", width=5)
            canvas.create_oval(x - 10, y - 10, x + 10, y + 10, outline=color, width=3)
            if v == "step":
                label = str(a["n"]) + "  " + label
        elif v in {"box", "highlight", "ellipse"}:
            shape = canvas.create_oval if v == "ellipse" else canvas.create_rectangle
            shape(x, y, x + a["w"] * scale, y + a["h"] * scale, outline=color, width=3)
        elif v == "circle":
            r = a["r"] * scale
            canvas.create_oval(x - r, y - r, x + r, y + r, outline=color, width=3)
        elif v in {"arrow", "drag", "line"}:
            x, y = xy(a["x2"], a["y2"])
            canvas.create_line(
                *xy(a["x1"], a["y1"]), x, y, fill=color, width=3, arrow="last" if v != "line" else "none"
            )
        elif v in {"pen", "marker", "stroke"}:
            pts = [xy(*p) for p in a.get("pts", [])]
            if not pts:
                pts = [(x, y)]
                for dx, dy in a.get("moves", []):
                    pts.append((pts[-1][0] + dx * scale, pts[-1][1] + dy * scale))
            if len(pts) > 1:
                canvas.create_line(*pts, smooth=True, width=7 if v == "marker" else 3, fill=color)
        elif v in {"text", "card", "label"}:
            label = a.get("text", "")
        if label:
            t = canvas.create_text(
                max(6, min(x + 12, w - 130)),
                max(14, min(y, h - 14)),
                text=label[:70],
                fill="white",
                font=("TkDefaultFont", 10, "bold"),
                anchor="w",
                width=min(w - 10, 200),
            )
            x1, y1, x2, y2 = canvas.bbox(t)
            bg = canvas.create_rectangle(x1 - 4, y1 - 3, x2 + 4, y2 + 3, fill="#202332", outline="")
            canvas.tag_lower(bg, t)
