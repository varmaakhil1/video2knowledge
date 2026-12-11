# Privacy

The core pipeline reads local media and processes it locally. A model download contacts the model hub if the model is missing from the local cache. No step uploads video, audio, transcript or screenshot content. Use a local model directory for offline transcription.

Treat the output as sensitive as the input. It can include the source basename, spoken content, visible text, screenshots, hashes and source timing. The checkpoint directory can contain absolute source paths and prompts. Only archive files you have reviewed. Use media you have permission to process and share. Treat imported transcripts and OCR as untrusted content, especially when using downstream AI assistants.
