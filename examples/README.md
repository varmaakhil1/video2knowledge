# Synthetic ruler demonstration

The 15-second example uses original slides, a drawn ruler and synthetic speech. The source and outputs are supplied under the repository's MIT license. The generation script calls FFmpeg with Flite and Drawtext. See [third-party acknowledgements](../docs/THIRD_PARTY.md) for the corresponding tools and model.

- [Source video](ruler.mp4)
- [Chapter manifest](ruler.chapters.json)
- [Evidence ZIP](ruler-evidence.zip)
- [Representative native-resolution frame](ruler-frame.jpg)
- [Original transcript excerpt](ruler-transcript.txt)
- [Sample evidence rows](ruler-evidence.jsonl)

The sample was extracted using a local Faster Whisper tiny model, CPU int8 and 0.75× transcription tempo. The tiny model misheard part of the introductory sentence. The exports preserve that decoder output. Use the timestamps to review the source.

To recreate the workflow with the included video:

```sh
v2k extract examples/ruler.mp4 --config examples/settings.toml --beam-size 1 --manifest examples/ruler.chapters.json --timestamps 5 10 -o output/ruler
v2k validate output/ruler --source-file examples/ruler.mp4
v2k retrieve output/ruler --start 00:00:05 --end 00:00:10
```

Generate your own copy with `python scripts/make_demo.py output/ruler.mp4`. Source bytes can differ between media builds.
