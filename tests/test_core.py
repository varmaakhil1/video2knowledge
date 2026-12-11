import json
import shutil
import subprocess
import wave
from pathlib import Path
from zipfile import ZipFile

import pytest

from video2knowledge import pipeline
from video2knowledge.cli import main
from video2knowledge.config import Settings, settings
from video2knowledge.evidence import SCHEMA, rag_chunks, read_jsonl, validate
from video2knowledge.media import audio_slice, probe, safe_asset, seconds, source_digest
from video2knowledge.packaging import split_text
from video2knowledge.retrieval import export_selection, retrieve
from video2knowledge.transcription import Whisper, import_transcript, remap


@pytest.fixture
def media(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg and FFprobe required")
    path = tmp_path / "source with spaces.mkv"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=160x90:r=5:d=4",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=4",
            "-c:v",
            "ffv1",
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        check=True,
    )
    return path


def test_metadata_audio_and_tempo(media, tmp_path):
    metadata = probe(media)
    assert metadata["duration"] == 4
    assert metadata["sha256"] == source_digest(media)
    wav = tmp_path / "audio.wav"
    audio_slice(media, 1, 2, wav, tempo=0.5, rate=12000)
    with wave.open(str(wav)) as decoded:
        assert decoded.getframerate() == 12000
        assert decoded.getnchannels() == 1
        assert decoded.getnframes() / 12000 == pytest.approx(2, abs=0.08)
        assert any(decoded.readframes(1000))
    assert remap(
        dict(start=0.2, end=3, words=[dict(start=0.3, end=0.8)]), 1, 2, 0.5
    ) == {"start": 1.1, "end": 2, "words": [{"start": 1.15, "end": 1.4}]}


def test_configuration_and_paths(tmp_path):
    config = tmp_path / "config.toml"
    config.write_text('[extraction]\nmodel="small"\nbeam_size=4\n')
    assert settings("fast", config, {"beam_size": 2}).model == "small"
    assert settings("fast", config, {"beam_size": 2}).beam_size == 2
    assert seconds("01:02:03.250") == 3723.25
    assert "".join(split_text("éあéあ", 4)) == "éあéあ"
    for value in ("nan", "-1", "00:60:00"):
        with pytest.raises(ValueError):
            seconds(value)
    with pytest.raises(ValueError):
        Settings(tempo=0)
    with pytest.raises(ValueError):
        safe_asset(tmp_path, "../secret")


def test_subtitles(tmp_path):
    srt = tmp_path / "sample.srt"
    srt.write_text("1\n00:00:00,500 --> 00:00:02,000\nhello\nworld\n")
    vtt = tmp_path / "sample.vtt"
    vtt.write_text("WEBVTT\n\n00:00.500 --> 00:02.000 align:start\nhello\nworld\n")
    assert (
        import_transcript(srt)
        == import_transcript(vtt)
        == [dict(start=0.5, end=2, text="hello\nworld")]
    )


def test_end_to_end_and_retrieval(media, tmp_path):
    srt = tmp_path / "demo.srt"
    srt.write_text(
        "1\n00:00:00,100 --> 00:00:02,500\nWatch the [shape](https://example.test).\n"
    )
    root = tmp_path / "evidence"
    assert (
        main(
            [
                "extract",
                str(media),
                "-o",
                str(root),
                "--transcript",
                str(srt),
                "--timestamps",
                "1.1",
                "--interval",
                "0.5",
                "--rag",
            ]
        )
        == 0
    )
    assert validate(root, media) > 0
    rows = retrieve(root, start=1.1, end=1.3, keyword="SHAPE")
    assert len(rows) == 1
    assert retrieve(root, evidence_id=rows[0]["id"]) == rows
    assert rows[0]["screenshots"]
    index = json.loads((root / "SCREENSHOT_INDEX.json").read_text())
    assert any(
        frame["timestamp"] == 1.2 and "requested" in frame["reasons"]
        for frame in index["frames"]
    )
    assert all(f["width"] == 160 and f["height"] == 90 for f in index["frames"])
    selected = tmp_path / "selection"
    export_selection(root, rows, selected, audio=True, frame_at=1.1)
    assert (selected / "AUDIO.wav").is_file()
    assert (
        json.loads((selected / "EXCERPT_METADATA.json").read_text())["frame_timestamp"]
        == 1.2
    )
    assert (root / "CONTACT_SHEETS.pdf").read_bytes().startswith(b"%PDF")
    assert (root / "CONTACT_SHEET_001.png").is_file()
    assert "[shape](" not in (root / "TRANSCRIPT.md").read_text()
    assert read_jsonl(root / "RAG_DOCUMENTS.jsonl")[0]["evidence_ids"] == [
        rows[0]["id"]
    ]
    with ZipFile(root / "AI_PACKAGE.zip") as zipped:
        assert zipped.testzip() is None
        assert "MASTER_INDEX.md" in zipped.namelist()
        assert not any(name.startswith(".") for name in zipped.namelist())
        assert str(tmp_path).encode() not in zipped.read("VIDEO_METADATA.json")
    assert pipeline.resume(root) == root
    with pytest.raises(ValueError, match="changed"):
        pipeline.extract(media, root, Settings(), transcript=srt)


def test_resume_chunk_checkpoints(media, tmp_path, monkeypatch):
    calls = []

    class Backend:
        def __init__(self, _config):
            pass

        def decode(self, path, start, end):
            calls.append(start)
            if calls == [0, 2]:
                raise RuntimeError("interrupted")
            return dict(
                segments=[dict(start=start, end=end, text="Synthetic speech")],
                translation=[],
                device="cpu",
            )

    monkeypatch.setattr(pipeline, "Whisper", Backend)
    root = tmp_path / "resume"
    with pytest.raises(RuntimeError, match="interrupted"):
        pipeline.extract(media, root, Settings(chunk_seconds=2, max_frames=0))
    pipeline.resume(root)
    assert calls == [0, 2, 2]
    pipeline.resume(root)
    assert calls == [0, 2, 2]


def test_invalid_media_and_dependencies(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="local media"):
        probe(tmp_path / "missing.mp4")
    path = tmp_path / "invalid.mp4"
    path.write_text("invalid")
    if shutil.which("ffprobe"):
        with pytest.raises(RuntimeError, match="ffprobe failed"):
            probe(path)
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="Install ffprobe"):
        probe(path)


def test_cpu_fallback():
    model = Whisper.__new__(Whisper)
    model.config = Settings(device="cuda", compute_type="float16")
    model.device = "cuda"
    model.warnings = []
    model.model_path = Path("synthetic")
    model.model_class = lambda *args, **kwargs: kwargs
    model.fallback()
    assert model.model == {"device": "cpu", "compute_type": "int8"}
    assert model.warnings


def test_rag_preserves_chapter_and_citations():
    rows = [
        dict(
            id="a",
            source_id="source",
            source_sha256="0" * 64,
            start=0,
            end=1,
            transcript="one two three four five",
            screenshots=["frame"],
            chapter="first",
        ),
        dict(
            id="b",
            source_id="source",
            source_sha256="0" * 64,
            start=1,
            end=2,
            transcript="six",
            screenshots=[],
            chapter="second",
        ),
    ]
    chunks = list(rag_chunks(rows, limit=12, overlap=3))
    assert all(len(chunk["text"]) <= 12 for chunk in chunks)
    assert [chunk["chapter"] for chunk in chunks] == [
        "first",
        "first",
        "first",
        "second",
    ]
    assert chunks[0]["evidence_ids"] == ["a"]
    assert SCHEMA["properties"]["schema_version"]["const"] == "1.0"


def test_packaging_ignores_unrelated_files_and_checks_integrity(media, tmp_path):
    root = tmp_path / "output"
    pipeline.extract(media, root, Settings(interval=0.5), mode="frames")
    (root / "unrelated.txt").write_text("Sensitive synthetic fixture")
    assert main(["package", str(root), "--profile", "text"]) == 0
    with ZipFile(root / "AI_PACKAGE.zip") as zipped:
        assert "unrelated.txt" not in zipped.namelist()
        assert "EVIDENCE_REVIEW.pdf" not in zipped.namelist()
        assert not any(name.startswith("frames/") for name in zipped.namelist())
    frame = next((root / "frames").iterdir())
    frame.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="hash mismatch"):
        validate(root, media)
    pipeline.resume(root)
    assert validate(root, media) > 0


def test_resume_rejects_changed_import(media, tmp_path):
    root = tmp_path / "output"
    imported = tmp_path / "track.json"
    imported.write_text('[{"start": 0.1, "end": 1.2, "text": "first"}]')
    pipeline.extract(media, root, Settings(max_frames=0), transcript=imported)
    imported.write_text('[{"start": 0.1, "end": 1.2, "text": "second"}]')
    with pytest.raises(ValueError, match="changed"):
        pipeline.resume(root)
    assert retrieve(root, keyword="first")
