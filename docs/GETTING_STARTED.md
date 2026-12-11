# Getting started

Install Python 3.11 or newer, FFmpeg and FFprobe, then run these commands from the repository root in an activated virtual environment.

```sh
pip install '.[transcription]'
v2k doctor
v2k info lesson.mp4
v2k extract lesson.mp4 -o output/lesson --preset fast --device cpu
v2k validate output/lesson --source-file lesson.mp4
v2k retrieve output/lesson --keyword "example"
```

Open `output/lesson/MASTER_INDEX.md` and review the transcript, evidence index and contact sheets. The first run may download a model. Use `--transcript lesson.srt` to skip decoding and align an existing transcript, or use `v2k frames` for visuals alone.
