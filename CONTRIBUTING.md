# Contributing

Create a virtual environment and install development dependencies with `pip install -e '.[dev]'`. Install FFmpeg and FFprobe for integration tests.

```sh
pre-commit install
ruff check .
ruff format --check .
pytest
python -m build
```

Include steps to reproduce, the Video2Knowledge and Python versions, and the media format in issue reports. Use synthetic fixtures. Remove private media, paths, metadata and transcripts from issue attachments. Describe a change's effect on source timestamps and evidence compatibility where relevant.
