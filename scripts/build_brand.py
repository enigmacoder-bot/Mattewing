"""Build the Mattewing vector mark and Windows assets from the same curves."""

from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parents[1] / "assets"
# A segment is either a line endpoint or two control points and an endpoint.
UPPER = [
    (119, 174),
    (68, 156),
    (24, 142, 14, 114, 9, 58),
    (7, 34, 12, 27, 34, 35),
    (92, 55, 121, 94, 119, 143),
]
LOWER = [
    (115, 188),
    (103, 211, 75, 234, 50, 224),
    (30, 217, 26, 179, 47, 162),
    (115, 188),
]
PIXEL = [
    (137, 174),
    (188, 156),
    (218, 146, 231, 132, 239, 104),
    (207, 104),
    (207, 74),
    (177, 74),
    (177, 65),
    (149, 86, 136, 113, 137, 143),
]


def mirror(path):
    return [
        tuple(256 - v if i % 2 == 0 else v for i, v in enumerate(segment))
        for segment in path
    ]


def build():
    scale = 8
    master = Image.new("RGBA", (256 * scale,) * 2)
    pen = ImageDraw.Draw(master)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">']
    for path, color in [
        (UPPER, "#b4a2ff"),
        (LOWER, "#8872ef"),
        (mirror(LOWER), "#42bda9"),
        (PIXEL, "#81efce"),
    ]:
        points = [path[0]]
        commands = ["M" + " ".join(map(str, path[0]))]
        for segment in path[1:]:
            if len(segment) == 2:
                points.append(segment)
                commands.append("L" + " ".join(map(str, segment)))
                continue
            commands.append("C" + " ".join(map(str, segment)))
            start = points[-1]
            for step in range(1, 81):
                t = step / 80
                u = 1 - t
                points.append(
                    tuple(
                        u**3 * start[i]
                        + 3 * u * u * t * segment[i]
                        + 3 * u * t * t * segment[i + 2]
                        + t**3 * segment[i + 4]
                        for i in (0, 1)
                    )
                )
        pen.polygon(
            [(round(x * scale), round(y * scale)) for x, y in points], fill=color
        )
        svg.append(f'  <path fill="{color}" d="{" ".join(commands)}Z"/>')
    for x, y, w, color in [
        (184, 44, 23, "#81efce"),
        (214, 74, 25, "#81efce"),
        (222, 27, 21, "#c8ffed"),
    ]:
        svg.append(
            f'  <rect x="{x}" y="{y}" width="{w}" height="{w}" rx="3" fill="{color}"/>'
        )
        pen.rounded_rectangle(
            (x * scale, y * scale, (x + w) * scale - 1, (y + w) * scale - 1),
            3 * scale,
            fill=color,
        )
    svg.append("</svg>")
    (ASSETS / "mattewing.svg").write_text("\n".join(svg) + "\n", encoding="utf8")

    def raster(size):
        return master.resize((size, size), Image.Resampling.LANCZOS)

    raster(512).save(ASSETS / "mattewing.png")
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    raster(256).save(
        ASSETS / "mattewing.ico",
        sizes=[(s, s) for s in sizes],
        append_images=[raster(s) for s in sizes[:-1]],
    )


if __name__ == "__main__":
    build()
