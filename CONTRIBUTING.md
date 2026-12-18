# Contributing to Mattewing

Start with [source setup](README.md#run-from-source). For a small fix, open a focused pull request with a short explanation and steps to verify the change. For a new workflow or model, open an issue first so we can discuss memory use and distribution.

Run `python -m unittest -v test_engine` from the repository root. These tests use a stand-in model. For inference changes, also try one real image, switch resolution and export twice. Include Windows version, CPU or GPU, inference size and whether the timings include loading weights.

For UI changes, check the 900 × 500 minimum window, larger text settings, keyboard focus and the compare divider. Use images you can share. Keep personal photos, virtual environments, weights and caches out of pull requests.

## Rebuilding the portable edition

On Windows x64 with PowerShell 7.4+, uv and the .NET Framework 4.x C# compiler, run `pwsh -File scripts/build.ps1`. This creates a fresh temporary runtime, downloads the pinned checkpoint, checks its SHA-256 before packaging, and outputs a ZIP plus checksum. The script only installs packages into its own standalone Python copy.

Before publication, extract the ZIP under a new path containing spaces. Launch Mattewing.exe without network access. Open, process and export an image, check the mask, then open the saved PNG. Check the bundled inventory and credits. Publish only the ZIP and checksum as release assets.

Regenerate comparison sheets with `python scripts/gallery.py "path-to-source-images"`. The original files are excluded. To rebuild the icon family run `python scripts/build_brand.py`.
