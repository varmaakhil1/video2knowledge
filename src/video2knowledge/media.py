"""Media probing, source identity and audio conversion."""

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

MEDIA_FORMATS = (
    "mov,matroska,webm,avi,wav,mp3,flac,ogg,aac,mpegts,mpeg,asf,flv,3gp,m4a,mp4,mj2"
)

MEDIA_SUFFIXES = {
    ".mp4",
    ".mkv",
    ".mov",
    ".avi",
    ".webm",
    ".m4v",
    ".wav",
    ".mp3",
    ".m4a",
    ".flac",
    ".ogg",
    ".aac",
    ".opus",
}


def source_digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def run(tool, *arguments):
    executable = shutil.which(tool)
    if not executable:
        raise RuntimeError(f"Install {tool} and add it to PATH.")
    result = subprocess.run([executable, *map(str, arguments)], capture_output=True)
    if result.returncode:
        # External diagnostics may contain private absolute paths or input metadata.
        raise RuntimeError(
            f"{tool} failed with status {result.returncode}. Check the input and codecs."
        )
    return result.stdout


def probe(path):
    if not path.is_file():
        raise ValueError(f"Expected a local media file: {path.name}")
    raw = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            MEDIA_FORMATS,
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            path.resolve(),
        )
    )
    streams = raw.get("streams", [])
    if not any(s["codec_type"] in {"audio", "video"} for s in streams):
        raise ValueError("No audio or video stream found.")
    duration = float(raw.get("format", {}).get("duration", 0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Media needs a known positive duration.")
    keys = (
        "index",
        "codec_type",
        "codec_name",
        "width",
        "height",
        "sample_rate",
        "channels",
        "start_time",
        "duration",
        "avg_frame_rate",
    )
    return {
        "filename": path.name,
        "bytes": path.stat().st_size,
        "duration": duration,
        "sha256": source_digest(path),
        "streams": [
            {key: stream[key] for key in keys if key in stream}
            for stream in streams
            if stream["codec_type"] in {"audio", "video"}
        ],
    }


def seconds(value):
    parts = str(value).split(":")
    if len(parts) not in (1, 3):
        raise ValueError("Use seconds or HH:MM:SS.mmm.")
    values = [float(part) for part in parts]
    if any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Timestamps must be finite and nonnegative.")
    if len(values) == 3 and (values[0] % 1 or values[1] % 1 or max(values[1:]) >= 60):
        raise ValueError("Invalid clock timestamp.")
    return sum(v * 60**i for i, v in enumerate(reversed(values)))


def stamp(seconds, separator="."):
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    secs, fraction = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02}{separator}{fraction:03}"


def audio_slice(path, start, end, destination, *, tempo=1, rate=16000, normalize=False):
    filters = [
        f"aresample={rate}:async=1:first_pts=0",
        f"apad=whole_dur={end - start}",
        f"atrim=duration={end - start}",
    ]
    if normalize:
        filters.append("loudnorm")
    if tempo != 1:
        filters.append(f"atempo={tempo}")
    run(
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        MEDIA_FORMATS,
        "-ss",
        start,
        "-i",
        path.resolve(),
        "-map",
        "0:a:0",
        "-vn",
        "-af",
        ",".join(filters),
        "-ar",
        rate,
        "-ac",
        1,
        "-c:a",
        "pcm_s16le",
        "-t",
        (end - start) / tempo,
        destination,
    )


def safe_asset(root, relative):
    path = Path(relative)
    target = (root / path).resolve()
    if (
        path.is_absolute()
        or ".." in path.parts
        or not target.is_relative_to(root.resolve())
    ):
        raise ValueError("Unsafe evidence asset path.")
    return target
