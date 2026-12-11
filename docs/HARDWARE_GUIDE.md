# Hardware guide

CPU int8 is the portable configuration. Use the fast preset for small machines or long files. A larger model, beam size or frame limit increases processing cost. Media decode, image encoding and OCR also use CPU time. Use a short pilot on representative media to estimate throughput and timestamp coverage.

Automatic mode probes for CUDA. Use `--device cuda` to attempt GPU execution or `--device cpu` to select CPU directly. CUDA runtime failures trigger CPU int8 retry. A compatible NVIDIA driver, CUDA runtime, cuBLAS and cuDNN are required. Follow the [Faster Whisper GPU requirements](https://github.com/SYSTRAN/faster-whisper#gpu) for the applicable CTranslate2 release. GPU execution was not verified for this release.

Faster Whisper resolves built-in model names through its model hub. A first run downloads weights and tokenizer files; cached snapshots are reused. You can pin a hub revision or use `--model` with a fully downloaded CTranslate2 Whisper model directory.
