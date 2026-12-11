# CLI reference

Run `v2k <command> --help` for the full options.

| Command | Example |
| --- | --- |
| doctor | `v2k doctor` |
| version | `v2k version` |
| info | `v2k info lesson.mp4` |
| extract | `v2k extract ./videos --recursive -o output` |
| transcribe | `v2k transcribe lesson.mp4 --tempo 0.75 -o output/speech` |
| frames | `v2k frames lesson.mp4 --modes scene requested --timestamps 42 65 -o output/frames` |
| pilot | `v2k pilot lesson.mp4 --model tiny --tempos 1 0.75 0.5` |
| curate | `v2k curate output/lesson --count 12` |
| package | `v2k package output/lesson --profile visual` |
| retrieve | `v2k retrieve output/lesson --start 00:01:00 --end 00:02:00` |
| validate | `v2k validate output/lesson --source-file lesson.mp4` |
| resume | `v2k resume output/lesson` |
| export | `v2k export output/lesson --format rag --chunk-size 1200 --overlap 200` |

Retrieval also supports `--timestamp`, `--source` (filename, source ID or SHA-256), `--chapter`, `--keyword`, `--evidence-id` and `--screenshot-id`. Combine filters to narrow results. Add `--output output/selection` to write the selected records and screenshots plus a ZIP. Add `--frame-at 42` to export the first decodable native frame at or after 42 seconds, or `--audio` to export audio across the matching interval. For a copied package, explicitly pass `--source-file lesson.mp4` for media excerpts.

Batch processing reports failed files to stderr, continues through other inputs and returns a failing exit status if any input failed. Outputs normally go in directories named with the input stem and hash suffix.
