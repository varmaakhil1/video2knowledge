# Limitations

Speech recognition, translation and OCR can miss or alter content. Long gaps and repeated cues are technical signals. Check the original media when wording, timing or a visual detail matters. Mixed-language recognition depends on the selected multilingual model. GPU execution and performance are unverified.

Scene selection uses visual changes and curation uses heuristics. Frame limits can omit transitions, and requested timestamps resolve to a decodable frame at or after the target. Speech chunk boundaries may cut phrases. Timestamp precision depends on the source and decoder. PDFs are raster review aids with font coverage dependent on the renderer. The UTF-8 and machine-readable exports preserve transcript text.

The CLI supports local files with supported FFmpeg demuxers. Live streams, playlists, videos with unknown duration, and downloading are outside scope. Visual ZIPs can omit raw frames listed in the full index. The current release has no hosted vision analysis, semantic summary generation, speaker diarization or GUI.
