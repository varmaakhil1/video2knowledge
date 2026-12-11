"""Local speech decoding and timestamp remapping."""

import array
import re
import sys
import tempfile
import wave
from pathlib import Path

from .media import audio_slice, seconds


def remap(row, start, end, tempo):
    row = dict(row)
    for key in ("start", "end"):
        row[key] = round(min(end, max(start, start + row[key] * tempo)), 6)
    if row.get("words"):
        row["words"] = [remap(word, start, end, tempo) for word in row["words"]]
    return row


def import_transcript(path):
    if path.suffix.lower() == ".json":
        import json

        data = json.loads(path.read_text(encoding="utf-8"))
        return data["segments"] if isinstance(data, dict) else data
    if path.suffix.lower() not in {".srt", ".vtt"}:
        raise ValueError("Transcript imports support JSON, SRT and VTT.")
    rows = []
    for block in re.split(r"\n[ \t]*\n", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        for index, line in enumerate(lines):
            if " --> " in line:
                left, right = line.replace(",", ".").split(" --> ", 1)

                def parse_cue(value):
                    value = value.strip().split()[0]
                    return seconds("00:" + value if value.count(":") == 1 else value)

                rows.append(
                    dict(
                        start=parse_cue(left),
                        end=parse_cue(right),
                        text="\n".join(lines[index + 1 :]),
                    )
                )
                break
    if not rows:
        raise ValueError("No subtitle cues found.")
    return rows


class Whisper:
    def __init__(self, config):
        self.config = config
        try:
            import ctranslate2
            from faster_whisper import WhisperModel
            from faster_whisper.utils import download_model
        except ImportError as error:
            raise RuntimeError(
                "Install Video2Knowledge with the transcription extra."
            ) from error
        self.model_class = WhisperModel
        self.device = config.device
        self.warnings = []
        if self.device == "auto":
            try:
                self.device = "cuda" if ctranslate2.get_cuda_device_count() else "cpu"
            except RuntimeError:
                self.device = "cpu"
                self.warnings.append("CUDA detection failed. Using CPU.")
        model = Path(config.model)
        self.model_path = (
            model
            if model.is_dir()
            else Path(download_model(config.model, revision=config.revision))
        )
        self.revision = (
            self.model_path.name if self.model_path.parent.name == "snapshots" else None
        )
        if not (self.model_path / "tokenizer.json").is_file():
            raise ValueError(
                "A local Whisper model requires tokenizer.json for offline decoding."
            )
        try:
            self.load()
        except RuntimeError:
            if self.device != "cuda":
                raise
            self.fallback()

    def load(self, cpu_fallback=False):
        self.compute_type = (None if cpu_fallback else self.config.compute_type) or (
            "float16" if self.device == "cuda" else "int8"
        )
        self.model = self.model_class(
            str(self.model_path), device=self.device, compute_type=self.compute_type
        )

    def fallback(self):
        self.warnings.append("CUDA execution failed. Retrying with CPU int8.")
        self.device = "cpu"
        self.model = None
        self.load(cpu_fallback=True)

    def decode(self, path, start, end):
        cfg = self.config
        with tempfile.TemporaryDirectory() as directory:
            wav = Path(directory) / "decode.wav"
            audio_slice(
                path,
                start,
                end,
                wav,
                tempo=cfg.tempo,
                rate=cfg.sample_rate,
                normalize=cfg.normalize,
            )
            try:
                result = self.decode_file(wav)
            except RuntimeError:
                if self.device != "cuda":
                    raise
                self.fallback()
                result = self.decode_file(wav)
            # Inspect decoded PCM without adding an audio library requirement.
            silence = []
            with wave.open(str(wav), "rb") as stream:
                rate = stream.getframerate()
                chunk = max(1, rate // 2)
                offset = 0
                while data := stream.readframes(chunk):
                    samples = array.array("h", data)
                    if sys.byteorder == "big":
                        samples.byteswap()
                    if sum(s * s for s in samples) / len(samples) < 32768**2 * 1e-4:
                        left = min(end, start + offset / rate * cfg.tempo)
                        right = min(end, left + len(samples) / rate * cfg.tempo)
                        if silence and silence[-1][1] == left:
                            silence[-1][1] = right
                        elif left < right:
                            silence.append([left, right])
                    offset += len(samples)
        for key in ("segments", "translation"):
            result[key] = [remap(row, start, end, cfg.tempo) for row in result[key]]
        return dict(
            result,
            silence=silence,
            device=self.device,
            compute_type=self.compute_type,
            model_revision=self.revision,
            warnings=self.warnings.copy(),
        )

    def decode_file(self, wav):
        cfg = self.config

        def decode(task, words):
            segments, info = self.model.transcribe(
                str(wav),
                language=cfg.language,
                task=task,
                beam_size=cfg.beam_size,
                vad_filter=cfg.vad,
                word_timestamps=words,
                initial_prompt=cfg.initial_prompt,
                multilingual=cfg.language is None,
            )
            rows = []
            for item in segments:
                row = dict(start=item.start, end=item.end, text=item.text.strip())
                if item.words:
                    row["words"] = [
                        dict(
                            start=w.start,
                            end=w.end,
                            text=w.word,
                            probability=w.probability,
                        )
                        for w in item.words
                    ]
                rows.append(row)
            return rows, info.language

        segments, language = decode("transcribe", cfg.words)
        translation = decode("translate", False)[0] if cfg.translate else []
        return dict(segments=segments, translation=translation, language=language)
