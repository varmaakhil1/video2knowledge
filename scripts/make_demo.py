"""Generate an original, synthetic video about measuring length."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

SLIDES = [
    (
        "Choose a ruler",
        "Start at zero.",
        "Use a ruler to measure the length of an object.",
        0,
    ),
    (
        "Align the object",
        "Place the edge at zero.",
        "Line up one end of the object with the zero mark.",
        4,
    ),
    (
        "Read the mark",
        "The block is 4 cm long.",
        "The other end reaches four centimeters.",
        4,
    ),
]


def ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True
    )


def make_demo(output):
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        for index, (title, subtitle, speech, length) in enumerate(SLIDES):
            filters = [
                "drawbox=x=52:y=170:w=520:h=90:color=white:t=2",
                f"drawtext=text='{title}':x=52:y=40:fontcolor=white:fontsize=36",
                f"drawtext=text='{subtitle}':x=52:y=96:fontcolor=white:fontsize=23",
            ]
            for mark in range(7):
                x = 70 + 65 * mark
                filters.append(f"drawbox=x={x}:y=223:w=2:h=26:color=white:t=fill")
                filters.append(
                    f"drawtext=text={mark}:x={x}:y=269:fontcolor=white:fontsize=20"
                )
            if length:
                filters.append(
                    f"drawbox=x=70:y=184:w={65 * length}:h=33:color=orange:t=fill"
                )
            ffmpeg(
                "-f",
                "lavfi",
                "-i",
                "color=c=0x192a42:s=640x360:r=10:d=5",
                "-f",
                "lavfi",
                "-i",
                f"flite=text='{speech}'",
                "-vf",
                ",".join(filters),
                "-af",
                "apad",
                "-t",
                5,
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                folder / f"{index}.mp4",
            )
        playlist = folder / "concat.txt"
        playlist.write_text("".join(f"file '{i}.mp4'\n" for i in range(len(SLIDES))))
        ffmpeg("-f", "concat", "-safe", 1, "-i", playlist, "-c", "copy", output)
    output.with_suffix(".chapters.json").write_text(
        json.dumps(
            {
                "chapters": [
                    {"title": slide[0], "start": index * 5, "end": (index + 1) * 5}
                    for index, slide in enumerate(SLIDES)
                ]
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    make_demo(parser.parse_args().output)
