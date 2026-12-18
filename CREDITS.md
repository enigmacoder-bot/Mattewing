# Credits and notices

## Mattewing

[enigmacoder-bot](https://github.com/enigmacoder-bot) and contributors maintain the Windows app, butterfly mark, preview, export tools and packaging. Original project code is covered by [MIT](LICENSE). OpenAI Codex assisted with development. Mattewing is an independent project.

## Background removal

- [Prama LLC](https://backgrounderase.com) developed [BEN3](https://github.com/PramaLLC/BEN3/tree/852e1a702beec9ab1d2fed2f09c9e36899f14c4e). The app uses the [public hypothesis generator](https://huggingface.co/PramaLLC/BEN3), including its quality prediction head. Prama's commercial fusion model is separate.
- Maxwell Meyer and Jack Spruyt, [MHFNet, Multi-Hypothesis Fusion Network for Dichotomous Image Segmentation](https://arxiv.org/abs/2611.38399).
- Orest Kupyn, Hirokatsu Kataoka and Christian Rupprecht, S3OD, *Towards Generalizable Salient Object Detection with Synthetic Data*, acknowledged by BEN3 for multi-hypothesis salient object detection.
- Meta AI, [DINOv3](https://github.com/facebookresearch/dinov3) ViT-B/16 encoder architecture. BEN3 uses a DPT-style decoder. The public checkpoint includes the encoder state.
- Prama LLC distributes the public implementation and public model under [MIT, subject to third-party terms](https://huggingface.co/PramaLLC/BEN3#license). The following notice applies separately to these components.

## BEN3 MIT notice

Copyright (c) Prama LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Windows runtime

- [Python Software Foundation](https://www.python.org/), CPython and Tkinter, [Tcl/Tk](https://www.tcl.tk/), [TkDND](https://github.com/petasis/tkdnd) and [tkinterdnd2](https://pypi.org/project/tkinterdnd2/) for the desktop interface and drag and drop.
- [Astral](https://github.com/astral-sh/python-build-standalone) for the standalone CPython build and [uv](https://github.com/astral-sh/uv) build tooling.
- [PyTorch](https://pytorch.org/) for inference. Optional NVIDIA CUDA acceleration is available from source.
- [Hugging Face](https://huggingface.co/) for Transformers, Hub hosting, tokenizers and safetensors.
- [Pillow](https://python-pillow.org/) and [NumPy](https://numpy.org/) for images, masks and compositing.
- [OpenCV](https://opencv.org/) for resizing and video processing. [OpenCV Python wheels](https://github.com/opencv/opencv-python#licensing) include third-party codecs including [FFmpeg](https://ffmpeg.org/). See the wheel's LICENSE-3RD-PARTY.txt. The optional ffmpeg and ffprobe command-line programs are separate.
- Microsoft for Windows, .NET Framework, the C# compiler and system fonts.

The portable ZIP lists installed package versions in DEPENDENCIES.txt. See runtime/LICENSE.txt, runtime/Lib/site-packages and the included package license files for copyright and redistribution terms. Source dependencies are pinned in requirements.txt and the build script.

## Comparison images

These five examples were supplied by the project maintainer for demonstration. They are excluded from the project's MIT grant and from the portable download. Rights remain with their respective owners. No endorsement is implied.

| Example | Subject and attribution |
| --- | --- |
| dune.jpg | Dune, based on Frank Herbert's novel. Legendary Pictures and Warner Bros. |
| jjk-i.jpg | Jujutsu Kaisen, created by Gege Akutami. Shueisha and MAPPA |
| spongebob.jpg | SpongeBob SquarePants, created by Stephen Hillenburg. Nickelodeon |
| erin.jpg | Fred Flintstone from The Flintstones, Hanna-Barbera |
| alex-sofia.jpg | Two-person portrait. Original photographer or production source unconfirmed |

The table identifies the depicted works. Original illustrators, photographers and individual frame sources were not supplied. For corrections, contact the maintainer through the repository.

