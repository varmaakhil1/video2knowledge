"""Query stored evidence and export selected local assets."""

import shutil
import tempfile
from pathlib import Path

from .evidence import read_jsonl
from .frames import exact_frame
from .media import audio_slice, safe_asset, source_digest
from .packaging import archive, dump, jsonl
from .pipeline import load


def retrieve(
    root,
    *,
    evidence_id=None,
    source=None,
    start=None,
    end=None,
    chapter=None,
    keyword=None,
    screenshot_id=None,
    timestamp=None,
):
    if timestamp is not None:
        start = end = timestamp
    if start is not None and end is not None and start > end:
        raise ValueError("Retrieval start must not follow end.")
    meta = load(root / "VIDEO_METADATA.json")
    rows = read_jsonl(root / "EVIDENCE.jsonl")
    return [
        row
        for row in rows
        if (evidence_id is None or row["id"] == evidence_id)
        and (
            source is None
            or source in {row["source_id"], row["source_sha256"], meta["filename"]}
        )
        and (start is None or row["end"] >= start)
        and (end is None or row["start"] <= end)
        and (chapter is None or row.get("chapter") == chapter)
        and (keyword is None or keyword.casefold() in row["transcript"].casefold())
        and (screenshot_id is None or screenshot_id in row["screenshots"])
    ]


def export_selection(root, rows, output, *, source=None, frame_at=None, audio=False):
    if output.exists():
        raise ValueError("Selection output already exists. Choose a new directory.")
    meta = load(root / "VIDEO_METADATA.json")
    if audio or frame_at is not None:
        source = source or Path(load(root / ".v2k-state" / "request.json")["source"])
        if source_digest(source) != meta["sha256"]:
            raise ValueError("Source file hash does not match the evidence.")
    index = load(root / "SCREENSHOT_INDEX.json")
    ids = {frame for row in rows for frame in row["screenshots"]}
    screenshots = [frame for frame in index["frames"] if frame["id"] in ids]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        staged = Path(directory) / "selection"
        staged.mkdir()
        jsonl(staged / "EVIDENCE.jsonl", rows)
        dump(staged / "VIDEO_METADATA.json", meta)
        dump(staged / "SCREENSHOT_INDEX.json", {"frames": screenshots})
        for row in screenshots:
            destination = safe_asset(staged, row["path"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            original = safe_asset(root, row["path"])
            if source_digest(original) != row["sha256"]:
                raise ValueError("Screenshot hash mismatch.")
            shutil.copyfile(original, destination)
        extra = {}
        if frame_at is not None:
            if frame_at >= meta["duration"]:
                raise ValueError("Frame timestamp must precede the end of the source.")
            extra["frame_timestamp"] = exact_frame(
                source, frame_at, meta["duration"], staged / "FRAME.png"
            )
        if audio:
            if not rows:
                raise ValueError("Audio export requires matching evidence.")
            start, end = min(r["start"] for r in rows), max(r["end"] for r in rows)
            end = min(meta["duration"], max(end, start + 0.1))
            if start >= end:
                raise ValueError("Selected evidence has no audio duration.")
            audio_slice(source, start, end, staged / "AUDIO.wav")
            extra["audio_start"], extra["audio_end"] = start, end
        if extra:
            dump(staged / "EXCERPT_METADATA.json", extra)
        names = [
            p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()
        ]
        archive(staged, staged / "EVIDENCE.zip", names)
        staged.rename(output)
