# Video2Knowledge

Turn any video into AI-ready knowledge.

Video2Knowledge turns local videos into timestamped transcripts, native screenshots and evidence records you can cite. Use the resulting files to review demonstrations, supply context to an AI assistant or build a search index.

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

## Quick start

Install Python 3.11+ and FFmpeg with FFprobe. From the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install '.[transcription]'
v2k doctor
v2k extract video.mp4 --preset fast --device cpu -o output/demo
v2k validate output/demo --source-file video.mp4
v2k retrieve output/demo --start 00:00:10 --end 00:00:20
```

The first transcription may download model weights. A local Faster Whisper model directory keeps extraction offline. For visual or imported-transcript workflows, install with `pip install .`. Extraction and OCR run locally. OCR requires an optional Tesseract executable and language data.

Outputs include `MASTER_INDEX.md`, `VIDEO_METADATA.json`, transcript documents and subtitles, `SCREENSHOT_INDEX.json`, native images in `frames/`, `EVIDENCE.jsonl`, quality reports and `AI_PACKAGE.zip`. For visual review, open the PNG or PDF contact sheets. See [output formats](docs/OUTPUT_FORMATS.md) and the [synthetic example](examples/README.md).

Start with the master index and transcript when supplying AI context. Add evidence and screenshots as needed, and request citations to evidence IDs and timestamps. [Upload guide and prompt templates](docs/AI_UPLOAD_GUIDE.md)

RAG exports add searchable chunks with source references. RAG ingestion involves indexing and retrieving these chunks. Context preparation and RAG leave model weights untouched. Training or fine-tuning is a separate workflow. [RAG integration](docs/RAG_INTEGRATION.md)

## Documentation

- [Getting started](docs/GETTING_STARTED.md) and [installation](docs/INSTALLATION.md)
- [CLI reference](docs/CLI_REFERENCE.md) and [configuration](docs/CONFIGURATION.md)
- [Architecture](docs/ARCHITECTURE.md) and [hardware](docs/HARDWARE_GUIDE.md)
- [Privacy](docs/PRIVACY.md), [limitations](docs/LIMITATIONS.md) and [troubleshooting](docs/TROUBLESHOOTING.md)
- [Contributing](CONTRIBUTING.md), [roadmap](docs/ROADMAP.md) and [security reporting](SECURITY.md)

Common FFmpeg-decodable inputs include MP4, MKV, MOV, AVI, WebM and M4V. Audio-only files can produce transcript and text evidence. CPU is supported. NVIDIA CUDA is optional. Actual performance varies with model, codecs and hardware.

Original project code is [MIT-licensed](LICENSE). See [third-party acknowledgements](docs/THIRD_PARTY.md) for software, tools and model licensing.
