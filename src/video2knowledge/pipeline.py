"""Checkpointed extraction orchestration."""

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from dataclasses import asdict, replace
from pathlib import Path

from jsonschema import ValidationError

from . import __version__
from .config import Settings
from .evidence import build_evidence, check_timeline, quality, rag_chunks, validate
from .frames import contact_sheets, curate, evidence_pdf, extract_frames
from .media import probe, safe_asset, seconds, source_digest
from .packaging import dump, jsonl, package, render
from .transcription import Whisper, import_transcript


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def manifest(path):
    data = load(path) if path else {}
    if not isinstance(data, dict):
        raise ValueError("A manifest must be a JSON object.")
    return data


def chapters_from(rows, duration):
    result = [
        dict(title=row["title"], start=seconds(row["start"]), end=seconds(row["end"]))
        for row in rows
    ]
    check_timeline(result, 0, duration)
    if any(
        not isinstance(row["title"], str) or row["start"] >= row["end"]
        for row in result
    ):
        raise ValueError("Chapters need a title and positive duration.")
    if any(a["end"] > b["start"] for a, b in zip(result, result[1:])):
        raise ValueError("Chapters cannot overlap.")
    return result


@contextmanager
def output_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    state = root / ".v2k-state"
    state.mkdir(mode=0o700, exist_ok=True)
    with sqlite3.connect(state / "lock.sqlite", timeout=1) as db:
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            raise RuntimeError(
                "Another process is using this output directory."
            ) from error
        yield state


def extract(
    path,
    root,
    config,
    *,
    start=0,
    end=None,
    chapters=(),
    transcript=None,
    mode="extract",
    overwrite=False,
    progress=None,
):
    if path.resolve().is_relative_to(root.resolve()) or (
        transcript and transcript.resolve().is_relative_to(root.resolve())
    ):
        raise ValueError("Choose an output directory that does not contain any input.")
    source = probe(path)
    end = source["duration"] if end is None else end
    if not 0 <= start < end <= source["duration"]:
        raise ValueError("Extraction range must be within the media duration.")
    chapters = chapters_from(chapters, source["duration"])
    source.update(id=source["sha256"][:16], start=start, end=end, schema_version="1.0")
    model = Path(config.model)
    parameters = dict(
        source=str(path.resolve()),
        source_sha256=source["sha256"],
        start=start,
        end=end,
        config=asdict(config),
        chapters=chapters,
        mode=mode,
        transcript=str(transcript.resolve()) if transcript else None,
        transcript_sha256=source_digest(transcript) if transcript else None,
        model_files={
            name: source_digest(model / name)
            for name in (
                "model.bin",
                "config.json",
                "tokenizer.json",
                "vocabulary.txt",
                "preprocessor_config.json",
            )
            if model.is_dir() and (model / name).is_file()
        },
        version=__version__,
    )
    # JSON serialization normalizes tuples for cross-process comparisons.
    signature = hashlib.sha256(
        json.dumps(parameters, sort_keys=True).encode()
    ).hexdigest()
    with output_lock(root) as state:
        request = state / "request.json"
        if not request.exists() and any(p != state for p in root.iterdir()):
            raise ValueError("Choose an empty output directory.")
        current = load(request) if request.exists() else {}
        if current and current["signature"] != signature and not overwrite:
            raise ValueError(
                "Input or settings changed. Choose a new output directory or use --overwrite."
            )
        work = state / signature
        work.mkdir(exist_ok=True)
        finished = work / "complete.json"
        if (
            current.get("signature") == signature
            and finished.exists()
            and not overwrite
        ):
            try:
                validate(root, path)
                if all(
                    safe_asset(root, name).is_file()
                    and source_digest(safe_asset(root, name)) == digest
                    for name, digest in load(finished)["files"].items()
                ):
                    return root
            except (OSError, ValueError, ValidationError):
                pass
        dump(request, dict(signature=signature, **parameters))
        if overwrite:
            shutil.rmtree(work)
            work.mkdir()
        started = time.monotonic()
        segments, translation, chunks = speech(
            path, work, source, config, transcript, mode, progress
        )
        staged = work / "artifacts"
        staged.mkdir(exist_ok=True)
        frame_manifest = work / "frames.json"
        if frame_manifest.exists():
            frames = load(frame_manifest)
            if any(
                not (staged / row["path"]).is_file()
                or source_digest(staged / row["path"]) != row["sha256"]
                for row in frames
            ):
                frame_manifest.unlink()
        if not frame_manifest.exists():
            if progress:
                progress("Extracting frames")
            shutil.rmtree(staged / "frames", ignore_errors=True)
            frames = (
                []
                if mode == "transcribe"
                else extract_frames(
                    path, staged / "frames", start, end, segments, config, source["id"]
                )
            )
            dump(frame_manifest, frames)
        selected = curate(frames, config.curated)
        records = build_evidence(source, segments, frames, chapters, translation)
        source["transcription"] = dict(
            model=(Path(config.model).name if chunks and not transcript else None),
            settings=dict(
                tempo=config.tempo,
                beam_size=config.beam_size,
                vad=config.vad,
                word_timestamps=config.words,
                requested_device=config.device,
            ),
            imported=bool(transcript),
        )
        report = quality(
            segments,
            frames,
            selected,
            records,
            start,
            end,
            time.monotonic() - started,
            chunks,
        )
        if progress:
            progress("Building evidence package")
        clear_documents(staged)
        contact_sheets(staged, selected)
        if config.profile == "full":
            visual_records = [r for r in records if r["screenshots"]]
            evidence_pdf(staged, visual_records, frames)
        render(
            staged,
            source,
            segments,
            frames,
            selected,
            records,
            chapters,
            report,
            config,
            translation,
        )
        if config.rag:
            jsonl(staged / "RAG_DOCUMENTS.jsonl", rag_chunks(records))
        if transcript and source_digest(transcript) != parameters["transcript_sha256"]:
            raise ValueError("Imported transcript changed during extraction.")
        validate(staged, path)
        package(staged, config, selected)
        publish_artifacts(root, staged, state / "published.json")
        dump(
            finished,
            {
                "files": {
                    p.relative_to(staged).as_posix(): source_digest(p)
                    for p in staged.rglob("*")
                    if p.is_file()
                }
            },
        )
    return root


def publish_artifacts(root, staged, manifest_path):
    previous = load(manifest_path) if manifest_path.exists() else []
    paths = sorted(
        p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()
    )
    for name in paths:
        destination = safe_asset(root, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=destination.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            try:
                with (staged / name).open("rb") as source:
                    shutil.copyfileobj(source, handle)
                handle.close()
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
    for name in set(previous) - set(paths):
        safe_asset(root, name).unlink(missing_ok=True)
    dump(manifest_path, paths)


def record_updated_outputs(root, state, old_names, new_names):
    """Update completion checks when an explicit CLI command edits derived artifacts."""
    request = state / "request.json"
    if not request.exists():
        return
    finished = state / load(request)["signature"] / "complete.json"
    published = state / "published.json"
    if not finished.exists() or not published.exists():
        return
    complete = load(finished)
    for name in old_names:
        complete["files"].pop(name, None)
    for name in new_names:
        complete["files"][name] = source_digest(safe_asset(root, name))
    dump(finished, complete)
    dump(published, sorted((set(load(published)) - set(old_names)) | set(new_names)))


def clear_documents(root):
    for file in root.iterdir():
        if file.is_file():
            file.unlink()


def speech(path, work, source, config, transcript, mode, progress):
    start, end = source["start"], source["end"]
    if mode == "frames" or not (
        transcript or any(s["codec_type"] == "audio" for s in source["streams"])
    ):
        return [], [], []
    results = []
    if transcript:
        rows = import_transcript(transcript)
        check_timeline(rows, 0, source["duration"])
        if any(not isinstance(row["text"], str) for row in rows):
            raise ValueError("Transcript text must be a string.")
        segments = [
            dict(start=max(start, r["start"]), end=min(end, r["end"]), text=r["text"])
            for r in rows
            if r["start"] < end and r["end"] > start
        ]
        return segments, [], []
    backend = None
    left = start
    while left < end:
        right = min(end, left + config.chunk_seconds)
        checkpoint = work / f"speech-{len(results):06d}.json"
        if checkpoint.exists():
            result = load(checkpoint)
        else:
            if progress:
                progress(f"Transcribing {left:.1f}–{right:.1f}s")
            if backend is None:
                revision = results[0].get("model_revision") if results else None
                backend = Whisper(
                    replace(config, revision=revision) if revision else config
                )
            result = backend.decode(path, left, right)
            if results and result.get("model_revision") != results[0].get(
                "model_revision"
            ):
                raise ValueError(
                    "Model revision changed during resume. Pin the original revision or use --overwrite."
                )
            dump(checkpoint, result)
        results.append(result)
        left = right
    segments = [r for result in results for r in result["segments"]]
    translation = [r for result in results for r in result["translation"]]
    check_timeline(segments, start, end)
    check_timeline(translation, start, end)
    chunks = [
        {k: v for k, v in r.items() if k not in {"segments", "translation"}}
        for r in results
    ]
    return segments, translation, chunks


def resume(root, progress=None):
    request = load(root / ".v2k-state" / "request.json")
    path = Path(request["source"])
    transcript = Path(request["transcript"]) if request["transcript"] else None
    if source_digest(path) != request["source_sha256"] or (
        transcript and source_digest(transcript) != request["transcript_sha256"]
    ):
        raise ValueError("Source or imported transcript changed since extraction.")
    return extract(
        path,
        root,
        Settings(**request["config"]),
        start=request["start"],
        end=request["end"],
        chapters=request["chapters"],
        transcript=transcript,
        mode=request["mode"],
        progress=progress,
    )


def pilot(path, config, start, end, tempos):
    source = probe(path)
    end = min(source["duration"], start + 30) if end is None else end
    if not 0 <= start < end <= source["duration"]:
        raise ValueError("Pilot range must be within the source duration.")
    results = []
    for tempo in tempos:
        backend = Whisper(replace(config, tempo=tempo))
        result = backend.decode(path, start, end)
        check_timeline(result["segments"], start, end)
        results.append(
            dict(
                tempo=tempo,
                **quality(result["segments"], [], [], [], start, end, 0, [result]),
            )
        )
    return {
        "scope": "Technical coverage and consistency, without accuracy assessment",
        "runs": results,
    }
