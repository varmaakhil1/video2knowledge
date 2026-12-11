"""Video2Knowledge command-line interface."""

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
from dataclasses import replace
from pathlib import Path

from jsonschema import ValidationError

from . import __version__
from .config import PRESETS, Settings, settings
from .evidence import rag_chunks, read_jsonl, validate
from .frames import contact_sheets, curate
from .media import MEDIA_SUFFIXES, probe, seconds, source_digest
from .packaging import ARCHIVE_NAME, dump, jsonl, package, write_quality
from .pipeline import (
    extract,
    load,
    manifest,
    output_lock,
    pilot,
    record_updated_outputs,
    resume,
)
from .retrieval import export_selection, retrieve


def timestamp(value):
    try:
        return seconds(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def progress(message):
    if os.getenv("V2K_LOG_FORMAT") == "json":
        message = json.dumps({"message": message}, ensure_ascii=False)
    print(message, file=sys.stderr, flush=True)


def processing_options(parser):
    parser.add_argument("--preset", choices=PRESETS, default="balanced")
    parser.add_argument("--config", type=Path, default=os.getenv("V2K_CONFIG"))
    parser.add_argument("--model")
    parser.add_argument("--revision")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"))
    parser.add_argument("--compute-type")
    parser.add_argument("--language")
    parser.add_argument("--tempo", type=float)
    parser.add_argument("--start", type=timestamp)
    parser.add_argument("--end", type=timestamp)
    for name in (
        "beam-size",
        "sample-rate",
        "chunk-seconds",
        "max-frames",
        "curated",
        "jpeg-quality",
        "document-bytes",
        "zip-bytes",
    ):
        parser.add_argument("--" + name, type=int)
    for name in ("vad", "words", "normalize", "translate", "ocr", "rag"):
        parser.add_argument("--" + name, action=argparse.BooleanOptionalAction)
    parser.add_argument("--interval", type=float)
    parser.add_argument("--initial-prompt")
    parser.add_argument("--ocr-language")
    parser.add_argument("--timestamps", nargs="+", type=timestamp)
    parser.add_argument(
        "--modes",
        nargs="+",
        choices=(
            "interval",
            "scene",
            "difference",
            "keyframe",
            "transcript",
            "requested",
        ),
    )
    parser.add_argument("--image-format", choices=("jpg", "png"))
    parser.add_argument("--profile", choices=("text", "visual", "full"))


def parser():
    command = argparse.ArgumentParser(
        prog="v2k", description="Turn any video into AI-ready knowledge."
    )
    sub = command.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check local dependencies")
    sub.add_parser("version", help="Print the tool version")
    sub.add_parser("info", help="Inspect a local media file").add_argument(
        "source", type=Path
    )
    for name in ("extract", "transcribe", "frames"):
        item = sub.add_parser(
            name,
            help={
                "extract": "Extract and package evidence",
                "transcribe": "Process speech only",
                "frames": "Process visual evidence only",
            }[name],
        )
        processing_options(item)
        item.add_argument("inputs", nargs="+", type=Path)
        item.add_argument("-o", "--output", type=Path)
        item.add_argument("--recursive", action="store_true")
        item.add_argument("--overwrite", action="store_true")
        item.add_argument("--manifest", type=Path)
        item.add_argument("--transcript", type=Path)
    item = sub.add_parser("pilot", help="Compare speech coverage at different tempos")
    item.add_argument("source", type=Path)
    item.add_argument("--tempos", type=float, nargs="+", default=[1.0, 0.75, 0.5])
    processing_options(item)
    for name in ("curate", "package", "retrieve", "validate", "resume", "export"):
        item = sub.add_parser(name)
        item.add_argument("root", type=Path)
        if name == "curate":
            item.add_argument("--count", type=int, default=25)
        if name in {"retrieve", "validate"}:
            item.add_argument("--source-file", type=Path)
        if name == "package":
            item.add_argument(
                "--profile", choices=("text", "visual", "full"), default="full"
            )
            item.add_argument("--zip-bytes", type=int, default=0)
        if name == "retrieve":
            for key in ("evidence-id", "source", "chapter", "keyword", "screenshot-id"):
                item.add_argument("--" + key)
            for key in ("start", "end", "timestamp", "frame-at"):
                item.add_argument("--" + key, type=timestamp)
            item.add_argument("--audio", action="store_true")
            item.add_argument("-o", "--output", type=Path)
        if name == "export":
            item.add_argument("--format", choices=("rag",), required=True)
            item.add_argument("--chunk-size", type=int, default=1200)
            item.add_argument("--overlap", type=int, default=200)
            item.add_argument("-o", "--output", type=Path)
    return command


def input_files(inputs, recursive):
    files = []
    for path in inputs:
        if path.is_dir():
            candidates = path.rglob("*") if recursive else path.glob("*")
            files.extend(
                sorted(
                    p
                    for p in candidates
                    if p.is_file()
                    and p.suffix.lower() in MEDIA_SUFFIXES
                    and not any(
                        part.startswith(".v2k-") for part in p.relative_to(path).parts
                    )
                )
            )
        else:
            files.append(path)
    return list(dict.fromkeys(p.resolve() for p in files))


def process_inputs(args, config):
    paths = input_files(args.inputs, args.recursive)
    if not paths:
        raise ValueError("No media inputs found.")
    if args.transcript and len(paths) > 1:
        raise ValueError(
            "Use a named manifest entry to import transcripts for multiple files."
        )
    manifest_data = manifest(args.manifest)
    input_manifest = manifest_data.get("sources", {})
    failures = 0
    for path in paths:
        try:
            entry = input_manifest.get(path.name, {})
            imported = args.transcript
            if not imported and entry.get("transcript"):
                imported = args.manifest.parent / entry["transcript"]
            if args.output and len(paths) == 1:
                output = args.output
            else:
                suffix = source_digest(path)[:12]
                if sum(p.stem == path.stem for p in paths) > 1:
                    suffix += "-" + hashlib.sha256(os.fsencode(path)).hexdigest()[:8]
                output = (args.output or Path("output")) / f"{path.stem}-{suffix}"
            start = seconds(entry.get("start", 0)) if args.start is None else args.start
            end = args.end if args.end is not None else entry.get("end")
            result = extract(
                path,
                output,
                config,
                start=start,
                end=seconds(end) if end is not None else None,
                chapters=entry.get("chapters", manifest_data.get("chapters", [])),
                transcript=imported,
                mode=args.command,
                overwrite=args.overwrite,
                progress=progress,
            )
            print(result)
        except (
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
            OSError,
            ValidationError,
        ) as error:
            if len(paths) == 1:
                raise
            progress(f"{path.name}: {error_message(error)}")
            failures += 1
    return bool(failures)


def manage_output(args):
    root = args.root
    name = args.command
    if name == "validate":
        show(
            {
                "valid": True,
                "records": validate(root, args.source_file),
                "source_hash_verified": args.source_file is not None,
            }
        )
    elif name == "resume":
        print(resume(root, progress))
    elif name == "retrieve":
        rows = retrieve(
            root,
            **{
                key: getattr(args, key)
                for key in (
                    "evidence_id",
                    "source",
                    "start",
                    "end",
                    "chapter",
                    "keyword",
                    "screenshot_id",
                    "timestamp",
                )
            },
        )
        if args.output:
            export_selection(
                root,
                rows,
                args.output,
                source=args.source_file,
                frame_at=args.frame_at,
                audio=args.audio,
            )
        elif args.audio or args.frame_at is not None:
            raise ValueError("Use --output to export media excerpts.")
        show(rows)
    elif name == "export":
        destination = args.output or root / "RAG_DOCUMENTS.jsonl"
        jsonl(
            destination,
            rag_chunks(
                read_jsonl(root / "EVIDENCE.jsonl"), args.chunk_size, args.overlap
            ),
        )
        print(destination)
    else:
        with output_lock(root) as state:
            validate(root)
            index = load(root / "SCREENSHOT_INDEX.json")
            if name == "curate":
                if args.count < 0:
                    raise ValueError("Curation count must be nonnegative.")
                selected = curate(index["frames"], args.count)
                index["curated"] = [row["id"] for row in selected]

                def sheets():
                    return [
                        file.name
                        for file in root.glob("CONTACT_SHEET*")
                        if file.name == "CONTACT_SHEETS.pdf"
                        or file.stem.removeprefix("CONTACT_SHEET_").isdigit()
                    ]

                previous = sheets()
                for name in previous:
                    (root / name).unlink()
                contact_sheets(root, selected)
                dump(root / "SCREENSHOT_INDEX.json", index)
                report = load(root / "QUALITY_REPORT.json")
                report["curated_screenshots"] = len(selected)
                write_quality(root, report)
                record_updated_outputs(
                    root,
                    state,
                    previous,
                    [
                        *sheets(),
                        "SCREENSHOT_INDEX.json",
                        "QUALITY_REPORT.json",
                        "QUALITY_REPORT.md",
                    ],
                )
                show(index["curated"])
            else:
                selected = [
                    row for row in index["frames"] if row["id"] in index["curated"]
                ]

                def archives():
                    return [
                        file.name
                        for file in root.iterdir()
                        if ARCHIVE_NAME.fullmatch(file.name)
                    ]

                previous = archives()
                package(
                    root,
                    Settings(profile=args.profile, zip_bytes=args.zip_bytes),
                    selected,
                )

                record_updated_outputs(root, state, previous, archives())


def error_message(error):
    if isinstance(error, OSError):
        return f"Local I/O failed ({error.strerror or type(error).__name__}). Check permissions and input paths."
    if isinstance(error, ValidationError):
        return f"Invalid evidence record at {error.json_path}."
    if type(error).__module__.startswith(("huggingface_hub", "httpx")):
        return "Model download failed. Check connectivity, model access, or supply a local model directory."
    return str(error)


def main(argv=None):
    command = parser()
    args = command.parse_args(argv)
    try:
        if args.command == "doctor":
            tools = {
                name: shutil.which(name) is not None
                for name in ("ffmpeg", "ffprobe", "tesseract")
            }
            tools["faster_whisper"] = (
                importlib.util.find_spec("faster_whisper") is not None
            )
            if importlib.util.find_spec("ctranslate2"):
                import ctranslate2

                try:
                    tools["cuda_devices"] = ctranslate2.get_cuda_device_count()
                except RuntimeError:
                    tools["cuda_devices"] = 0
            show(tools)
            return int(not (tools["ffmpeg"] and tools["ffprobe"]))
        if args.command == "version":
            print(__version__)
        elif args.command == "info":
            show(probe(args.source))
        elif args.command in {"extract", "transcribe", "frames", "pilot"}:
            config = settings(
                args.preset,
                args.config,
                {k: getattr(args, k) for k in Settings.__dataclass_fields__},
            )
            if args.command == "pilot":
                show(pilot(args.source, config, args.start or 0, args.end, args.tempos))
            else:
                if args.command == "transcribe":
                    config = replace(config, max_frames=0, profile="text")
                return int(process_inputs(args, config))
        else:
            manage_output(args)
    except Exception as error:
        if isinstance(
            error,
            (ValueError, KeyError, TypeError, RuntimeError, OSError, ValidationError),
        ) or (type(error).__module__.startswith(("av.", "huggingface_hub", "httpx"))):
            command.exit(1, f"v2k: {error_message(error)}\n")
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
