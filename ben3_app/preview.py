import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

from .controls import INK, MUTED, TEXT, SMALL, Button, label, brand_mark


def checker(size):
    tile = Image.new("RGBA", (24, 24), "#434656")
    draw = ImageDraw.Draw(tile)
    for x in (0, 12):
        draw.rectangle((x, x, x + 11, x + 11), "#525568")
    # Double the filled area at each step instead of pasting thousands of tiles.
    bg = Image.new("RGBA", size)
    bg.paste(tile)
    step = 24
    while step < max(size):
        if step < size[0]:
            bg.paste(
                bg.crop((0, 0, min(step, size[0] - step), min(step, size[1]))),
                (step, 0),
            )
        if step < size[1]:
            bg.paste(
                bg.crop((0, 0, min(step * 2, size[0]), min(step, size[1] - step))),
                (0, step),
            )
        step *= 2
    return bg


class Preview(tk.Canvas):
    def __init__(self, parent, app, dnd):
        super().__init__(parent, bg=INK, highlightthickness=0, width=1, height=1)
        self.app = app
        self.pending = None
        self.cache = {}
        self.fraction = 0.5
        self.split = False
        self.empty = tk.Frame(self, bg=INK)
        self.mark = brand_mark(96)
        label(self.empty, image=self.mark).pack(pady=(0, 22))
        label(
            self.empty,
            "Drop an image here" if dnd else "Open an image",
            ("Segoe UI Semibold", -25),
        ).pack()
        label(
            self.empty,
            "Select a file or paste from the clipboard with Ctrl+V",
            color=MUTED,
        ).pack(pady=(7, 20))
        self.browse = Button(
            self.empty,
            "Choose image",
            app.on_open_image,
            True,
            icon="\ue8e5",
            height=40,
        )
        self.browse.pack()
        label(self.empty, "PNG    JPG    WebP    BMP    TIFF", SMALL, MUTED).pack(
            pady=(18, 0)
        )
        self.bind("<Configure>", self.schedule)
        self.bind("<Button-1>", self.drag)
        self.bind("<B1-Motion>", self.drag)
        for key, delta in (("<Left>", -0.05), ("<Right>", 0.05)):
            self.bind(key, lambda e, d=delta: self.move_split(self.fraction + d))

    def schedule(self, event=None):
        if self.pending:
            self.after_cancel(self.pending)
        self.pending = self.after(85, self.render)

    def reset(self):
        self.cache.clear()
        self.fraction = 0.5
        self.render()

    def drag(self, event):
        if self.split:
            self.focus_set()
            self.move_split((event.x - self.left) / self.width_px)

    def move_split(self, fraction):
        if self.split:
            self.fraction = max(0, min(1, fraction))
            self.draw_split()

    def draw_split(self):
        self.delete("slider")
        x = round(self.fraction * self.width_px)
        cx, cy = self.left + x, self.top + self.height_px // 2
        if x:
            self.before_photo = ImageTk.PhotoImage(
                self.before.crop((0, 0, x, self.height_px))
            )
            self.create_image(
                self.left, self.top, anchor="nw", image=self.before_photo, tags="slider"
            )
        self.create_line(
            cx,
            self.top,
            cx,
            self.top + self.height_px,
            fill=TEXT,
            width=2,
            tags="slider",
        )
        self.create_oval(
            cx - 16, cy - 16, cx + 16, cy + 16, fill=TEXT, outline=INK, tags="slider"
        )
        for d in (-1, 1):
            self.create_line(
                cx + d * 4,
                cy - 5,
                cx + d * 9,
                cy,
                cx + d * 4,
                cy + 5,
                fill=INK,
                width=2,
                tags="slider",
            )

    def render(self):
        if self.pending:
            self.after_cancel(self.pending)
            self.pending = None
        w, h = self.winfo_width(), self.winfo_height()
        if min(w, h) < 40:
            return
        app = self.app
        self.delete("all")
        if app.current_original is None:
            self.create_rectangle(
                20, 20, w - 20, h - 20, outline="#414453", dash=(6, 6)
            )
            self.create_window(w // 2, h // 2, window=self.empty)
            return
        view = app.var_view_mode.get() if app.current_foreground else "original"
        self.split = view == "compare"
        self.configure(
            cursor="sb_h_double_arrow" if self.split else "", takefocus=int(self.split)
        )
        iw, ih = app.current_original.size
        scale = min((w - 38) / iw, (h - 38) / ih, 1)
        size = max(1, round(iw * scale)), max(1, round(ih * scale))
        if self.cache.get("size") != size:
            self.cache = {"size": size}

        def scaled(key, source):
            if key not in self.cache:
                self.cache[key] = source.resize(
                    size, Image.Resampling.LANCZOS, reducing_gap=2
                )
            return self.cache[key]

        if view in ("original", "compare"):
            self.before = scaled("original", app.current_original)
            if self.before.mode == "RGBA":
                self.before = Image.alpha_composite(checker(size), self.before)
        opts = app._current_options()
        if view == "original":
            result = self.before
        elif view == "mask" or opts.mode == "mask":
            result = scaled("mask", app.current_mask)
        else:
            fg = scaled("result", app.current_foreground)
            result = app.engine.compose_output(fg, app.current_mask, opts)
            if result is fg:
                result = Image.alpha_composite(checker(size), fg)
        self.width_px, self.height_px = size
        self.left, self.top = (w - size[0]) // 2, (h - size[1]) // 2
        self.photo = ImageTk.PhotoImage(result)
        self.create_image(self.left, self.top, image=self.photo, anchor="nw")
        if self.split:
            self.draw_split()
