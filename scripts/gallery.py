"""Run the real Mattewing pipeline against the five supplied demo files."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageOps  # noqa: E402
from ben3_app.engine import BEN3Engine, InferenceConfig  # noqa: E402
from ben3_app.preview import checker  # noqa: E402


def main(source):
    output = ROOT / "docs" / "examples"
    output.mkdir(parents=True, exist_ok=True)
    engine = BEN3Engine()
    for name in ("dune", "alex-sofia", "jjk-i", "spongebob", "erin"):
        with Image.open(source / (name + ".jpg")) as raw:
            original = ImageOps.exif_transpose(raw).convert("RGB")
        result, mask = engine.process_pil_image(
            original, InferenceConfig(image_size=1024)
        )
        original.thumbnail((920, 640), Image.Resampling.LANCZOS)
        result = result.resize(original.size, Image.Resampling.LANCZOS)
        pair = Image.new("RGB", (original.width * 2 + 6, original.height), "#b4a2ff")
        pair.paste(original)
        pair.paste(
            Image.alpha_composite(checker(original.size), result),
            (original.width + 6, 0),
        )
        pair.save(output / (name + ".webp"), quality=90, method=6, exif=b"")
        print(name, mask.getextrema(), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
