"""Offline regressions with no weights or accelerator required."""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock

from PIL import Image

from ben3_app.engine import BEN3Engine, InferenceConfig, OutputOptions
from ben3_app.preview import checker


class EngineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.engine = BEN3Engine()
        self.cfg = InferenceConfig(device="cpu")
        self.model = Mock()
        self.engine._model = self.model
        self.engine._loaded_signature = ("cpu", False, self.cfg.repo_id)
        self.fg = Image.new("RGBA", (4, 3), (50, 60, 70, 0))
        self.mask = self.fg.getchannel("A")
        self.model.inference.side_effect = lambda im: (self.fg.copy(), self.mask.copy())

    def test_repeated_export_keeps_preview_alive(self):
        for fmt in ("PNG", "WEBP", "JPEG", "PNG"):
            out = self.folder / ("test." + fmt.lower())
            self.engine.export(
                self.fg, self.mask, out, OutputOptions(file_format=fmt, save_mask=True)
            )
            with Image.open(out) as opened:
                self.assertEqual(opened.format, fmt)
                if fmt == "JPEG":
                    self.assertEqual(opened.getpixel((0, 0)), (255, 255, 255))
                else:
                    self.assertEqual(opened.getpixel((0, 0))[3], 0)
            self.assertTrue((self.folder / "test_mask.png").exists())
            self.assertEqual(self.fg.getpixel((0, 0))[3], 0)

    def test_background_and_mask(self):
        for mode, expected in (("solid", (10, 20, 30, 255)), ("mask", 0)):
            opts = OutputOptions(mode=mode, bg_color=(10, 20, 30))
            img = self.engine.compose_output(self.fg, self.mask, opts)
            self.assertEqual(img.getpixel((0, 0)), expected)

    def test_no_reload_or_cleanup_between_images(self):
        self.engine._trim_memory = Mock()
        for size in (512, 768, 1024):
            self.cfg.image_size = size
            self.engine.process_pil_image(self.fg, self.cfg)
            self.assertEqual(self.model.image_size, size)
        self.engine._trim_memory.assert_not_called()

    def test_collisions_and_cancellation(self):
        src = self.folder / "input.png"
        self.fg.save(src)
        stop = threading.Event()

        def batch():
            return self.engine.process_batch(
                [src, src], self.folder, self.cfg, OutputOptions(), stop
            )

        self.assertEqual(batch(), (2, 0))
        self.assertTrue((self.folder / "input_nobg_2.png").exists())
        stop.set()
        self.assertEqual(batch(), (0, 0))
        self.assertEqual(self.model.inference.call_count, 2)

    def test_checker_fills_narrow_and_odd_previews(self):
        for size in [(1, 100), (427, 11), (187, 253)]:
            bg = checker(size)
            self.assertEqual(bg.getchannel("A").getextrema(), (255, 255))


if __name__ == "__main__":
    unittest.main()
