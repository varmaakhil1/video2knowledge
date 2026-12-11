# Output formats

| Artifact | Contents |
| --- | --- |
| MASTER_INDEX.md | Package entry point and transcript links |
| VIDEO_METADATA.json | Source basename, SHA-256, range, whitelisted stream details |
| TRANSCRIPT.md, .txt, .srt, .vtt, .json, .jsonl | Original decoder or imported transcript, timed cues and optional word timing |
| TRANSLATION.* | Separate English translation when enabled and produced |
| SCREENSHOT_INDEX.json | Native image inventory, actual presentation times, hashes and reasons |
| EVIDENCE.jsonl | Validated versioned speech and visual observations |
| EVIDENCE_INDEX.md | IDs, time ranges and screenshot references |
| CONTACT_SHEET_*.png, CONTACT_SHEETS.pdf | Curated frame thumbnails |
| EVIDENCE_REVIEW.pdf | Raster review pages pairing speech excerpts with frames in full mode |
| QUALITY_REPORT.md and .json | Coverage, gaps, duplicate counts, decoder configuration and integrity checks |
| CHAPTERS.md, OCR_TEXT.md | Optional chapter ranges and OCR observations |
| UPLOAD_INSTRUCTIONS.md | Suggested order for supplying context and evidence |
| RAG_DOCUMENTS.jsonl | Optional citation-preserving text chunks |
| AI_PACKAGE*.zip | Selected documents and assets for transport |

See the [versioned evidence schema](../src/video2knowledge/evidence.schema.json). Visual-only rows can have equal start and end times. Transcript exports retain the original input timeline, including when audio is time-stretched for decoding. A source ID is derived from its SHA-256 and is useful across runs. Frame IDs incorporate their decoded time. Evidence IDs identify rows within the extraction and may change if range or frame settings change. Supply the original source to `validate` to verify its hash.

Private checkpoint state lives in `.v2k-state/` under the output root. That directory contains local paths and settings and is excluded from archive generation.

Applications can opt into visual interpretation through the Python `VisualAnalyzer` protocol in `video2knowledge.integrations`. Pass an explicitly configured adapter to `analyze_frames`; it receives curated local images by default and writes separate timestamped model descriptions. The CLI has no built-in provider.
