from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from typing import List, Optional, Tuple

from PIL import Image, ImageGrab, ImageOps

from .engine import (
    APP_ROOT,
    PORTABLE,
    BEN3Engine,
    InferenceConfig,
    OutputOptions,
    SUPPORTED_IMAGE_EXTS,
    SUPPORTED_VIDEO_EXTS,
    get_cuda_info,
    get_process_memory_mb,
    has_ffmpeg,
)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except Exception:
    DND_FILES = None
    TkinterDnD = None
    HAS_DND = False


from queue import SimpleQueue
from .controls import (
    INK,
    PANEL,
    LINE,
    TEXT,
    MUTED,
    ACCENT,
    ACTIVE,
    MINT,
    BODY,
    SMALL,
    BOLD,
    TITLE,
    label,
    row,
    Button,
    check,
    brand_mark,
    segments,
)
from .preview import Preview
from .engine import available_output

EXT = {"PNG": ".png", "WEBP": ".webp", "JPEG": ".jpg"}
IDLE_UNLOAD_SECONDS = 180  # 3 minutes


def _enable_dpi_awareness() -> None:
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                import ctypes

                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


class BEN3DesktopApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Mattewing \u2014 Background Remover")
        width = min(1240, root.winfo_screenwidth() - 50)
        height = min(840, root.winfo_screenheight() - 110)
        root.geometry(
            f"{width}x{height}+{max(0,(root.winfo_screenwidth()-width)//2)}+24"
        )
        self.root.minsize(900, 500)
        self.root.configure(bg=INK)

        ico_path = APP_ROOT / "assets" / "mattewing.ico"
        if ico_path.exists():
            try:
                self.root.iconbitmap(default=str(ico_path))
            except Exception:
                pass

        self.engine = BEN3Engine()
        self.events = SimpleQueue()

        # Current single-image state (kept minimal in RAM)
        self.current_input_path: Optional[Path] = None
        self.current_original: Optional[Image.Image] = None
        self.current_foreground: Optional[Image.Image] = None
        self.current_mask: Optional[Image.Image] = None
        self.last_saved_path: Optional[Path] = None
        # Worker state
        self.is_busy = False
        self.cancel_event = threading.Event()
        self.bg_color_rgb: Tuple[int, int, int] = (255, 255, 255)

        # Tk Variables
        self.var_device = tk.StringVar(value="cpu" if PORTABLE else "auto")
        self.var_size = tk.StringVar(value="768" if PORTABLE else "1024")
        self.var_out_mode = tk.StringVar(value="transparent")
        self.var_format = tk.StringVar(value="PNG")
        self.var_save_mask = tk.BooleanVar(value=False)
        self.var_auto_save = tk.BooleanVar(value=False)
        self.var_auto_unload = tk.BooleanVar(value=True)
        self.var_view_mode = tk.StringVar(value="original")  # result, original, mask
        self.var_status = tk.StringVar(
            value="Ready — drop an image, open a file, or press Ctrl+V to paste."
        )
        self.var_model_state = tk.StringVar(value="Model: Not Loaded (0 MB)")
        self.var_ram_state = tk.StringVar(value="RAM: -- MB")
        self.var_progress = tk.DoubleVar(value=0.0)

        self._build_ui()
        self._bind_events()
        self._schedule_memory_monitor()

        self._poll()
        if PORTABLE:
            self.hardware.configure(text="Portable edition · CPU")
            self.devices["auto"].enable(False)
            self.devices["cuda"].enable(False)
        else:
            threading.Thread(target=self._detect, daemon=True).start()

    def _build_ui(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor=INK,
            background=ACCENT,
            borderwidth=0,
            bordercolor=INK,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
        )
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT, font=BODY)
        style.map(
            "TCheckbutton",
            background=[("active", PANEL)],
            foreground=[("disabled", MUTED)],
        )
        style.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=SMALL)
        style.configure(
            "Vertical.TScrollbar",
            background=LINE,
            troughcolor=PANEL,
            borderwidth=0,
            arrowsize=10,
            bordercolor=PANEL,
            lightcolor=LINE,
            darkcolor=LINE,
            arrowcolor=MUTED,
        )
        bar = row(self.root, PANEL)
        self.logo = brand_mark(40)
        label(bar, image=self.logo).pack(side="left", padx=(18, 7), pady=13)
        label(bar, "Mattewing", ("Segoe UI", -22, "bold")).pack(
            side="left", padx=(0, 20)
        )
        tk.Frame(bar, bg=LINE, width=1, height=26).pack(side="left", padx=(0, 16))
        self.btn_open = Button(bar, "Open image", self.on_open_image, icon="\ue8e5")
        self.btn_open.pack(side="left")
        self.btn_batch = Button(bar, "Batch", self.on_batch, icon="\ue8b6", flat=True)
        self.btn_batch.pack(side="left", padx=6)
        self.btn_video = Button(
            bar, "Video", self.on_video_dialog, icon="\ue714", flat=True
        )
        self.btn_video.pack(side="left")
        self.btn_save = Button(bar, "Save as", self.on_save_as, icon="\ue74e")
        self.btn_save.pack(side="right", padx=(10, 18))
        self.btn_run = Button(
            bar, "Remove background", self.on_remove_bg, True, icon="\ue7a7"
        )
        self.btn_run.pack(side="right")

        footer = row(self.root, PANEL, side="bottom")
        self.btn_cancel = Button(
            footer, "Cancel batch", self.on_cancel_batch, height=29
        )
        label(footer, textvariable=self.var_ram_state, face=SMALL, color=MUTED).pack(
            side="right", padx=16
        )
        label(footer, textvariable=self.var_model_state, face=SMALL, color=MUTED).pack(
            side="right"
        )
        label(footer, textvariable=self.var_status, face=SMALL, anchor="w").pack(
            side="left", fill="x", expand=True, padx=18, pady=9
        )
        track = tk.Frame(self.root, bg=INK, height=3)
        track.pack(side="bottom", fill="x")
        self.progress_bar = ttk.Progressbar(track, variable=self.var_progress)
        self.progress_bar.place(relwidth=1, relheight=1)

        inspector = tk.Frame(self.root, width=316, bg=PANEL)
        inspector.pack(side="right", fill="y")
        inspector.pack_propagate(False)
        self.scroll = tk.Canvas(
            inspector, bg=PANEL, bd=0, highlightthickness=0, width=1
        )
        scrollbar = ttk.Scrollbar(inspector, command=self.scroll.yview)
        self.scroll.configure(yscrollcommand=scrollbar.set)
        self.scroll.pack(side="left", fill="both", expand=True)
        panel = tk.Frame(self.scroll, bg=PANEL)
        window = self.scroll.create_window(0, 0, anchor="nw", window=panel)

        def resize(event):
            self.scroll.itemconfigure(window, width=self.scroll.winfo_width())
            self.scroll.configure(scrollregion=self.scroll.bbox("all"))
            if panel.winfo_reqheight() > self.scroll.winfo_height():
                scrollbar.pack(side="right", fill="y")
            else:
                scrollbar.pack_forget()
                self.scroll.yview_moveto(0)

        self.scroll.bind("<Configure>", resize)
        panel.bind("<Configure>", resize)

        def wheel(event):
            if (
                str(event.widget).startswith(str(self.scroll))
                and panel.winfo_reqheight() > self.scroll.winfo_height()
            ):
                self.scroll.yview_scroll(-int(event.delta / 120), "units")

        self.root.bind("<MouseWheel>", wheel)

        def show_focus(event):
            widget = event.widget
            if not str(widget).startswith(str(panel)):
                return
            y = widget.winfo_rooty() - self.scroll.winfo_rooty()
            bottom = y + widget.winfo_height()
            height = self.scroll.winfo_height()
            if y < 0 or bottom > height:
                shift = y - 5 if y < 0 else bottom - height + 5
                self.scroll.yview_moveto(
                    (self.scroll.canvasy(0) + shift) / panel.winfo_height()
                )

        self.root.bind("<FocusIn>", show_focus)
        settings = row(panel, padx=18, pady=12)
        label(settings, "Background", TITLE).pack(anchor="w", pady=(0, 10))
        segments(
            settings,
            self.var_out_mode,
            [("transparent", "Transparent"), ("solid", "Color"), ("mask", "Mask")],
            self._options_changed,
        )
        colors = row(settings, pady=(11, 0))
        for color in ("#ffffff", "#161616", "#00ff00", "#85caff", "#ffcfbb"):
            swatch = tk.Canvas(
                colors,
                width=26,
                height=29,
                bg=PANEL,
                highlightthickness=0,
                cursor="hand2",
                takefocus=1,
            )
            swatch.create_oval(2, 3, 24, 25, fill=color, outline="#65697a")
            swatch.pack(side="left", padx=(0, 5))
            for key in ("<Button-1>", "<space>", "<Return>"):
                swatch.bind(key, lambda e, c=color: self._choose(c))
            swatch.bind("<FocusIn>", lambda e: e.widget.configure(bg=ACTIVE))
            swatch.bind("<FocusOut>", lambda e: e.widget.configure(bg=PANEL))
        self.custom = Button(
            colors, "#FFFFFF", self.on_pick_color, icon="\ue790", height=31, face=SMALL
        )
        self.custom.pack(side="right")

        def section(title):
            tk.Frame(settings, bg=LINE, height=1).pack(fill="x", pady=11)
            label(settings, title, TITLE).pack(anchor="w", pady=(0, 7))

        section("Export")
        segments(
            settings,
            self.var_format,
            [("PNG", "PNG"), ("WEBP", "WebP"), ("JPEG", "JPEG")],
            self._options_changed,
            pady=(0, 6),
        )
        self.warning = label(
            settings, "JPEG replaces transparency with white.", SMALL, "#ffd499"
        )
        check(settings, "Save a separate mask PNG", self.var_save_mask)
        check(settings, "Auto-save beside source image", self.var_auto_save)
        Button(
            settings,
            "Open output folder",
            self.on_open_output_folder,
            icon="\ue8b7",
            height=32,
            face=SMALL,
        ).pack(fill="x", pady=(5, 0))
        section("Model settings")
        self.hardware = label(
            settings, "Checking hardware…", SMALL, MINT, wraplength=260, justify="left"
        )
        self.hardware.pack(anchor="w")
        label(settings, "Device", SMALL, MUTED).pack(anchor="w", pady=(7, 4))
        self.devices = segments(
            settings,
            self.var_device,
            [("auto", "Auto"), ("cuda", "CUDA"), ("cpu", "CPU")],
        )
        label(settings, "Inference resolution", SMALL, MUTED).pack(
            anchor="w", pady=(7, 4)
        )
        segments(settings, self.var_size, [(x, x) for x in ("512", "768", "1024")])
        hints = {
            "512": "Fastest · lowest memory",
            "768": "Balanced speed and detail",
            "1024": "Most detail · highest memory",
        }
        hint = label(settings, hints[self.var_size.get()], SMALL, MUTED)
        hint.pack(anchor="w", pady=(4, 6))
        self.var_size.trace_add(
            "write", lambda *_: hint.configure(text=hints[self.var_size.get()])
        )
        check(settings, "Unload after 3 minutes idle", self.var_auto_unload)
        self.btn_unload = Button(
            settings, "Unload model", self.on_unload_model, height=32, face=SMALL
        )
        self.btn_unload.pack(fill="x", pady=(5, 0))

        workspace = tk.Frame(self.root, bg=INK)
        workspace.pack(fill="both", expand=True)
        header = row(workspace, padx=20, pady=(15, 0))
        switch = tk.Frame(header, width=320, height=37, bg=INK)
        switch.pack(side="right")
        switch.pack_propagate(False)
        self.views = segments(
            switch,
            self.var_view_mode,
            [
                ("original", "Original"),
                ("result", "Result"),
                ("mask", "Mask"),
                ("compare", "Compare"),
            ],
            self._refresh_preview,
        )
        self.filename = label(header, "Preview", BOLD, anchor="w")
        self.filename.pack(side="left", fill="x", expand=True)
        self.canvas = Preview(workspace, self, HAS_DND)
        self.canvas.pack(fill="both", expand=True)
        self._set_busy(False)

    def _choose(self, color):
        self.bg_color_rgb = tuple(bytes.fromhex(color[1:]))
        self.custom.title = color.upper()
        self.custom.paint()
        self.var_out_mode.set("solid")

    def _options_changed(self):
        if self.var_format.get() == "JPEG" and self.var_out_mode.get() == "transparent":
            self.warning.pack(anchor="w")
        else:
            self.warning.pack_forget()
        if self.current_foreground:
            if self.var_view_mode.get() != "compare":
                self.var_view_mode.set("result")
            else:
                self._refresh_preview()

    def _refresh_preview(self):
        self.canvas.render()

    def _detect(self):
        ok, name, vram = get_cuda_info()
        self.events.put(
            lambda: self.hardware.configure(
                text=f"{name} · {vram:.1f} GB"
                if ok
                else "Auto checks for CUDA at first use"
            )
        )

    def _poll(self):
        self.root.after(35, self._poll)
        while not self.events.empty():
            self.events.get()()

    def _status(self, message):
        self.events.put(lambda: self.var_status.set(message))

    def _job(self, task, finish, message, batch=False):
        self._set_busy(True, batch)
        self.var_status.set(message)
        self.var_progress.set(0)
        if not batch:
            self.progress_bar.configure(mode="indeterminate")
            self.progress_bar.start(16)

        def complete(value=None, error=None):
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            self.var_progress.set(0)
            self._set_busy(False)
            if error:
                self.var_status.set("Could not complete operation")
                messagebox.showerror("Mattewing", error)
            else:
                finish(value)
            self._update_memory_labels()

        def worker():
            try:
                result = task()
            except Exception as exc:
                self.events.put(
                    lambda error=str(exc) or type(exc).__name__: complete(error=error)
                )
            else:
                self.events.put(lambda: complete(result))

        threading.Thread(target=worker, daemon=True).start()

    def _bind_events(self) -> None:
        self.root.bind("<Control-v>", lambda _e: self.on_paste_image())
        self.root.bind("<Control-V>", lambda _e: self.on_paste_image())
        self.root.bind("<Control-o>", lambda _e: self.on_open_image())
        self.root.bind("<Control-s>", lambda _e: self.on_save_as())
        self.root.bind("<Control-Return>", lambda e: self.on_remove_bg())
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        if HAS_DND:
            try:
                self.root.drop_target_register(DND_FILES)
                self.root.dnd_bind("<<Drop>>", self._on_drop_files)
            except Exception:
                pass

    def _on_drop_files(self, event) -> None:
        if self.is_busy:
            return
        paths = [Path(p) for p in self.root.tk.splitlist(event.data)]
        if not paths:
            return
        if len(paths) == 1 and paths[0].is_file():
            ext = paths[0].suffix.lower()
            if ext in SUPPORTED_IMAGE_EXTS:
                self._load_image_from_path(paths[0])
                return
            if ext in SUPPORTED_VIDEO_EXTS:
                self.on_video_dialog(initial_video=paths[0])
                return
        # Multiple files or directory -> batch flow
        collected: List[Path] = []
        for p in paths:
            if p.is_dir():
                collected.extend(
                    f
                    for f in sorted(p.iterdir())
                    if f.is_file() and f.suffix.lower() in SUPPORTED_IMAGE_EXTS
                )
            elif p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTS:
                collected.append(p)
        if collected:
            self._start_batch(collected)

    def _current_config(self) -> InferenceConfig:
        return InferenceConfig(
            device=self.var_device.get(),
            image_size=int(self.var_size.get()),
            use_fp16=True,
        )

    def _current_options(self) -> OutputOptions:
        return OutputOptions(
            mode=self.var_out_mode.get(),
            file_format=self.var_format.get(),
            bg_color=self.bg_color_rgb,
            save_mask=self.var_save_mask.get(),
        )

    def _close_current_images(self) -> None:
        for attr in ("current_original", "current_foreground", "current_mask"):
            img = getattr(self, attr)
            if img is not None:
                try:
                    img.close()
                except Exception:
                    pass
                setattr(self, attr, None)

    def _load_image_from_path(self, path: Path) -> None:
        def decode():
            with Image.open(path) as raw:
                ImageOps.exif_transpose(raw, in_place=True)
                return raw.convert("RGBA" if raw.has_transparency_data else "RGB")

        self._job(decode, lambda img: self._display(img, path), "Opening image…")

    def on_open_image(self) -> None:
        if self.is_busy:
            return
        file_path = filedialog.askopenfilename(
            title="Select Image",
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif"),
                ("All Files", "*.*"),
            ],
        )
        if file_path:
            self._load_image_from_path(Path(file_path))

    def on_paste_image(self) -> None:
        if self.is_busy:
            return
        try:
            clip = ImageGrab.grabclipboard()
        except Exception:
            clip = None
        if isinstance(clip, list) and clip:
            first = Path(clip[0])
            if first.is_file() and first.suffix.lower() in SUPPORTED_IMAGE_EXTS:
                self._load_image_from_path(first)
                return
        if isinstance(clip, Image.Image):
            self._display(ImageOps.exif_transpose(clip).convert("RGBA"))
        else:
            self.var_status.set("Clipboard does not contain an image.")

    def on_pick_color(self) -> None:
        rgb, hex_val = colorchooser.askcolor(
            color="#%02x%02x%02x" % self.bg_color_rgb,
            title="Choose Solid Background Color",
        )
        if rgb and hex_val:
            self._choose(hex_val)

    def _set_busy(self, busy, batch_mode=False):
        self.is_busy = busy
        for button in (
            self.btn_open,
            self.btn_batch,
            self.btn_video,
            self.canvas.browse,
        ):
            button.enable(not busy)
        self.btn_run.enable(not busy and self.current_original is not None)
        self.btn_save.enable(not busy and self.current_foreground is not None)
        self.btn_unload.enable(not busy and self.engine.is_loaded)
        for value, button in self.views.items():
            button.enable(value == "original" or self.current_foreground is not None)
        if busy and batch_mode:
            self.btn_cancel.pack(side="right", padx=10)
        else:
            self.btn_cancel.pack_forget()

    def _display(self, image, path=None):
        self._close_current_images()
        self.current_input_path = path
        self.current_original = image
        self.last_saved_path = None
        self.filename.configure(text=path.name if path else "Clipboard")
        self.canvas.cache.clear()
        self.canvas.fraction = 0.5
        self.var_view_mode.set("original")
        self._set_busy(False)
        self.var_status.set(
            f"{image.width} × {image.height} px    ·    Press Ctrl+Enter to remove background"
        )

    def on_remove_bg(self):
        if self.is_busy or not self.current_original:
            return
        source = self.current_original
        cfg, opts = self._current_config(), self._current_options()
        path = self.current_input_path if self.var_auto_save.get() else None
        started = time.perf_counter()

        def task():
            fg, mask = self.engine.process_pil_image(source, cfg, self._status)
            elapsed = time.perf_counter() - started
            saved = None
            warning = None
            if path:
                try:
                    self._status("Saving image…")
                    target = available_output(
                        path.parent, path.stem, EXT[opts.file_format], opts.save_mask
                    )
                    self.engine.export(fg, mask, target, opts)
                    saved = target
                except Exception as exc:
                    warning = str(exc)
            return fg, mask, elapsed, saved, warning

        def finish(result):
            for img in (self.current_foreground, self.current_mask):
                if img is not None:
                    img.close()
            (
                self.current_foreground,
                self.current_mask,
                elapsed,
                self.last_saved_path,
                warning,
            ) = result
            self.canvas.cache.clear()
            self.var_view_mode.set("result")
            self._set_busy(False)
            note = (
                f"Saved {self.last_saved_path.name}"
                if self.last_saved_path
                else "Ready to save"
            )
            self.var_status.set(
                f"{source.width} × {source.height} px    ·    {cfg.image_size}    ·    {elapsed:.2f} s    ·    {note}"
            )
            if warning:
                messagebox.showerror(
                    "Auto-save failed",
                    warning + "\nUse Save as to choose another location.",
                )

        self._job(task, finish, "Removing background…")

    def on_save_as(self):
        if self.is_busy or self.current_foreground is None:
            return
        opts = self._current_options()
        ext = EXT[opts.file_format]
        path = self.current_input_path
        formats = [opts.file_format] + [k for k in EXT if k != opts.file_format]
        name = filedialog.asksaveasfilename(
            title="Save output image",
            initialdir=str(path.parent if path else APP_ROOT),
            initialfile=(f"{path.stem}_nobg" if path else "cutout") + ext,
            defaultextension=ext,
            filetypes=[(fmt, "*" + EXT[fmt]) for fmt in formats],
        )
        if not name:
            return
        target = Path(name)
        fmt = {".png": "PNG", ".webp": "WEBP", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(
            target.suffix.lower()
        )
        if not fmt:
            messagebox.showerror(
                "Unsupported extension", "Use .png, .webp, .jpg or .jpeg."
            )
            return
        if fmt == "JPEG" and opts.mode == "transparent" and opts.file_format != fmt:
            if not messagebox.askokcancel("JPEG", "Replace transparency with white?"):
                return
        opts.file_format = fmt
        companion = target.with_name(f"{target.stem}_mask.png")
        if opts.save_mask and opts.mode != "mask" and companion.exists():
            if not messagebox.askyesno("Replace mask?", f"Replace {companion.name}?"):
                return

        def finish(_):
            self.last_saved_path = target
            self.var_status.set(f"Saved {target.name}")

        self._job(
            lambda: self.engine.export(
                self.current_foreground, self.current_mask, target, opts
            ),
            finish,
            "Saving image…",
        )

    def on_batch(self):
        if self.is_busy:
            return
        menu = tk.Menu(
            self.root,
            tearoff=False,
            bg=PANEL,
            fg=TEXT,
            activebackground=ACTIVE,
            activeforeground=TEXT,
            font=BODY,
        )
        menu.add_command(
            label="Choose images…", command=lambda: self._pick_batch(False)
        )
        menu.add_command(label="Choose folder…", command=lambda: self._pick_batch(True))
        try:
            menu.tk_popup(
                self.btn_batch.winfo_rootx(), self.btn_batch.winfo_rooty() + 38
            )
        finally:
            menu.destroy()

    def _pick_batch(self, folder):
        if folder:
            name = filedialog.askdirectory(title="Select input folder")
            if not name:
                return
            paths = [
                p
                for p in sorted(Path(name).iterdir())
                if p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTS
            ]
            if not paths:
                messagebox.showinfo(
                    "No images", "No supported image files in this folder."
                )
                return
        else:
            paths = [
                Path(f)
                for f in filedialog.askopenfilenames(
                    title="Choose images",
                    filetypes=[
                        ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif")
                    ],
                )
            ]
        if paths:
            dest = filedialog.askdirectory(
                title="Select output folder", initialdir=str(paths[0].parent)
            )
            if dest:
                self._start_batch(paths, Path(dest))

    def _start_batch(self, paths, out_dir=None):
        out_dir = out_dir or paths[0].parent / "Mattewing"
        self.cancel_event.clear()
        cfg, opts = self._current_config(), self._current_options()

        def progress(done, total, msg):
            self.events.put(
                lambda: (
                    self.var_progress.set(100 * done / total),
                    self.var_status.set(msg),
                )
            )

        def finish(result):
            done, failed = result
            self.last_saved_path = out_dir
            state = (
                "Batch cancelled" if self.cancel_event.is_set() else "Batch finished"
            )
            note = f"{done} saved, {failed} failed"
            self.var_status.set(f"{state} · {note}")
            messagebox.showinfo(state, f"{note}\n{out_dir}")

        self._job(
            lambda: self.engine.process_batch(
                paths, out_dir, cfg, opts, self.cancel_event, progress, self._status
            ),
            finish,
            "Preparing batch…",
            batch=True,
        )

    def on_cancel_batch(self) -> None:
        self.cancel_event.set()
        self.var_status.set("Cancelling after current image...")

    def on_video_dialog(self, initial_video: Optional[Path] = None) -> None:
        if self.is_busy:
            return
        if initial_video is None:
            picked = filedialog.askopenfilename(
                title="Select Video",
                filetypes=[
                    ("Video Files", "*.mp4 *.mov *.avi *.mkv *.webm"),
                    ("All Files", "*.*"),
                ],
            )
            if not picked:
                return
            initial_video = Path(picked)

        ffmpeg_ok = has_ffmpeg()
        dlg = tk.Toplevel(self.root)
        dlg.title("Mattewing \u2014 Video Background Removal")
        dlg.geometry("510x330")
        dlg.configure(bg=PANEL)
        dlg.transient(self.root)
        dlg.grab_set()

        frame = tk.Frame(dlg, bg=PANEL)
        frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=14)

        tk.Label(
            frame,
            text=f"Input: {initial_video.name}",
            bg=PANEL,
            fg=TEXT,
            font=("Segoe UI Semibold", 10),
        ).pack(anchor="w", pady=(0, 10))

        var_webm = tk.BooleanVar(value=False)
        var_batch = tk.StringVar(value="1")

        chk_webm = ttk.Checkbutton(
            frame,
            text="Transparent VP9 WebM (requires ffmpeg)"
            if not ffmpeg_ok
            else "Transparent VP9 WebM",
            variable=var_webm,
        )
        chk_webm.pack(anchor="w", pady=4)
        if not ffmpeg_ok:
            chk_webm.configure(state=tk.DISABLED)

        ttk.Label(
            frame, text="Frame Batch Size (1 = lowest RAM/VRAM)", style="Muted.TLabel"
        ).pack(anchor="w", pady=(8, 2))
        ttk.Combobox(
            frame, textvariable=var_batch, values=["1", "2", "4"], state="readonly"
        ).pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            frame,
            text="MP4 uses your selected Solid Color (default green screen or custom).\n"
            + (
                "ffmpeg detected: audio will be preserved."
                if ffmpeg_ok
                else "Note: ffmpeg not found — MP4 outputs video without audio."
            ),
            bg=PANEL,
            fg=MUTED,
            justify=tk.LEFT,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 14))

        def start_video() -> None:
            use_webm = var_webm.get() and ffmpeg_ok
            ext = ".webm" if use_webm else ".mp4"
            out_path = available_output(initial_video.parent, initial_video.stem, ext)
            batch_sz = int(var_batch.get())
            bg_rgb = (
                self.bg_color_rgb if self.var_out_mode.get() == "solid" else (0, 255, 0)
            )
            cfg = self._current_config()
            dlg.destroy()

            def finish(path):
                self.last_saved_path = Path(path)
                self.var_status.set(f"Video saved to {path}")
                messagebox.showinfo("Video complete", str(path))

            self._job(
                lambda: self.engine.process_video(
                    initial_video,
                    out_path,
                    cfg,
                    webm=use_webm,
                    bg_color=bg_rgb,
                    batch=batch_sz,
                    add_audio=ffmpeg_ok,
                    status_callback=self._status,
                ),
                finish,
                "Preparing video…",
            )

        btn_row = tk.Frame(frame, bg=PANEL)
        btn_row.pack(fill=tk.X, side=tk.BOTTOM)
        Button(btn_row, "Start Video Processing", start_video, primary=True).pack(
            side=tk.RIGHT
        )
        Button(btn_row, "Cancel", dlg.destroy).pack(side=tk.RIGHT, padx=8)

    def on_unload_model(self) -> None:
        if self.is_busy:
            return
        self._job(
            self.engine.unload,
            lambda _: self.var_status.set("Model unloaded"),
            "Unloading model…",
        )

    def on_open_output_folder(self) -> None:
        target = self.last_saved_path or (
            self.current_input_path.parent if self.current_input_path else APP_ROOT
        )
        folder = target if target.is_dir() else target.parent
        if folder.exists():
            os.startfile(str(folder))

    def _update_memory_labels(self) -> None:
        ram_mb = get_process_memory_mb()
        self.var_ram_state.set(f"RAM {ram_mb:.0f} MB")
        self.var_model_state.set(f"BEN3 · {self.engine.active_device_label()}")

    def _schedule_memory_monitor(self) -> None:
        self._update_memory_labels()
        if (
            self.var_auto_unload.get()
            and not self.is_busy
            and self.engine.is_loaded
            and (time.monotonic() - self.engine.last_used_at) >= IDLE_UNLOAD_SECONDS
        ):
            self.on_unload_model()
        self.root.after(2000, self._schedule_memory_monitor)

    def on_close(self) -> None:
        if self.is_busy:
            self.cancel_event.set()
            self.var_status.set("Closing after the current operation…")
            self.root.after(200, self.on_close)
            return
        self._close_current_images()
        self.root.destroy()


def main() -> None:
    if os.name == "nt":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Mattewing.Desktop"
        )
    _enable_dpi_awareness()
    if HAS_DND and TkinterDnD is not None:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    BEN3DesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
