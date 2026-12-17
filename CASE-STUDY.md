# Video2Knowledge

Open source · Reviewed 2026-12-17

A search result from a lecture is difficult to trust without the original moment.

**Stack** · Python · FFmpeg · PyAV · Faster Whisper

Existing tests passed locally. Generated media can contain sensitive data.

[GitHub repository](https://github.com/varmaakhil1/video2knowledge)

## Evidence pipeline

Source hashes and timestamps keep retrieved speech connected to frames. A synthetic ruler clip demonstrates why this matters. One model mistranscribed the word ruler. The evidence lets a reviewer check the frame and audio directly.

![Conceptual diagram · Evidence pipeline](diagrams/pipeline.svg)

## Architecture assessment

The following trade-offs are a current engineering assessment. Proposed checks describe future work unless execution is recorded above.

### Requirements

A reviewer needs to trace each quotation to the original recording and recover after an interrupted run.

### Technology selection

Local decoding and timestamped JSONL make outputs inspectable without a hosted transcription service. A hosted API can reduce hardware needs but introduces data transfer and retention decisions.

### Decision and alternative

Chunk checkpoints reduce repeat work at the cost of local storage and validation. A single uninterrupted pass has fewer files but a larger retry cost.

### Data consistency

Keep original timestamps and source fingerprints with evidence IDs. Regenerate derived files when the source or settings change. A correct timestamp does not guarantee accurate speech recognition.

### Deployment, signals and scaling

Run the CLI in an isolated Python environment. Check quality reports and validate packages against the source. Limit parallel decoding by memory and disk throughput.

### Security and recovery

Keep exports as sensitive as the recording. Preserve the source, transcript and settings separately. Test resume on a copy and rebuild the retrieval index from verified exports.

### Limits and next steps

Model quality depends on audio and language.
