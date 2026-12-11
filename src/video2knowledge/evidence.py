"""Build and validate timestamped evidence records."""

import json
from collections import Counter
from importlib.resources import files

from jsonschema import Draft202012Validator

from .media import safe_asset, source_digest

SCHEMA = json.loads(
    files("video2knowledge").joinpath("evidence.schema.json").read_text()
)
VALIDATOR = Draft202012Validator(SCHEMA)


def build_evidence(source, segments, frames, chapters, translation):
    rows = []
    assigned = set()
    for segment in segments:
        linked = [
            f for f in frames if segment["start"] <= f["timestamp"] <= segment["end"]
        ]
        assigned.update(f["id"] for f in linked)
        translated = [
            r["text"]
            for r in translation
            if r["start"] < segment["end"] and r["end"] > segment["start"]
        ]
        rows.append(
            (segment["start"], segment["end"], segment["text"], linked, translated)
        )
    rows.extend(
        (f["timestamp"], f["timestamp"], "", [f], [])
        for f in frames
        if f["id"] not in assigned
    )
    evidence = []
    for index, (start, end, text, linked, translated) in enumerate(
        sorted(rows, key=lambda row: row[0]), 1
    ):
        chapter = next(
            (c["title"] for c in chapters if c["start"] <= start < c["end"]), None
        )
        row = dict(
            schema_version="1.0",
            id=f"{source['id']}-evidence-{index:06d}",
            source_id=source["id"],
            source_sha256=source["sha256"],
            start=start,
            end=end,
            transcript=text,
            screenshots=[f["id"] for f in linked],
            extraction_method="speech-and-frames"
            if text and linked
            else ("speech" if text else "frames"),
            quality_flags=[],
        )
        if chapter:
            row["chapter"] = chapter
        if translated:
            row["translated_transcript"] = " ".join(translated)
        ocr = [
            dict(screenshot_id=f["id"], text=f["ocr_text"])
            for f in linked
            if f.get("ocr_text")
        ]
        if ocr:
            row["ocr"] = ocr
        VALIDATOR.validate(row)
        evidence.append(row)
    return evidence


def read_jsonl(path):
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def check_timeline(rows, start, end):
    previous = start
    for row in rows:
        if not (previous <= row["start"] <= row["end"] <= end + 0.000001):
            raise ValueError("Invalid or unordered source timestamps.")
        previous = row["start"]


def validate(root, source_path=None):
    source = json.loads((root / "VIDEO_METADATA.json").read_text(encoding="utf-8"))
    index = json.loads((root / "SCREENSHOT_INDEX.json").read_text(encoding="utf-8"))
    rows = read_jsonl(root / "EVIDENCE.jsonl")
    check_timeline(rows, source["start"], source["end"])
    frames = {row["id"]: row for row in index["frames"]}
    check_timeline(
        [dict(start=f["timestamp"], end=f["timestamp"]) for f in index["frames"]],
        source["start"],
        source["end"],
    )
    if (
        len(frames) != len(index["frames"])
        or not set(index["curated"]) <= frames.keys()
    ):
        raise ValueError("Invalid screenshot IDs or curation references.")
    ids = set()
    for row in rows:
        VALIDATOR.validate(row)
        if row["source_sha256"] != source["sha256"] or row["source_id"] != source["id"]:
            raise ValueError("Evidence source identity mismatch.")
        if row["id"] in ids or not set(row["screenshots"]) <= frames.keys():
            raise ValueError("Duplicate evidence ID or missing screenshot reference.")
        ids.add(row["id"])
    for row in frames.values():
        if (
            row["source_id"] != source["id"]
            or source_digest(safe_asset(root, row["path"])) != row["sha256"]
        ):
            raise ValueError("Screenshot source identity or hash mismatch.")
    if source_path and source_digest(source_path) != source["sha256"]:
        raise ValueError("Source hash mismatch.")
    return len(rows)


def quality(segments, frames, curated, evidence, start, end, elapsed, chunks):
    gaps = []
    covered = 0.0
    cursor = start
    for row in segments:
        if row["start"] > cursor and row["start"] - cursor >= 5:
            gaps.append([cursor, row["start"]])
        covered += max(0, row["end"] - max(cursor, row["start"]))
        cursor = max(cursor, row["end"])
    if end - cursor >= 5:
        gaps.append([cursor, end])
    counts = Counter(" ".join(row["text"].lower().split()) for row in segments)
    return dict(
        duration=end - start,
        transcribed_seconds=covered,
        coverage=covered / (end - start),
        long_gaps=gaps,
        repeated_segments=sum(n - 1 for text, n in counts.items() if text and n > 1),
        screenshots=len(frames),
        curated_screenshots=len(curated),
        near_duplicate_frames=sum(
            (f["visual_similarity"] or 0) >= 0.985 for f in frames
        ),
        evidence_records=len(evidence),
        processing_seconds=elapsed,
        chunk_metadata=chunks,
        timestamp_ordering="validated",
        screenshot_references="validated",
    )


def rag_chunks(rows, limit=1200, overlap=200):
    if not 0 <= overlap < limit:
        raise ValueError("RAG overlap must be smaller than the positive chunk size.")
    batch = []
    length = 0
    index = 0

    def document(items, number):
        first = items[0]
        return dict(
            id=f"{first['source_id']}-document-{number:06d}",
            source_id=first["source_id"],
            source_sha256=first["source_sha256"],
            text="\n".join(r["transcript"] for r in items),
            start=first["start"],
            end=max(r["end"] for r in items),
            chapter=first.get("chapter"),
            screenshots=sorted({f for r in items for f in r["screenshots"]}),
            evidence_ids=list(dict.fromkeys(r["id"] for r in items)),
        )

    for row in rows:
        text = row["transcript"]
        if not text:
            continue
        if batch and batch[-1].get("chapter") != row.get("chapter"):
            index += 1
            yield document(batch, index)
            batch, length = [], 0
        # Keep whole segments when they fit and split oversized segments on word boundaries.
        import textwrap

        for piece in textwrap.wrap(text, width=limit, replace_whitespace=False):
            if batch and length + len(piece) + 1 > limit:
                index += 1
                yield document(batch, index)
                tail = []
                tail_length = 0
                for item in reversed(batch):
                    size = len(item["transcript"]) + 1
                    if (
                        tail_length + size > overlap
                        or tail_length + size + len(piece) > limit
                    ):
                        break
                    tail.insert(0, item)
                    tail_length += size
                batch, length = tail, tail_length
            batch.append(dict(row, transcript=piece))
            length += len(piece) + (len(batch) > 1)
    if batch:
        yield document(batch, index + 1)
