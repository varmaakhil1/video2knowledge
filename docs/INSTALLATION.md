# Installation

The local smoke test ran on Ubuntu 24.04 with Python 3.12. Debian, WSL2, native Windows and macOS instructions below are untested for this release. Use Python 3.11 or newer, and check wheel availability on your Python version and CPU architecture.

On Ubuntu, Debian, and Ubuntu under WSL2, install system tools and use a venv in the Linux filesystem.

```sh
sudo apt install python3 python3-venv ffmpeg
python3 -m venv .venv
. .venv/bin/activate
pip install '.[transcription]'
```

On macOS with Homebrew, install `python` and `ffmpeg`, then use the same venv and pip commands. On Windows, install Python and obtain an FFmpeg build from the [FFmpeg download page](https://ffmpeg.org/download.html). Add the directory containing both executables to PATH. Within the checkout, run `py -3 -m venv .venv` and use `.venv\Scripts\python.exe -m pip install .[transcription]`. The CLI is `.venv\Scripts\v2k.exe`.

Run `v2k doctor` after installation. Use `pip install .` for frame extraction and subtitle imports without Faster Whisper. Install Tesseract and the needed language data through your platform's package manager to use OCR. Use `pip install '.[dev]'` for local tests and package builds. CUDA setup is in the [hardware guide](HARDWARE_GUIDE.md).

To install the tagged release directly from GitHub in an activated virtual environment:

```sh
pip install 'video2knowledge[transcription] @ git+https://github.com/varmaakhil1/video2knowledge.git@v0.1.0'
```
