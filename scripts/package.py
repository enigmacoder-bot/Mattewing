"""Assemble an offline ZIP from the dedicated Windows CPU runtime."""

from pathlib import Path
import hashlib
from importlib.metadata import distributions
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WEIGHT_HASH = "9cdac727cb8df75158fc996af8c311b5f61590e638710b6b8af3c6eee4f90e97"


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def stage(app):
    runtime = app / "runtime"
    if sha(app / "models/ben3.pth") != WEIGHT_HASH:
        raise ValueError("Unexpected BEN3 checkpoint")
    files = [
        "LICENSE",
        "CREDITS.md",
        "START.txt",
        "launch.pyw",
        "assets/mattewing.ico",
        "assets/mattewing.png",
        "assets/mattewing.svg",
    ]
    files += [str(p.relative_to(ROOT)) for p in (ROOT / "ben3_app").glob("*.py")]
    for name in files:
        (app / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / name, app / name)
    inventory = []
    for dist in distributions(path=[str(runtime / "Lib/site-packages")]):
        meta = dist.metadata
        license_id = (
            meta.get("License-Expression")
            or meta.get("License")
            or "See package notices"
        )
        inventory.append(
            f"{meta['Name']} {dist.version} | {license_id.splitlines()[0][:100]}"
        )
    (app / "DEPENDENCIES.txt").write_text(
        "\n".join(sorted(inventory)) + "\n", encoding="utf8"
    )
    subprocess.run(
        [
            r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
            "/nologo",
            "/target:winexe",
            "/win32icon:" + str(ROOT / "assets/mattewing.ico"),
            "/out:" + str(app / "Mattewing.exe"),
            str(ROOT / "scripts/Launcher.cs"),
        ],
        cwd=ROOT,
        check=True,
    )


def bundle(app):
    target = app.parent / "Mattewing-v0.1.0-Windows-x64-CPU.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for file in sorted(app.rglob("*")):
            rel = file.relative_to(app)
            if (
                not file.is_file()
                or "__pycache__" in rel.parts
                or ".cache" in rel.parts
            ):
                continue
            if file.name in (
                "direct_url.json",
                "uv_cache.json",
                "uv_build.json",
            ) or file.suffix in (".pyc", ".pyo"):
                continue
            if rel.parts[:2] == ("runtime", "Scripts"):
                continue
            archive.write(file, file.relative_to(app.parent))
    digest = sha(target)
    target.with_suffix(".zip.sha256").write_text(
        f"{digest}  {target.name}\n", encoding="ascii"
    )
    print(target.name, target.stat().st_size, digest)


if __name__ == "__main__":
    app = Path(sys.argv[1]).resolve()
    stage(app)
    if "--stage-only" not in sys.argv:
        bundle(app)
