"""Validated extraction settings and presets."""

import math
import tomllib
from dataclasses import dataclass

PRESETS = {
    "fast": {"model": "tiny", "interval": 30, "max_frames": 20, "beam_size": 1},
    "balanced": {},
    "high-quality": {
        "model": "medium",
        "interval": 8,
        "max_frames": 150,
        "words": True,
    },
    "text-only": {"profile": "text", "max_frames": 0},
    "visual-heavy": {"interval": 5, "max_frames": 200, "curated": 50},
    "ai-upload": {"profile": "visual", "document_bytes": 100000},
    "rag": {"profile": "text", "max_frames": 0, "rag": True},
}


@dataclass(frozen=True)
class Settings:
    model: str = "base"
    revision: str | None = None
    language: str | None = None
    device: str = "auto"
    compute_type: str | None = None
    beam_size: int = 5
    words: bool = True
    vad: bool = True
    initial_prompt: str | None = None
    translate: bool = False
    tempo: float = 1.0
    sample_rate: int = 16000
    normalize: bool = False
    chunk_seconds: int = 300
    interval: float = 15
    max_frames: int = 75
    curated: int = 25
    modes: tuple = ("interval", "scene", "requested")
    timestamps: tuple = ()
    image_format: str = "jpg"
    jpeg_quality: int = 88
    ocr: bool = False
    ocr_language: str = "eng"
    profile: str = "full"
    document_bytes: int = 0
    zip_bytes: int = 0
    rag: bool = False

    def __post_init__(self):
        if self.device not in {"auto", "cpu", "cuda"}:
            raise ValueError("Device must be auto, cpu or cuda.")
        if self.profile not in {"full", "visual", "text"} or self.image_format not in {
            "jpg",
            "png",
        }:
            raise ValueError("Invalid package profile or image format.")
        for value in (self.tempo, self.interval, *self.timestamps):
            if not math.isfinite(value):
                raise ValueError("Numeric settings must be finite.")
        if not 0.5 <= self.tempo <= 2 or self.interval <= 0 or self.chunk_seconds <= 0:
            raise ValueError("Tempo must be 0.5–2 and intervals must be positive.")
        if (
            self.sample_rate < 8000
            or self.beam_size < 1
            or min(
                self.curated,
                self.max_frames,
                self.document_bytes,
                self.zip_bytes,
                *self.timestamps,
            )
            < 0
            or not 1 <= self.jpeg_quality <= 100
        ):
            raise ValueError("Invalid audio, frame, timestamp or package limit.")
        if set(self.modes) - {
            "interval",
            "scene",
            "difference",
            "keyframe",
            "transcript",
            "requested",
        }:
            raise ValueError("Unknown frame extraction mode.")


def settings(preset, config, overrides):
    data = dict(PRESETS[preset])
    if config:
        with config.open("rb") as stream:
            data.update(tomllib.load(stream).get("extraction", {}))
    data.update({key: value for key, value in overrides.items() if value is not None})
    for key in ("modes", "timestamps"):
        if key in data:
            data[key] = tuple(data[key])
    return Settings(**data)
