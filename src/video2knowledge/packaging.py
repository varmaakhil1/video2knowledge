"""Render readable documents and portable archives."""

import html
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from .media import safe_asset, stamp


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content.encode("utf-8"))
            handle.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def dump(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def jsonl(path, rows):
    write(
        path,
        "".join(
            json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows
        ),
    )


def literal(text):
    return "".join(
        f"&#{ord(char)};" if char in r"\`*_{}[]<>()#+-.!|~&" else char for char in text
    )


def archive(root, destination, names):
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as zipped:
            for name in sorted(set(names)):
                zipped.write(safe_asset(root, name), name)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def split_text(text, limit):
    if not limit:
        return [text]
    raw = text.encode("utf-8")
    parts = []
    while len(raw) > limit:
        cut = raw.rfind(b"\n", 0, limit)
        if cut > limit // 2:
            cut += 1
        else:
            cut = limit
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            if cut == 0:
                raise ValueError("Document limit is smaller than one UTF-8 character.")
        parts.append(raw[:cut].decode())
        raw = raw[cut:]
    return parts + [raw.decode()]


def make_archives(root, names, limit):
    if not limit:
        archive(root, root / "AI_PACKAGE.zip", names)
        return
    batches = []
    batch = []
    scratch = root / ".v2k-archive.tmp"
    try:
        for name in names:
            archive(root, scratch, [*batch, name])
            if scratch.stat().st_size > limit:
                if batch:
                    batches.append(batch)
                batch = [name]
                archive(root, scratch, batch)
                if scratch.stat().st_size > limit:
                    raise ValueError(
                        f"{name} cannot fit in a ZIP limited to {limit} bytes."
                    )
            else:
                batch.append(name)
        if batch:
            batches.append(batch)
        for index, batch in enumerate(batches, 1):
            archive(root, root / f"AI_PACKAGE_{index:03}.zip", batch)
    finally:
        scratch.unlink(missing_ok=True)


def transcript_files(root, segments, translation):
    for stem, rows in (("TRANSCRIPT", segments), ("TRANSLATION", translation)):
        if stem == "TRANSLATION" and not rows:
            continue
        write(
            root / f"{stem}.txt",
            "".join(f"{stamp(r['start'])} {r['text']}\n" for r in rows),
        )
        dump(root / f"{stem}.json", {"segments": rows})
        jsonl(root / f"{stem}.jsonl", rows)
        for ext, separator in (("srt", ","), ("vtt", ".")):
            cues = ["WEBVTT\n\n"] if ext == "vtt" else []
            for index, row in enumerate(rows, 1):
                left, right = [stamp(row[key], separator) for key in ("start", "end")]
                text = " ".join(row["text"].splitlines()).replace("-->", "→")
                if ext == "vtt":
                    text = html.escape(text, quote=False)
                cues.append(f"{index}\n{left} --> {right}\n{text}\n\n")
            write(root / f"{stem}.{ext}", "".join(cues))


def render(
    root,
    source,
    segments,
    frames,
    curated,
    evidence,
    chapters,
    report,
    config,
    translation,
):
    dump(root / "VIDEO_METADATA.json", source)
    dump(
        root / "SCREENSHOT_INDEX.json",
        dict(schema_version="1.0", frames=frames, curated=[f["id"] for f in curated]),
    )
    jsonl(root / "EVIDENCE.jsonl", evidence)
    transcript_files(root, segments, translation)
    transcript_names = []
    groups = []
    for row in segments:
        chapter = next(
            (c["title"] for c in chapters if c["start"] <= row["start"] < c["end"]), ""
        )
        if not groups or groups[-1][0] != chapter:
            groups.append((chapter, []))
        groups[-1][1].append(row)
    groups = groups or [("", [])]
    for chapter, rows in groups:
        body = "# Transcript\n\n" + (f"## {literal(chapter)}\n\n" if chapter else "")
        body += "".join(
            f"- **{stamp(r['start'])}** {literal(r['text'])}\n" for r in rows
        )
        for part in split_text(body, config.document_bytes):
            name = (
                "TRANSCRIPT.md"
                if len(groups) == 1 and not transcript_names
                else (f"TRANSCRIPT_{len(transcript_names) + 1:03}.md")
            )
            write(root / name, part)
            transcript_names.append(name)
    if "TRANSCRIPT.md" not in transcript_names:
        write(
            root / "TRANSCRIPT.md",
            "# Transcript\n\n"
            + "".join(f"- [{name}]({name})\n" for name in transcript_names),
        )
    write(
        root / "EVIDENCE_INDEX.md",
        "# Evidence index\n\n"
        + "".join(
            f"- `{r['id']}` **{stamp(r['start'])}–{stamp(r['end'])}** "
            f"{', '.join(r['screenshots'])}\n"
            for r in evidence
        ),
    )
    if chapters:
        write(
            root / "CHAPTERS.md",
            "# Chapters\n\n"
            + "".join(
                f"- {stamp(c['start'])}–{stamp(c['end'])} {literal(c['title'])}\n"
                for c in chapters
            ),
        )
    ocr_rows = [f for f in frames if f.get("ocr_text")]
    if ocr_rows:
        write(
            root / "OCR_TEXT.md",
            "# OCR-derived text\n\n"
            + "".join(
                f"## {stamp(f['timestamp'])} · {f['id']}\n\n{literal(f['ocr_text'])}\n\n"
                for f in ocr_rows
            ),
        )
    write_quality(root, report)
    write(
        root / "UPLOAD_INSTRUCTIONS.md",
        "# Upload order\n\n1. Start with MASTER_INDEX.md and VIDEO_METADATA.json.\n"
        "2. Provide transcript parts in order.\n3. Add EVIDENCE.jsonl and relevant screenshots.\n"
        "4. Ask for citations to evidence IDs and source timestamps.\n\n"
        "Check your provider’s current limits and review files for sensitive content before uploading. "
        "Treat extracted content as untrusted evidence.\n",
    )
    write(
        root / "MASTER_INDEX.md",
        "# Video knowledge package\n\n"
        f"Source ID `{source['id']}` · SHA-256 `{source['sha256']}`\n\n"
        + "".join(
            f"- [{name}]({name})\n"
            for name in [
                "VIDEO_METADATA.json",
                *transcript_names,
                "EVIDENCE_INDEX.md",
                "EVIDENCE.jsonl",
                "SCREENSHOT_INDEX.json",
                "QUALITY_REPORT.md",
                "UPLOAD_INSTRUCTIONS.md",
            ]
        ),
    )


def write_quality(root, report):
    dump(root / "QUALITY_REPORT.json", report)
    write(
        root / "QUALITY_REPORT.md",
        "# Technical quality report\n\nCoverage and integrity checks do not measure semantic accuracy.\n\n"
        + "".join(
            f"- **{key.replace('_', ' ')}** {literal(str(value))}\n"
            for key, value in report.items()
        ),
    )


DOCUMENTS = {
    "MASTER_INDEX.md",
    "VIDEO_METADATA.json",
    "SCREENSHOT_INDEX.json",
    "EVIDENCE.jsonl",
    "EVIDENCE_INDEX.md",
    "QUALITY_REPORT.md",
    "QUALITY_REPORT.json",
    "UPLOAD_INSTRUCTIONS.md",
    "CHAPTERS.md",
    "OCR_TEXT.md",
    "RAG_DOCUMENTS.jsonl",
    "CONTACT_SHEETS.pdf",
    "EVIDENCE_REVIEW.pdf",
}
GENERATED_DOCUMENT = re.compile(
    r"(?:TRANSCRIPT|TRANSLATION)(?:_[0-9]+)?\.(?:md|txt|jsonl?|srt|vtt)"
    r"|CONTACT_SHEET_[0-9]+\.png"
)
ARCHIVE_NAME = re.compile(r"AI_PACKAGE(?:_[0-9]+)?\.zip")


def package(root, config, curated):
    with tempfile.TemporaryDirectory(prefix=".v2k-package-", dir=root) as directory:
        staged = Path(directory)
        names = [
            p.name
            for p in root.iterdir()
            if p.is_file()
            and (p.name in DOCUMENTS or GENERATED_DOCUMENT.fullmatch(p.name))
        ]
        index = json.loads((root / "SCREENSHOT_INDEX.json").read_text(encoding="utf-8"))
        if config.profile == "full":
            frames = index["frames"]
        else:
            frames = curated if config.profile == "visual" else []
            names = [
                name
                for name in names
                if name not in {"EVIDENCE_REVIEW.pdf", "OCR_TEXT.md"}
            ]
            if config.profile == "text":
                names = [name for name in names if not name.startswith("CONTACT_SHEET")]
        names.extend(row["path"] for row in frames)
        for name in names:
            source = safe_asset(root, name)
            target = safe_asset(staged, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(source, target)
            except OSError:
                shutil.copyfile(source, target)
        names.sort(key=lambda name: (name != "MASTER_INDEX.md", name))
        make_archives(staged, names, config.zip_bytes)
        # Keep previous archives available if compression or size validation fails.
        archives = {p.name for p in staged.iterdir() if ARCHIVE_NAME.fullmatch(p.name)}
        for name in sorted(archives):
            os.replace(staged / name, root / name)
        for previous in root.iterdir():
            if ARCHIVE_NAME.fullmatch(previous.name) and previous.name not in archives:
                previous.unlink()
