"""Small keyboard-accessible controls for the Tk workspace."""

import tkinter as tk
from pathlib import Path
from tkinter import font
from PIL import Image, ImageDraw, ImageTk

INK = "#101116"
PANEL = "#1b1d25"
FIELD = "#292c37"
LINE = "#353844"
TEXT = "#f4f4fa"
MUTED = "#adb0c2"
ACCENT = "#b4a2ff"
ACTIVE = "#413859"
MINT = "#76deba"
BODY = ("Segoe UI", -14)
SMALL = ("Segoe UI", -13)
BOLD = ("Segoe UI Semibold", -14)
TITLE = ("Segoe UI Semibold", -17)


def label(parent, text="", face=BODY, color=TEXT, **kwargs):
    return tk.Label(
        parent,
        text=text,
        font=face,
        fg=color,
        bg=parent["bg"],
        bd=0,
        padx=0,
        pady=0,
        **kwargs,
    )


def row(parent, bg=None, **pack):
    frame = tk.Frame(parent, bg=bg or parent["bg"])
    frame.pack(fill="x", **pack)
    return frame


class Button(tk.Canvas):
    def __init__(
        self,
        parent,
        text,
        command,
        primary=False,
        icon="",
        flat=False,
        height=36,
        width=None,
        face=BOLD,
        **kwargs,
    ):
        self.title, self.command = text, command
        self.primary, self.icon, self.flat = primary, icon, flat
        self.face = face
        self.span = font.Font(font=face).measure(text)
        self.hover = self.selected = False
        super().__init__(
            parent,
            width=width or self.span + 26 + (24 if icon else 0),
            height=height,
            bd=0,
            highlightthickness=0,
            takefocus=1,
            cursor="hand2",
            bg=parent["bg"],
            **kwargs,
        )
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        for key in ("<Configure>", "<FocusIn>", "<FocusOut>"):
            self.bind(key, self.paint)
        for key in ("<Button-1>", "<Return>", "<space>"):
            self.bind(key, self.invoke)

    def _hover(self, value):
        self.hover = value
        self.paint()

    def invoke(self, event=None):
        if self["state"] == "normal":
            self.command()
        return "break"

    def enable(self, enabled):
        self.configure(
            state="normal" if enabled else "disabled",
            takefocus=int(enabled),
            cursor="hand2" if enabled else "",
        )
        self.hover = False
        self.paint()

    def paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2:
            return
        bg = self["bg"] if self.flat else FIELD
        fg = MUTED if self.flat else TEXT
        if self.hover:
            bg, fg = LINE, TEXT
        if self.selected:
            bg, fg = ACTIVE, "#e1d9ff"
        if self.primary:
            bg, fg = ("#c9bbff" if self.hover else ACCENT), INK
        if self["state"] == "disabled":
            bg, fg = (self["bg"] if self.flat else "#252731"), "#818597"
        self.delete("all")
        plate = Image.new("RGB", (w * 3, h * 3), self["bg"])
        ImageDraw.Draw(plate).rounded_rectangle(
            (0, 0, w * 3 - 1, h * 3 - 1),
            21,
            fill=bg,
            outline=TEXT if self.focus_get() == self else bg,
            width=4,
        )
        self.photo = ImageTk.PhotoImage(plate.resize((w, h), Image.Resampling.LANCZOS))
        self.create_image(0, 0, image=self.photo, anchor="nw")
        if self.icon:
            self.create_text(
                (w - self.span) // 2 - 4,
                h // 2,
                text=self.icon,
                font=("Segoe MDL2 Assets", -15),
                fill=fg,
            )
        self.create_text(
            w // 2 + (12 if self.icon else 0),
            h // 2 - 1,
            text=self.title,
            font=self.face,
            fill=fg,
        )


def segments(parent, variable, choices, callback=None, **pack):
    rail = row(parent, INK, **pack)
    buttons = {}

    def sync(*_):
        for value, button in buttons.items():
            button.selected = variable.get() == value
            button.paint()
        if callback:
            callback()

    for index, (value, title) in enumerate(choices):
        rail.columnconfigure(index, weight=1, uniform="choice")
        button = Button(
            rail,
            title,
            lambda v=value: variable.set(v),
            flat=True,
            width=1,
            height=31,
            face=("Segoe UI Semibold", -13),
        )
        button.grid(row=0, column=index, padx=2, pady=3, sticky="ew")
        buttons[value] = button
    variable.trace_add("write", sync)
    for value, button in buttons.items():
        button.selected = variable.get() == value
    return buttons


def check(parent, title, variable):
    line = row(parent, pady=4)
    box = tk.Canvas(
        line, width=18, height=18, bg=PANEL, bd=0, highlightthickness=0, takefocus=1
    )
    box.pack(side="left")
    caption = label(line, title, SMALL)
    caption.pack(side="left", padx=9)

    def paint(*_):
        box.delete("all")
        box.create_rectangle(
            1,
            1,
            16,
            16,
            fill=ACCENT if variable.get() else FIELD,
            outline=TEXT
            if box.focus_get() == box
            else ACCENT
            if variable.get()
            else "#686d82",
        )
        if variable.get():
            box.create_line(4, 9, 7, 12, 13, 5, width=2, fill=INK)

    def toggle(event):
        variable.set(not variable.get())

    for widget in (caption, box):
        widget.configure(cursor="hand2")
        widget.bind("<Button-1>", toggle)
    box.bind("<space>", toggle)
    box.bind("<FocusIn>", paint)
    box.bind("<FocusOut>", paint)
    variable.trace_add("write", paint)
    paint()


def brand_mark(size):
    icon = Path(__file__).resolve().parents[1] / "assets" / "mattewing.ico"
    with Image.open(icon) as artwork:
        return ImageTk.PhotoImage(artwork.ico.getimage((size, size)))
