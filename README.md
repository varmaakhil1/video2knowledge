![Video2Knowledge](assets/cover.svg)

# Video2Knowledge

**Turn any video into AI-ready knowledge.**

[![CI](https://github.com/varmaakhil1/video2knowledge/actions/workflows/ci.yml/badge.svg)](https://github.com/varmaakhil1/video2knowledge/actions/workflows/ci.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/varmaakhil1/video2knowledge/blob/main/LICENSE)

Video2Knowledge extracts timestamped speech and visual evidence from local videos. Use it to review a lecture, find a step in a software demonstration, give an AI assistant source context, or build a retrieval-augmented generation (RAG) index.

- **Transcribe locally.** Faster Whisper produces timed segments and optional word timestamps. Change audio tempo without changing the source video. The transcript still points to the original timeline. Import existing SRT, VTT, or JSON transcripts when available.
- **Capture visual evidence.** Save native-resolution screenshots at intervals, scene changes, or requested times. Curate frames and review contact sheets. Optional Tesseract OCR adds on-screen text.
- **Retrieve and package.** Query by timestamp, keyword, chapter, or evidence ID. Export aligned speech and screenshots as Markdown, subtitles, JSONL, PDF, or ZIP. The optional RAG export retains source references.
- **Resume long runs.** Reuse completed speech chunks and verified frame outputs. Source and settings checks protect against stale results.

![Speech and frames converge on timestamped evidence](diagrams/pipeline.svg)

## Inspect a result in one minute

[Play the 15-second synthetic video](examples/ruler.mp4) → [inspect a frame](examples/ruler-frame.jpg) → [read the evidence](examples/ruler-evidence.jsonl).

The first segment spans 0.06–2.76 seconds. The tiny model misheard “ruler” as “root lard”. Keeping source timestamps lets a reviewer catch that error before using it downstream.

The first retrieval document generated from the sample evidence contains these fields (excerpt):

```json
{
  "id": "79583a3673d7182f-document-000001",
  "start": 0.06,
  "end": 2.76,
  "evidence_ids": [
    "79583a3673d7182f-evidence-000001"
  ]
}
```

## Install

Install Python 3.11+ and make FFmpeg and FFprobe available on PATH. On Ubuntu:

```sh
sudo apt install python3 python3-venv ffmpeg
python3 -m venv .venv
. .venv/bin/activate
pip install 'video2knowledge[transcription] @ git+https://github.com/varmaakhil1/video2knowledge.git@v0.1.0'
v2k doctor
```

From an existing checkout, use `pip install '.[transcription]'`. For frame extraction and subtitle imports alone, use `pip install .`. See [platform installation instructions](docs/INSTALLATION.md).

## Quick start

```sh
v2k extract video.mp4 --preset fast --device cpu -o output/demo
v2k validate output/demo --source-file video.mp4
v2k retrieve output/demo --start 00:00:10 --end 00:00:20
v2k export output/demo --format rag
```

Use `--tempo 0.75` to slow transcription audio while preserving pitch. Use `--device cuda` with a compatible NVIDIA runtime, or omit the flag for automatic device selection. CPU int8 is the tested baseline; a CUDA attempt exercised CPU fallback. A first transcription can download model files. Pass a complete local model directory to `--model` for offline use. [Hardware and CUDA setup](docs/HARDWARE_GUIDE.md)

## Recovery and privacy

After an interrupted extraction, keep the source and settings unchanged and run `v2k resume output/demo`. Completed chunks can be reused. If source verification fails, extract to a fresh directory. Review frames, OCR and speech for personal information before sharing exports. Local processing may still require an initial model download. See [limitations](docs/LIMITATIONS.md) and [privacy](docs/PRIVACY.md).

## How it works

```mermaid
flowchart LR
    A["Local video"] --> B["Probe + hash"]
    B --> C["Speech decoding"]
    B --> D["Frame selection"]
    C --> E["Timestamped evidence"]
    D --> E
    E --> F["Documents, images and ZIP"]
    E --> G["Optional RAG JSONL"]
```

Start with `MASTER_INDEX.md`, then provide the relevant transcript and evidence to your AI assistant. Ask for citations to evidence IDs and source timestamps. RAG indexes and retrieves those records as needed. Both workflows prepare context. Training or fine-tuning is a separate workflow that updates model weights.

## Synthetic demonstration

Explore the [source video](examples/ruler.mp4), [example package](examples/ruler-evidence.zip), and [reproduction commands](examples/README.md).

![Native screenshot from the synthetic ruler demonstration](examples/ruler-frame.jpg)

```text
output/demo/
├── MASTER_INDEX.md
├── VIDEO_METADATA.json
├── TRANSCRIPT.md
├── TRANSCRIPT.srt
├── EVIDENCE.jsonl
├── SCREENSHOT_INDEX.json
├── frames/
├── CONTACT_SHEETS.pdf
├── QUALITY_REPORT.md
└── AI_PACKAGE.zip
```

## Compatibility and privacy

Common local inputs include MP4, MKV, MOV, AVI, WebM, M4V, and audio formats supported by the configured FFmpeg demuxers. The real extraction and clean wheel installation were tested on Ubuntu 24.04 with Python 3.12. Debian, WSL2, native Windows, and macOS instructions are available; those platforms are unverified.

Extraction and optional OCR run locally. Review exports before sharing them because they can contain source filenames, speech, and visible text. Decoder output can mishear speech, miss visual changes, or produce uncertain OCR. Verify important details against the source. [Privacy](docs/PRIVACY.md) · [Limitations](docs/LIMITATIONS.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)

## Documentation and contributing

- [Getting started](docs/GETTING_STARTED.md), [CLI reference](docs/CLI_REFERENCE.md), and [configuration](docs/CONFIGURATION.md)
- [Output formats](docs/OUTPUT_FORMATS.md), [AI upload and prompts](docs/AI_UPLOAD_GUIDE.md), and [RAG integration](docs/RAG_INTEGRATION.md)
- [Architecture](docs/ARCHITECTURE.md), [release readiness](docs/RELEASE_READINESS.md), and [roadmap](docs/ROADMAP.md)
- [Contributing](CONTRIBUTING.md) and [security reporting](SECURITY.md)

Project code is [MIT-licensed](LICENSE). FFmpeg builds, model weights, and other dependencies carry their own terms. [Third-party acknowledgements](docs/THIRD_PARTY.md)


[Engineering assessment](CASE-STUDY.md)
