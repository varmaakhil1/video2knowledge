"""Opt-in interfaces for visual interpretation."""

from pathlib import Path
from typing import Protocol

from .media import safe_asset, source_digest
from .packaging import jsonl
from .pipeline import load


class VisualAnalyzer(Protocol):
    """Provide an explicitly configured local or external image interpreter."""

    name: str

    def describe(self, image: Path, *, screenshot_id: str, timestamp: float) -> str: ...


def analyze_frames(
    root: Path, analyzer: VisualAnalyzer, output: Path, *, curated_only=True
):
    """Write model interpretations as a separate JSONL file linked by screenshot ID.

    Passing the adapter authorizes it to read the selected screenshot files.
    Configure and review the implementation before use, particularly if it sends files externally.
    """
    if output.exists():
        raise ValueError("Choose a new file for visual analysis output.")
    index = load(root / "SCREENSHOT_INDEX.json")
    curated = set(index["curated"])

    def observations():
        for frame in index["frames"]:
            if curated_only and frame["id"] not in curated:
                continue
            image = safe_asset(root, frame["path"])
            if source_digest(image) != frame["sha256"]:
                raise ValueError("Screenshot hash mismatch.")
            description = analyzer.describe(
                image, screenshot_id=frame["id"], timestamp=frame["timestamp"]
            )
            if not isinstance(description, str):
                raise TypeError("The visual analyzer must return text.")
            yield {
                "schema_version": "1.0",
                "kind": "model_generated_interpretation",
                "model": analyzer.name,
                "screenshot_id": frame["id"],
                "source_id": frame["source_id"],
                "timestamp": frame["timestamp"],
                "description": description,
            }

    jsonl(output, observations())
