from __future__ import annotations

import gc
import os
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional, Tuple

from PIL import Image

APP_ROOT = Path(__file__).resolve().parent.parent
PORTABLE = (APP_ROOT / "runtime" / "pythonw.exe").is_file()
LOCAL_MODEL = APP_ROOT / "models" / "ben3.pth"
if PORTABLE:
    os.environ["HF_HUB_OFFLINE"] = "1"
DEFAULT_CACHE_DIR = APP_ROOT / ".cache" / "huggingface"
os.environ.setdefault("HF_HOME", str(DEFAULT_CACHE_DIR))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
SUPPORTED_VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def get_process_memory_mb() -> float:
    """Return current process RSS / WorkingSet in MB using Windows API (zero extra deps)."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            psapi.GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                wintypes.DWORD,
            ]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            if psapi.GetProcessMemoryInfo(
                k32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
            ):
                return counters.WorkingSetSize / (1024 * 1024)
        except Exception:
            pass
    return 0.0


def get_cuda_info() -> Tuple[bool, str, float]:
    """Detect NVIDIA GPU without importing torch at startup (keeps idle RAM ~40 MB)."""
    if os.name == "nt":
        try:
            import subprocess

            res = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=2,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if res.returncode == 0 and res.stdout.strip():
                first_line = res.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first_line.split(",")]
                if len(parts) >= 2:
                    return True, parts[0], float(parts[1]) / 1024.0
        except Exception:
            pass
    # Auto mode checks torch at inference time, even without nvidia-smi.
    return False, "CPU Only", 0.0


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


@dataclass
class InferenceConfig:
    device: str = "auto"  # "auto", "cuda", "cpu"
    image_size: int = 1024
    use_fp16: bool = True
    repo_id: str = "PramaLLC/BEN3"
    weights_path: Optional[str] = None


@dataclass
class OutputOptions:
    mode: str = "transparent"  # "transparent", "solid", "mask"
    file_format: str = "PNG"  # "PNG", "WEBP", "JPEG"
    bg_color: Tuple[int, int, int] = (255, 255, 255)
    save_mask: bool = False


def available_output(folder: Path, stem: str, extension: str, save_mask=False) -> Path:
    suffix = ""
    index = 1
    while True:
        base = f"{stem}_nobg{suffix}"
        target = folder / (base + extension)
        if not target.exists() and not (
            save_mask and (folder / (base + "_mask.png")).exists()
        ):
            return target
        index += 1
        suffix = f"_{index}"


class BEN3Engine:
    """Lazy-loading, memory-conscious wrapper around PramaLLC/BEN3."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._model = None
        self._loaded_signature: Optional[Tuple[str, bool, Optional[str]]] = None
        self.last_used_at: float = 0.0

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def active_device_label(self) -> str:
        if self._model is None:
            return "Not Loaded"
        dev = str(self._model.device)
        if self._model.use_fp16:
            return f"{dev.upper()} (FP16)"
        return f"{dev.upper()} (FP32)"

    def _resolve_device(self, requested: str) -> str:
        if requested != "auto":
            return requested
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            return "cpu"

    def ensure_loaded(
        self,
        config: InferenceConfig,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> None:
        if config.image_size <= 0:
            raise ValueError("Resolution must be positive")
        resolved_device = self._resolve_device(config.device)
        use_fp16 = bool(config.use_fp16 and resolved_device.startswith("cuda"))
        sig = (
            resolved_device,
            use_fp16,
            config.weights_path or config.repo_id,
        )

        with self._lock:
            if self._model is not None and self._loaded_signature == sig:
                # BEN3 reads this when resizing each input. Weights are size independent.
                self._model.image_size = int(config.image_size)
                self.last_used_at = time.monotonic()
                return

            if self._model is not None:
                if status_callback:
                    status_callback("Reloading model with new settings...")
                self.unload()

            if status_callback:
                status_callback("Loading BEN3...")

            from ben3 import BEN3
            from ben3.model import DPTSegmentation
            from huggingface_hub import hf_hub_download
            import torch

            ckpt_path = config.weights_path
            if not ckpt_path and config.repo_id == "PramaLLC/BEN3":
                if LOCAL_MODEL.is_file():
                    ckpt_path = str(LOCAL_MODEL)
                elif PORTABLE:
                    raise FileNotFoundError(
                        "Missing models/ben3.pth. Extract the entire Mattewing ZIP again."
                    )
            if not ckpt_path:
                DEFAULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                try:
                    ckpt_path = hf_hub_download(
                        config.repo_id, "ben3.pth", local_files_only=True
                    )
                except FileNotFoundError:
                    if status_callback:
                        status_callback("Downloading BEN3 weights (about 443 MB)...")
                    ckpt_path = hf_hub_download(config.repo_id, "ben3.pth")

            # Mirror BEN3 initialization once. Transformers versions differ in
            # encoder key names, so adapt before strict loading, not after a
            # failed construction with a second model resident on the GPU.
            obj = BEN3.__new__(BEN3)
            obj.image_size = int(config.image_size)
            obj._requested_fp16 = bool(use_fp16)
            obj.device = torch.device(resolved_device)
            obj.use_fp16 = obj._requested_fp16 and obj.device.type == "cuda"
            obj.fp = torch.float16 if obj.use_fp16 else torch.float32
            obj.amp_dtype = torch.float16
            obj.model = DPTSegmentation().to(device=obj.device, dtype=obj.fp).eval()

            sd = torch.load(ckpt_path, map_location="cpu", weights_only=True)
            if any(
                k.startswith("encoder.model.layer.") for k in obj.model.state_dict()
            ):
                sd = {
                    (
                        k.replace("encoder.layer.", "encoder.model.layer.", 1)
                        if k.startswith("encoder.layer.")
                        else k
                    ): v
                    for k, v in sd.items()
                }
            obj.model.load_state_dict(sd, strict=True)
            del sd

            obj._imagenet_mean = torch.tensor(
                [0.485, 0.456, 0.406], dtype=torch.float32, device=obj.device
            ).view(1, 3, 1, 1)
            obj._imagenet_std = torch.tensor(
                [0.229, 0.224, 0.225], dtype=torch.float32, device=obj.device
            ).view(1, 3, 1, 1)
            obj._compiled = False
            obj._compile_mode = "reduce-overhead"
            self._model = obj

            self._loaded_signature = sig
            self.last_used_at = time.monotonic()

    def unload(self) -> None:
        """Explicitly release model weights from RAM and VRAM."""
        with self._lock:
            if self._model is not None:
                try:
                    if hasattr(self._model, "model"):
                        self._model.model = None
                except Exception:
                    pass
                self._model = None
            self._loaded_signature = None
        self._trim_memory(trim_working_set=True)

    @staticmethod
    def _trim_memory(trim_working_set: bool = False) -> None:
        gc.collect()
        try:
            import sys

            if "torch" in sys.modules:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    if hasattr(torch.cuda, "ipc_collect"):
                        torch.cuda.ipc_collect()
        except Exception:
            pass
        if trim_working_set and os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes

                k32 = ctypes.WinDLL("kernel32", use_last_error=True)
                k32.GetCurrentProcess.restype = wintypes.HANDLE
                psapi = ctypes.WinDLL("psapi", use_last_error=True)
                psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
                psapi.EmptyWorkingSet.restype = wintypes.BOOL
                psapi.EmptyWorkingSet(k32.GetCurrentProcess())
            except Exception:
                pass

    @staticmethod
    def compose_output(
        foreground: Image.Image,
        mask: Image.Image,
        options: OutputOptions,
    ) -> Image.Image:
        if options.mode == "mask":
            return mask.convert("L")
        if options.mode == "solid":
            bg = Image.new("RGBA", foreground.size, (*options.bg_color, 255))
            composited = Image.alpha_composite(bg, foreground)
            if options.file_format.upper() == "JPEG":
                return composited.convert("RGB")
            return composited
        # transparent mode
        if options.file_format.upper() == "JPEG":
            # JPEG does not support alpha; fall back to white background
            bg = Image.new("RGBA", foreground.size, (255, 255, 255, 255))
            return Image.alpha_composite(bg, foreground).convert("RGB")
        return foreground

    @staticmethod
    def save_image(image: Image.Image, path: Path, file_format: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fmt = file_format.upper()
        if fmt == "JPEG":
            image.convert("RGB").save(path, format="JPEG", quality=95, optimize=True)
        elif fmt == "WEBP":
            image.save(path, format="WEBP", quality=95, method=4)
        else:
            image.save(path, format="PNG", compress_level=4)

    def process_pil_image(
        self,
        image: Image.Image,
        config: InferenceConfig,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> Tuple[Image.Image, Image.Image]:
        with self._lock:
            self.ensure_loaded(config, status_callback=status_callback)
            self.last_used_at = time.monotonic()
            # BEN3 handles EXIF orientation and RGB conversion internally.
            fg, mask = self._model.inference(image)
            self.last_used_at = time.monotonic()
            return fg, mask

    def process_file(
        self,
        input_path: Path,
        output_path: Path,
        config: InferenceConfig,
        options: OutputOptions,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> Path:
        with Image.open(input_path) as img:
            fg, mask = self.process_pil_image(img, config, status_callback)
        with fg, mask:
            self.export(fg, mask, output_path, options)
        return output_path

    def export(self, foreground, mask, path: Path, options: OutputOptions) -> None:
        """Save without closing the foreground borrowed by transparent output."""
        output = self.compose_output(foreground, mask, options)
        try:
            self.save_image(output, path, options.file_format)
            if options.save_mask and options.mode != "mask":
                self.save_image(mask, path.with_name(f"{path.stem}_mask.png"), "PNG")
        finally:
            if output is not foreground and output is not mask:
                output.close()

    def process_batch(
        self,
        input_paths: Iterable[Path],
        output_dir: Path,
        config: InferenceConfig,
        options: OutputOptions,
        cancel_event: threading.Event,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> Tuple[int, int]:
        paths = list(input_paths)
        total = len(paths)
        if total == 0:
            return 0, 0

        ext = {"PNG": ".png", "WEBP": ".webp", "JPEG": ".jpg"}[
            options.file_format.upper()
        ]
        output_dir.mkdir(parents=True, exist_ok=True)

        done = 0
        failed = 0
        if not cancel_event.is_set():
            self.ensure_loaded(config, status_callback=status_callback)
        for idx, src in enumerate(paths, start=1):
            if cancel_event.is_set():
                break
            if progress_callback:
                progress_callback(
                    idx - 1, total, f"Processing {src.name} ({idx}/{total})..."
                )
            try:
                dst = available_output(output_dir, src.stem, ext, options.save_mask)
                self.process_file(src, dst, config, options)
                done += 1
            except Exception:
                failed += 1

        if progress_callback:
            progress_callback(done + failed, total, f"Completed {done}/{total}")
        return done, failed

    def process_video(
        self,
        video_path: Path,
        output_path: Path,
        config: InferenceConfig,
        webm: bool = False,
        bg_color: Tuple[int, int, int] = (0, 255, 0),
        batch: int = 1,
        add_audio: bool = True,
        status_callback: Optional[Callable[[str], None]] = None,
    ) -> str:
        with self._lock:
            self.ensure_loaded(config, status_callback=status_callback)
            self.last_used_at = time.monotonic()
            if status_callback:
                status_callback(f"Segmenting video {video_path.name}...")
            result = self._model.segment_video(
                video_path=str(video_path),
                output_path=str(output_path),
                batch=max(1, int(batch)),
                print_frames_processed=False,
                webm=bool(webm),
                rgb_value=bg_color,
                add_audio=bool(add_audio and has_ffmpeg()),
            )
            self.last_used_at = time.monotonic()
            return result
