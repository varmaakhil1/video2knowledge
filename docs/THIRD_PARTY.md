# Third-party software

| Component | Role and license |
| --- | --- |
| [PyAV](https://github.com/PyAV-Org/PyAV) | Media decoding, BSD 3-Clause |
| [Pillow](https://github.com/python-pillow/Pillow) | Image and PDF generation, HPND |
| [jsonschema](https://github.com/python-jsonschema/jsonschema) | Evidence validation, MIT |
| [Faster Whisper](https://github.com/SYSTRAN/faster-whisper) and [CTranslate2](https://github.com/OpenNMT/CTranslate2) | Optional local transcription, MIT |
| [FFmpeg and FFprobe](https://ffmpeg.org/legal.html) | System media tools, builds may be LGPL or GPL depending on options |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) | Optional local OCR, Apache 2.0 |

The project does not ship dependency binaries or model weights. Wheels may contain bundled components under additional licenses. Check upstream notices and the licenses supplied with installed wheels. Whisper model licenses depend on the weights; see the selected model card. The demonstration uses the [Systran tiny model](https://huggingface.co/Systran/faster-whisper-tiny), listed as MIT, and synthetic narration from FFmpeg's [Flite filter](https://ffmpeg.org/ffmpeg-filters.html#flite).
