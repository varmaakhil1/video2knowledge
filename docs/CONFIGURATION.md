# Configuration

Precedence is defaults, preset, `[extraction]` in TOML, and explicit CLI options. Set `V2K_CONFIG` to select a default TOML path. `--config` overrides that path. Settings use snake_case in TOML and kebab-case in command-line flags.

| Preset | Behavior |
| --- | --- |
| fast | Tiny model, greedy decoding and sparse screenshots |
| balanced | Base model, word timestamps and interval plus scene extraction |
| high-quality | Medium model and more frequent screenshots |
| text-only | Transcript focused, no screenshots |
| visual-heavy | More frame candidates and curated screenshots |
| ai-upload | Curated visual ZIP and byte-split Markdown |
| rag | Text package and RAG JSONL |

```toml
[extraction]
model = "base"
device = "cpu"
tempo = 0.75
vad = true
words = true
modes = ["interval", "scene", "requested"]
interval = 12
max_frames = 80
curated = 20
timestamps = [12.5, 75.0]
```

`--start`, `--end` and `--timestamps` accept seconds or HH:MM:SS.mmm. Audio tempo accepts 0.5–2 with pitch preservation. `--normalize` enables loudness normalization. `--sample-rate` sets the intermediate WAV rate. Faster Whisper decodes at its own model rate. `--chunk-seconds` controls checkpoint granularity. Automatic language selection uses multilingual decoding when supported. Explicit `--language` locks the requested language.

Pass a JSON manifest with shared chapters or per-filename `sources`. Each source entry can define `start`, `end`, `chapters` and a transcript path relative to the manifest. Explicit time options override manifest bounds.

```json
{
  "sources": {
    "lesson.mp4": {
      "start": 10,
      "end": 90,
      "chapters": [
        {"title": "Introduction", "start": 10, "end": 35},
        {"title": "Demonstration", "start": 35, "end": 90}
      ]
    }
  }
}
```

`--document-bytes` limits Markdown transcript part sizes in UTF-8 bytes. `--zip-bytes` sets an archive size limit in bytes. An individually oversized member fails with its filename. Reduce source range or screenshot JPEG quality for a smaller package.

Set `V2K_LOG_FORMAT=json` for JSON progress messages on stderr.
