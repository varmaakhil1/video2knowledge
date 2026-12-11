# Architecture

```mermaid
flowchart TD
    Media["Media file"] --> Probe["FFprobe and SHA-256"]
    Probe --> Speech["FFmpeg + optional Faster Whisper"]
    Probe --> Frames["PyAV frame timestamps"]
    Speech --> Checkpoints["Chunk checkpoints"]
    Checkpoints --> Evidence["Evidence records"]
    Frames --> Evidence
    Frames --> Curate["Curated contact sheets"]
    Evidence --> Validation["Schemas and artifact checks"]
    Curate --> Validation
    Validation --> Export["Documents, JSONL, PDF and ZIP"]
```

The audio stage decodes independently bounded chunks; slowed-audio timestamps are multiplied by tempo and shifted back to the source timeline. Frame extraction reads presentation timestamps from decoded frames relative to the container start. Evidence associates frames and transcript cues by source time. Curated frames are selected from the raw inventory.

A SQLite lock serializes pipeline writers in one output directory. Output files use atomic replacement individually. Speech and frame checkpoints are reused when source, import, settings and version agree. Public artifacts are validated in a private staging directory before replacing the output. Interrupted publication can be retried from staging. Explicit overwrite resets the selected run's checkpoints. Use another output directory to keep multiple variants readily available.
