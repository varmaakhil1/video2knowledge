"""Decode native frames and curate visual evidence using image differences."""

from bisect import bisect_left

import av
from PIL import Image, ImageChops, ImageDraw, ImageStat

from .media import MEDIA_FORMATS, run, source_digest, stamp


def frame_stream(path, start, end):
    with av.open(
        str(path.resolve()),
        options={
            "protocol_whitelist": "file",
            "format_whitelist": MEDIA_FORMATS,
            "enable_drefs": "0",
        },
    ) as container:
        if not container.streams.video:
            return
        stream = container.streams.video[0]
        origin = (container.start_time or 0) / av.time_base
        if start > 0:
            container.seek(round((start + origin) * av.time_base), backward=True)
        for frame in container.decode(stream):
            if frame.time is None:
                continue
            timestamp = round(frame.time - origin, 6)
            if timestamp > end:
                break
            if timestamp >= start:
                yield timestamp, frame


def exact_frame(path, timestamp, end, destination):
    for actual, frame in frame_stream(path, timestamp, end):
        frame.to_image().save(destination)
        return actual
    raise ValueError("No decoded frame exists at or after the requested timestamp.")


def extract_frames(path, folder, start, end, segments, config, source_id):
    if not config.max_frames:
        return []
    folder.mkdir(parents=True, exist_ok=True)
    modes = set(config.modes)
    targets = {
        "requested": sorted(t for t in config.timestamps if start <= t <= end),
        "transcript": sorted(row["start"] for row in segments),
    }
    target_indexes = dict.fromkeys(targets, 0)
    segment_starts = [row["start"] for row in segments]
    next_interval = start
    previous = None
    last_saved = None
    rows = []
    for timestamp, frame in frame_stream(path, start, end):
        reasons = []
        if "interval" in modes and timestamp >= next_interval:
            reasons.append("interval")
            next_interval = (
                start
                + (int((timestamp - start) / config.interval) + 1) * config.interval
            )
        for reason, times in targets.items():
            index = target_indexes[reason]
            if reason in modes and index < len(times) and timestamp >= times[index]:
                reasons.append(reason)
                target_indexes[reason] = bisect_left(times, timestamp, lo=index)
                while (
                    target_indexes[reason] < len(times)
                    and times[target_indexes[reason]] <= timestamp
                ):
                    target_indexes[reason] += 1
        if "keyframe" in modes and frame.key_frame:
            reasons.append("keyframe")
        preview = frame.reformat(width=64, height=36, format="rgb24").to_image()
        change = difference(previous, preview) if previous else 1.0
        previous = preview
        if "scene" in modes and change >= 0.23:
            reasons.append("scene")
        if "difference" in modes and change >= 0.035:
            reasons.append("difference")
        if not reasons:
            continue
        similarity = 1 - difference(last_saved, preview) if last_saved else None
        if len(rows) >= config.max_frames:
            if "requested" not in reasons:
                continue
            replace = next(
                (
                    i
                    for i in reversed(range(len(rows)))
                    if "requested" not in rows[i]["reasons"]
                ),
                None,
            )
            if replace is None:
                continue
            (folder.parent / rows[replace]["path"]).unlink()
            rows.pop(replace)
        last_saved = preview
        frame_id = f"{source_id}-frame-{len(rows) + 1:06d}-{round(timestamp * 1e6)}"
        destination = folder / f"{frame_id}.{config.image_format}"
        save_options = (
            {"quality": config.jpeg_quality} if config.image_format == "jpg" else {}
        )
        frame.to_image().save(destination, **save_options)
        related = bisect_left(segment_starts, timestamp)
        if related == len(segments) or segments[related]["start"] > timestamp:
            related -= 1
        row = dict(
            id=frame_id,
            source_id=source_id,
            timestamp=timestamp,
            width=frame.width,
            height=frame.height,
            reasons=reasons,
            path=f"{folder.name}/{destination.name}",
            sha256=source_digest(destination),
            visual_similarity=similarity,
            transcript_segment=(
                related + 1
                if related >= 0 and segments[related]["end"] >= timestamp
                else None
            ),
        )
        if config.ocr:
            row["ocr_text"] = (
                run("tesseract", destination, "stdout", "-l", config.ocr_language)
                .decode("utf-8")
                .strip()
            )
        rows.append(row)
    return rows


def difference(left, right):
    return sum(ImageStat.Stat(ImageChops.difference(left, right)).mean) / (3 * 255)


def curate(rows, count):
    ranked = sorted(
        rows,
        key=lambda row: (
            "requested" in row["reasons"],
            "scene" in row["reasons"],
            bool(row.get("ocr_text")),
            1 - (row["visual_similarity"] or 0),
        ),
        reverse=True,
    )
    selected = [
        row
        for row in ranked
        if "requested" in row["reasons"] or (row["visual_similarity"] or 0) < 0.985
    ][:count]
    return sorted(selected, key=lambda row: row["timestamp"])


def contact_sheets(root, rows):
    pages = []
    for offset in range(0, len(rows), 12):
        page = Image.new("RGB", (990, 880), "white")
        draw = ImageDraw.Draw(page)
        for index, row in enumerate(rows[offset : offset + 12]):
            x, y = index % 3 * 330 + 8, index // 3 * 220 + 8
            with Image.open(root / row["path"]) as image:
                image.thumbnail((312, 165))
                page.paste(image.convert("RGB"), (x, y))
            draw.text((x, y + 168), row["id"], fill="black")
            draw.text(
                (x, y + 184),
                f"{stamp(row['timestamp'])}  {row['source_id']}",
                fill="black",
            )
        page.save(root / f"CONTACT_SHEET_{offset // 12 + 1:03}.png")
        pages.append(page)
    if pages:
        pages[0].save(
            root / "CONTACT_SHEETS.pdf", save_all=True, append_images=pages[1:]
        )


def evidence_pdf(root, records, frames):
    """Render a review PDF with timestamps, transcript excerpts and linked frames."""
    import textwrap

    from PIL import ImageFont

    if not records:
        return
    font = ImageFont.load_default(size=20)
    images = {row["id"]: row for row in frames}
    pages = []
    for offset in range(0, len(records), 6):
        page = Image.new("RGB", (1100, 1440), "white")
        draw = ImageDraw.Draw(page)
        draw.text((40, 35), "Video2Knowledge evidence review", fill="black", font=font)
        for index, row in enumerate(records[offset : offset + 6]):
            top = 96 + 216 * index
            span = f"{stamp(row['start'])}–{stamp(row['end'])}"
            draw.text((40, top), f"{span}  {row['id']}", fill="black", font=font)
            preview = textwrap.shorten(
                " ".join(row["transcript"].split()), width=360, placeholder=" …"
            )
            draw.multiline_text(
                (40, top + 38),
                "\n".join(textwrap.wrap(preview, width=64)),
                fill="black",
                font=font,
                spacing=4,
            )
            if row["screenshots"]:
                frame = images[row["screenshots"][0]]
                with Image.open(root / frame["path"]) as image:
                    image.thumbnail((340, 138))
                    page.paste(image.convert("RGB"), (720, top + 38))
                draw.text(
                    (720, top + 182), stamp(frame["timestamp"]), fill="black", font=font
                )
        pages.append(page)
    pages[0].save(root / "EVIDENCE_REVIEW.pdf", save_all=True, append_images=pages[1:])
