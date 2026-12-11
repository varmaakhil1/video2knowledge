# Troubleshooting

- If FFmpeg or FFprobe is missing, install both and verify that `v2k doctor` can find them on PATH.
- For unsupported or corrupt media, run `v2k info` first and verify a local player can open the input. Playlists and network inputs are outside the supported input set.
- If transcription dependencies are missing, install the `transcription` extra in the same virtual environment as the CLI.
- If a model download fails, verify connectivity or use a fully populated local Faster Whisper model directory.
- If CUDA setup fails, retry on CPU. For a smaller memory footprint, use the fast preset.
- If settings or source data changed, choose a fresh output directory. Use `--overwrite` when you intend to replace existing artifacts.
- After an interrupted run, use `v2k resume output/lesson` with the original inputs available.
- For suspected timestamp drift, check the source preview and compare tempos with `v2k pilot`.
