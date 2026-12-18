<p align="center"><img src="assets/mattewing.png" width="88" alt="Mattewing butterfly"></p>
<h1 align="center">Mattewing</h1>
<p align="center">Remove image and video backgrounds on your Windows PC. Your files stay on your machine.</p>
<p align="center"><strong><a href="https://github.com/enigmacoder-bot/Mattewing/releases/latest/download/Mattewing-v0.1.0-Windows-x64-CPU.zip">Download the portable Windows x64 ZIP</a></strong> &nbsp; · &nbsp; <a href="https://github.com/enigmacoder-bot/Mattewing/releases/latest">Release notes and checksum</a> &nbsp; · &nbsp; <a href="CREDITS.md">Credits</a></p>

![Dune film still before removal on the left and Mattewing cutout over a checkerboard on the right](docs/examples/dune.webp)

**Original on the left, Mattewing result on the right.** The checkerboard represents transparency. All five comparisons use the public [BEN3](https://github.com/PramaLLC/BEN3) model at 1024 with no manual cleanup.

## Get started

1. Download the **Windows x64 CPU ZIP** from [Releases](https://github.com/enigmacoder-bot/Mattewing/releases). GitHub's source archives are for developers.
2. Right-click the ZIP, choose **Extract All**, and open **Mattewing.exe** inside the extracted folder. Keep the folders together.
3. Drop an image or paste with **Ctrl+V**. Press **Ctrl+Enter** to remove the background. The first run loads the model from disk.
4. Drag the divider in **Compare** to check the edges. Choose **Transparent** and press **Ctrl+S** to save a PNG.

The portable edition includes the model, Python and CPU libraries. No account, GPU, Python installation or first-run download is required. The executable is unsigned. Verify the downloaded ZIP against its SHA-256 file with `Get-FileHash .\Mattewing-v0.1.0-Windows-x64-CPU.zip` in PowerShell.

**Target systems** are Windows 10 and 11 on Intel or AMD x64 processors. Allow 4 GB free for download and extraction. 8 GB RAM or more is recommended. Windows ARM64 and 32-bit builds are untested. Some Windows installations need the [Microsoft Visual C++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe). See [startup troubleshooting](START.txt).

## See what the model keeps

![Two people before and after background removal](docs/examples/alex-sofia.webp)

For portraits, check the hair, hands and nearby objects. Here the model keeps parts of the chair, blanket and flowers. The mask view shows what will be included.

![Jujutsu Kaisen illustration before and after](docs/examples/jjk-i.webp)

<details>
<summary>Two more examples featuring cartoon outlines and small details</summary>

![SpongeBob with a few background specks retained](docs/examples/spongebob.webp)

![Fred Flintstone against red and transparent backgrounds](docs/examples/erin.webp)

</details>

## Workspace

![Mattewing desktop workspace](assets/workspace.png)

| Task | How it works |
| --- | --- |
| Open | Drag in PNG, JPEG, WebP, BMP or TIFF, use Ctrl+O, or paste with Ctrl+V. |
| Preview | Switch between Original, Result, Mask and Compare. Change the fill without running the model again. |
| Export | PNG and WebP preserve alpha. JPEG fills transparency with white or your chosen color. Save a separate grayscale mask if needed. |
| Batch | Pick files or a folder from Batch. Dropped folders are processed one level deep into a Mattewing subfolder. Automatic filenames add a number to avoid overwrites. |
| Video | MP4 uses green or a selected solid color. Install FFmpeg and ffprobe on PATH for audio transfer and transparent VP9 WebM. Without them MP4 is silent. Start with frame batch size 1. |
| Memory | 512 uses less memory, 768 is the portable default, and 1024 favors fine detail. Output retains the original dimensions. The model unloads after three idle minutes by default. |

## Run from source

Use 64-bit Python 3.12 with Tk on Windows. From the repository root, run these PowerShell commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1+cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe launch.pyw
```

For NVIDIA acceleration, replace the torch installation line with `.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cu126 torch==2.14.1+cu126` on a compatible PC. Auto selects CUDA FP16 when available and CPU FP32 otherwise.

Source builds use `models/ben3.pth` if present, otherwise they download about 443 MiB from Hugging Face on first use. The default cache is `.cache/huggingface` unless HF_HOME is set. To create a desktop shortcut run `.\.venv\Scripts\python.exe scripts/create_shortcut.py`.

## Help improve Mattewing

[Report a bug](https://github.com/enigmacoder-bot/Mattewing/issues/new/choose) or [contribute a fix](CONTRIBUTING.md). Reports from different Windows versions and CPU models are especially useful. Include your resolution, processing time and whether the model was already loaded. Share only images you have permission to post.

## Attribution

Mattewing is an independent [MIT-licensed app](LICENSE) built on [Prama LLC's public BEN3 model](https://huggingface.co/PramaLLC/BEN3). See [credits, model terms, research citations and image acknowledgments](CREDITS.md). The example images and bundled third-party software retain their own rights and terms.
