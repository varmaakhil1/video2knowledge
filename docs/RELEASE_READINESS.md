# Release readiness · 0.1.0

| Check | Result |
| --- | --- |
| Local platform | Ubuntu 24.04, Python 3.12, FFmpeg and FFprobe |
| Automated checks | 10 tests passed; Ruff lint and format checks passed |
| Distribution | Built wheel and source archive; installed the wheel in a fresh environment |
| Synthetic extraction | Real CPU int8 Faster Whisper run at 0.75×, with four native screenshots, three curated screenshots and six validated evidence records |
| Pilot | CPU smoke test at 1×, 0.75× and 0.5×; source timestamps validated |
| CUDA | A CUDA attempt fell back to CPU int8; GPU transcription remains unverified |
| Dependency advisories | No known advisories reported for the audited local dependency set |
| Privacy and provenance | Staged source, documentation and synthetic assets reviewed; example hashes and archive entries verified |
| Platforms | Debian, WSL2, native Windows and macOS instructions are untested; GPU, OCR and container deployment are unverified |
| CI and release | Workflow prepared locally; GitHub workflow and release have not run |

The bundled example is a reviewable extraction from synthetic inputs. Coverage and screening checks are evidence of technical integrity. The included transcript retains decoder mistakes.
