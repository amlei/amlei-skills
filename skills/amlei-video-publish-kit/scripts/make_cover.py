#!/usr/bin/env python3
"""Extract candidate frames and render a readable long-video cover.

Subcommands:
  frames  Extract stills from a video and optionally build a contact sheet.
  cover   Render one selected still into a 1920x1080 cover.

Dependencies: ffmpeg/ffprobe for `frames`; Pillow for image work.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import colorsys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Pillow is required. Install with: python3 -m pip install -r requirements.txt") from exc


FONT_CANDIDATES = [
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
    ("/System/Library/Fonts/STHeiti Medium.ttc", 1),
    ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", 0),
    ("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc", 0),
    ("C:/Windows/Fonts/msyhbd.ttc", 0),
    ("C:/Windows/Fonts/msyh.ttc", 0),
    ("C:/Windows/Fonts/simhei.ttf", 0),
]


def run(command: list[str]) -> None:
    proc = subprocess.run(command, text=True, capture_output=True)
    if proc.returncode != 0:
        message = proc.stderr.strip() or proc.stdout.strip() or "command failed"
        raise SystemExit(f"command failed: {' '.join(command)}\n{message}")


def probe_duration(video: Path) -> float:
    command = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "json", str(video),
    ]
    proc = subprocess.run(command, text=True, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(f"ffprobe failed for {video}: {proc.stderr.strip()}")
    try:
        data = json.loads(proc.stdout)
        return float(data["format"]["duration"])
    except (ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"could not read duration from {video}") from exc


def timestamp_name(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours:02d}-{minutes:02d}-{secs:06.3f}".replace(".", "-")


def extract_frame(video: Path, seconds: float, output: Path, quality: int = 2) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0, seconds):.3f}", "-i", str(video),
        "-frames:v", "1", "-q:v", str(quality), str(output),
    ])
    if not output.exists():
        raise SystemExit(f"ffmpeg did not create {output}")
    return output


def load_font(path: str | None, size: int, index: int | None) -> ImageFont.FreeTypeFont:
    candidates: list[tuple[str, int]] = []
    if path:
        actual_index = 0 if index is None else index
        candidates.append((path, actual_index))
    env_font = os.environ.get("AMEI_COVER_FONT")
    if env_font:
        env_index = int(os.environ.get("AMEI_COVER_FONT_INDEX", "0"))
        candidates.append((env_font, env_index))
    candidates.extend(FONT_CANDIDATES)
    for candidate_path, candidate_index in candidates:
        try:
            return ImageFont.truetype(candidate_path, size, index=candidate_index)
        except Exception:
            continue
    raise SystemExit("No usable CJK font found. Pass --font and --font-index.")


def text_tokens(text: str, protected: str = "") -> list[str]:
    """Split CJK/latin text while keeping the highlighted phrase together."""
    if protected and protected in text:
        pieces = text.split(protected)
        tokens: list[str] = []
        for index, piece in enumerate(pieces):
            tokens.extend(generic_tokens(piece))
            if index < len(pieces) - 1:
                tokens.append(protected)
        return [token for token in tokens if token]
    return generic_tokens(text)


def generic_tokens(text: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9]+(?:[-_.'][A-Za-z0-9]+)*|\s+|.", text)
    return [token for token in tokens if token]


def wrap_tokens(tokens: list[str], font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for token in tokens:
        if token.isspace():
            # Keep a single spacing token if it still fits.
            if current and font.getlength(current + token) <= max_width:
                current += token
            elif current:
                lines.append(current.rstrip())
                current = ""
            continue
        candidate = current + token
        if not current or font.getlength(candidate) <= max_width:
            current = candidate
        else:
            if current.strip():
                lines.append(current.rstrip())
            current = token.lstrip()
    if current.strip():
        lines.append(current.rstrip())
    return lines or [""]


def cover_crop(image: Image.Image, width: int, height: int) -> Image.Image:
    source_ratio = image.width / image.height
    target_ratio = width / height
    if source_ratio > target_ratio:
        new_height = height
        new_width = round(height * source_ratio)
    else:
        new_width = width
        new_height = round(width / source_ratio)
    resized = image.resize((new_width, new_height), Image.LANCZOS)
    left = (new_width - width) // 2
    top = (new_height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def add_gradient(image: Image.Image, layout: str) -> Image.Image:
    """Return RGB copy with a darkening mask behind the text zone."""
    width, height = image.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    if layout == "left":
        gradient_width = int(width * 0.48)
        for x in range(gradient_width):
            alpha = int(220 * (1 - x / gradient_width) ** 1.15)
            draw.line([(x, 0), (x, height)], fill=alpha)
    else:
        top = int(height * (0.38 if layout == "bottom" else 0.08))
        for y in range(top, height):
            fraction = (y - top) / max(1, height - top)
            alpha = int(235 * min(1.0, fraction ** 1.08))
            draw.line([(0, y), (width, y)], fill=alpha)
    dark = Image.new("RGB", (width, height), (5, 10, 9))
    return Image.composite(dark, image.convert("RGB"), mask)


def parse_safe_area(value: str) -> float | None:
    """Return a safe-area ratio, or None when preserving the subject matters more."""
    if value.strip().lower() in {"none", "off", "disabled", "0"}:
        return None
    return parse_ratio(value)


def parse_ratio(value: str) -> float:
    """Accept `4:3`, `1.333`, or `1.3333`."""
    if ":" in value:
        left, right = value.split(":", 1)
        width_value, height_value = float(left), float(right)
        if width_value <= 0 or height_value <= 0:
            raise SystemExit(f"invalid safe area ratio: {value}")
        return width_value / height_value
    ratio = float(value)
    if ratio <= 0:
        raise SystemExit(f"invalid safe area ratio: {value}")
    return ratio


def safe_rect(width: int, height: int, ratio: float | None, padding_ratio: float = 0.035) -> tuple[int, int, int, int]:
    """Return an optional padded safe area used for text placement."""
    if ratio is None:
        # Subject-first fallback: only a practical margin, not a forced 4:3 box.
        margin_x = int(width * 0.05)
        margin_y = int(height * 0.07)
        return margin_x, margin_y, width - margin_x, height - margin_y
    canvas_ratio = width / height
    if canvas_ratio > ratio:
        safe_width = round(height * ratio)
        safe_height = height
    else:
        safe_width = width
        safe_height = round(width / ratio)
    left = (width - safe_width) // 2
    top = (height - safe_height) // 2
    padding = int(min(safe_width, safe_height) * padding_ratio)
    return left + padding, top + padding, left + safe_width - padding, top + safe_height - padding


def rendered_line_width(line: str, font: ImageFont.FreeTypeFont, highlight: str, size: int) -> float:
    width = font.getlength(line)
    if highlight and highlight in line:
        # Account for both horizontal pads around the highlighted block.
        width += 2 * max(8, int(size * 0.07))
    return width


def render_cover(args: argparse.Namespace) -> Path:
    frame = Path(args.frame)
    if not frame.exists():
        raise SystemExit(f"frame not found: {frame}")
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)

    image = Image.open(frame).convert("RGB")
    image = cover_crop(image, args.width, args.height)
    image = add_gradient(image, args.layout)

    safe_ratio = parse_safe_area(args.safe_area)
    safe_left, safe_top, safe_right, safe_bottom = safe_rect(
        args.width, args.height, safe_ratio
    )
    font = load_font(args.font, args.font_size, args.font_index)
    eyebrow_size = max(24, int(args.font_size * 0.25))
    eyebrow_font = load_font(args.font, eyebrow_size, args.font_index)
    safe_width = safe_right - safe_left
    safe_height = safe_bottom - safe_top
    margin = int(min(safe_width, safe_height) * 0.05)
    max_text_width = safe_width
    if args.layout == "left":
        max_text_width = int(safe_width * 0.82)

    # Shrink text until wrapped lines, including highlight padding, fit the
    # selected text zone. If no safe area is requested, preserve the subject
    # instead of forcing text into a central 4:3 box.
    for size in range(args.font_size, 31, -4):
        font = load_font(args.font, size, args.font_index)
        tokens = text_tokens(args.text, args.highlight)
        lines = wrap_tokens(tokens, font, max_text_width)
        line_height = int(size * 1.17)
        total_height = line_height * len(lines)
        if all(rendered_line_width(line, font, args.highlight, size) <= max_text_width for line in lines):
            if total_height <= min(safe_height * 0.62, args.height * 0.62):
                break

    text = args.text.replace("\\n", "\n")
    tokens = text_tokens(text, args.highlight)
    lines = wrap_tokens(tokens, font, max_text_width)
    line_height = int(size * 1.17)
    block_height = line_height * len(lines)

    eyebrow_height = 0
    x0 = safe_left
    if args.eyebrow:
        bbox = eyebrow_font.getbbox(args.eyebrow)
        eyebrow_height = bbox[3] - bbox[1] + int(args.font_size * 0.12) + int(args.font_size * 0.16)

    if args.layout == "top":
        y = safe_top + margin
    elif args.layout == "bottom":
        y = safe_bottom - margin - block_height - eyebrow_height - int(safe_height * 0.02)
    else:
        y = safe_top + (safe_height - block_height - eyebrow_height) // 2
    y = max(safe_top + margin, min(y, safe_bottom - margin - block_height))

    draw = ImageDraw.Draw(image)
    if args.show_safe_area and safe_ratio is not None:
        boundary_width = round(args.height * safe_ratio)
        boundary_left = (args.width - boundary_width) // 2
        draw.rectangle(
            (boundary_left, 0, boundary_left + boundary_width, args.height),
            outline=(255, 0, 0),
            width=4,
        )

    if args.eyebrow:
        while eyebrow_size > 24 and eyebrow_font.getlength(args.eyebrow) + int(args.font_size * 0.20) > safe_width:
            eyebrow_size -= 2
            eyebrow_font = load_font(args.font, eyebrow_size, args.font_index)
        bbox = eyebrow_font.getbbox(args.eyebrow)
        text_height = bbox[3] - bbox[1]
        pad_x = int(eyebrow_size * 0.10)
        pad_y = int(eyebrow_size * 0.06)
        badge_height = text_height + pad_y * 2
        badge_width = min(
            safe_width,
            eyebrow_font.getlength(args.eyebrow) + pad_x * 2,
        )
        draw.rounded_rectangle(
            (x0, y, x0 + badge_width, y + badge_height),
            radius=int(badge_height * 0.22),
            fill=args.eyebrow_bg,
        )
        draw.text(
            (x0 + pad_x, y + pad_y - bbox[1]),
            args.eyebrow,
            font=eyebrow_font,
            fill=args.eyebrow_color,
        )
        y += badge_height + int(args.font_size * 0.18)

    if args.bar:
        bar_height = block_height - int(size * 0.10)
        draw.rounded_rectangle(
            (x0, y, x0 + int(size * 0.07), y + bar_height),
            radius=int(size * 0.035),
            fill=args.accent,
        )
        x = x0 + int(size * 0.16)
        max_text_width -= int(size * 0.16)
    else:
        x = x0

    cursor_y = y
    for line in lines:
        cursor_x = x
        remaining = line
        while remaining:
            if args.highlight and remaining.startswith(args.highlight):
                bbox = font.getbbox(args.highlight)
                highlight_width = font.getlength(args.highlight)
                highlight_height = bbox[3] - bbox[1]
                pad_x = max(8, int(size * 0.07))
                pad_y = max(8, int(size * 0.08))
                draw.rounded_rectangle(
                    (
                        cursor_x,
                        cursor_y + bbox[1] - pad_y,
                        cursor_x + highlight_width + pad_x * 2,
                        cursor_y + bbox[3] + pad_y,
                    ),
                    radius=int(size * 0.11),
                    fill=args.accent,
                )
                draw.text(
                    (cursor_x + pad_x, cursor_y - bbox[1]),
                    args.highlight,
                    font=font,
                    fill=args.highlight_color,
                    stroke_width=max(1, size // 100),
                    stroke_fill=(0, 0, 0),
                )
                cursor_x += highlight_width + pad_x * 2
                remaining = remaining[len(args.highlight):]
                continue
            # Take text up to the next highlighted phrase, or all remaining text.
            end = len(remaining)
            if args.highlight and args.highlight in remaining:
                end = remaining.index(args.highlight)
            normal = remaining[:end] if end else remaining
            if normal:
                draw.text(
                    (cursor_x, cursor_y),
                    normal,
                    font=font,
                    fill=args.text_color,
                    stroke_width=max(3, size // 32),
                    stroke_fill=(0, 0, 0),
                )
                cursor_x += font.getlength(normal)
                remaining = remaining[len(normal):]
            if not remaining and not normal:
                break
        cursor_y += line_height

    output.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(output, quality=args.quality, subsampling=1)
    return output


def make_contact_sheet(paths: list[Path], output: Path, thumb_width: int = 640) -> Path:
    if not paths:
        raise SystemExit("no frames supplied")
    thumbs = []
    for path in paths:
        image = Image.open(path).convert("RGB")
        ratio = image.height / image.width
        thumbs.append(image.resize((thumb_width, round(thumb_width * ratio)), Image.LANCZOS))
    columns = min(4, max(1, math.ceil(math.sqrt(len(thumbs)))))
    rows = math.ceil(len(thumbs) / columns)
    thumb_height = thumbs[0].height
    margin = 16
    width = columns * thumb_width + (columns + 1) * margin
    height = rows * thumb_height + (rows + 1) * margin
    sheet = Image.new("RGB", (width, height), "white")
    for index, thumb in enumerate(thumbs):
        row, column = divmod(index, columns)
        x = margin + column * (thumb_width + margin)
        y = margin + row * (thumb_height + margin)
        sheet.paste(thumb, (x, y))
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=92)
    return output


def command_frames(args: argparse.Namespace) -> None:
    video = Path(args.video)
    if not video.exists():
        raise SystemExit(f"video not found: {video}")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.timestamps:
        timestamps = [item.strip() for item in args.timestamps.split(",") if item.strip()]
    else:
        duration = probe_duration(video)
        fractions = [0.03, 0.15, 0.30, 0.45, 0.60, 0.75, 0.88]
        timestamps = [f"{max(0.2, duration * fraction):.3f}" for fraction in fractions]

    paths: list[Path] = []
    for value in timestamps:
        seconds = value
        if ":" in value:
            parts = [float(part) for part in value.split(":")]
            while len(parts) < 3:
                parts.insert(0, 0.0)
            seconds = str(parts[0] * 3600 + parts[1] * 60 + parts[2])
        output = out_dir / f"frame_{timestamp_name(float(seconds))}.jpg"
        extract_frame(video, float(seconds), output, quality=args.quality)
        paths.append(output)
        print(output)

    if args.contact_sheet:
        print(make_contact_sheet(paths, out_dir / "contact-sheet.jpg", args.thumb_width))


def command_sheet(args: argparse.Namespace) -> None:
    directory = Path(args.frames_dir)
    paths = sorted(
        path for path in directory.iterdir()
        if path.suffix.lower() in {".jpg", ".jpeg", ".png"} and path.name != Path(args.out).name
    )
    if args.limit:
        paths = paths[: args.limit]
    print(make_contact_sheet(paths, Path(args.out), args.thumb_width))


def command_cover(args: argparse.Namespace) -> None:
    frame = Path(args.frame) if args.frame else None
    if frame is None:
        if not args.video or args.at is None:
            raise SystemExit("cover requires --frame, or both --video and --at")
        video = Path(args.video)
        if not video.exists():
            raise SystemExit(f"video not found: {video}")
        seconds = args.at
        if ":" in str(seconds):
            parts = [float(part) for part in str(seconds).split(":")]
            while len(parts) < 3:
                parts.insert(0, 0.0)
            seconds = parts[0] * 3600 + parts[1] * 60 + parts[2]
        output = Path(args.out)
        with tempfile.TemporaryDirectory(prefix="cover-frame-") as temp_dir:
            frame = extract_frame(video, float(seconds), Path(temp_dir) / "selected.jpg", args.quality)
            result = render_cover_with_frame(args, frame)
        print(result)
        return
    if not frame.exists():
        raise SystemExit(f"frame not found: {frame}")
    print(render_cover_with_frame(args, frame))


def render_cover_with_frame(args: argparse.Namespace, frame: Path) -> Path:
    # Keep render_cover's interface simple while supporting extraction from video.
    args.frame = str(frame)
    return render_cover(args)


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6:
        raise SystemExit(f"invalid color: {value}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _color_luminance(rgb: tuple[int, int, int]) -> float:
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255


def _color_saturation(rgb: tuple[int, int, int]) -> float:
    hsv = colorsys.rgb_to_hsv(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255)
    return float(hsv[1])


def sample_palette(image: Image.Image, count: int = 8) -> dict:
    """Sample dominant, readable, and accent colors from the selected frame."""
    small = image.convert("RGB").resize((240, round(240 * image.height / image.width)))
    quantized = small.quantize(colors=max(3, min(12, count)))
    palette = quantized.getpalette() or []
    counts = sorted(quantized.getcolors(maxcolors=256) or [], reverse=True)
    colors: list[dict] = []
    for count_value, index in counts:
        rgb = tuple(palette[index * 3:index * 3 + 3])
        colors.append({
            "hex": _rgb_to_hex(rgb),
            "rgb": list(rgb),
            "count": count_value,
            "luminance": round(_color_luminance(rgb), 3),
            "saturation": round(_color_saturation(rgb), 3),
        })

    dominant = colors[0]
    dark = min(colors, key=lambda item: item["luminance"])
    light = max(colors, key=lambda item: item["luminance"])
    usable = [item for item in colors if 0.18 <= item["luminance"] <= 0.86 and item["saturation"] >= 0.28]
    accent = max(usable, key=lambda item: item["saturation"]) if usable else None

    dominant_rgb = tuple(dominant["rgb"])
    dominant_hue = colorsys.rgb_to_hsv(
        dominant_rgb[0] / 255, dominant_rgb[1] / 255, dominant_rgb[2] / 255
    )[0]
    complements = sorted(
        [item for item in colors if item is not accent],
        key=lambda item: abs(
            (colorsys.rgb_to_hsv(item["rgb"][0] / 255, item["rgb"][1] / 255, item["rgb"][2] / 255)[0] - dominant_hue + 0.5) % 1 - 0.5
        ),
        reverse=True,
    )
    complementary = complements[0] if complements else (accent or light)
    generated_accent_rgb = tuple(round(value * 255) for value in colorsys.hsv_to_rgb(
        (dominant_hue + 0.5) % 1,
        0.72,
        0.86,
    ))
    generated_accent = {
        "hex": _rgb_to_hex(generated_accent_rgb),
        "rgb": list(generated_accent_rgb),
        "count": 0,
        "luminance": round(_color_luminance(generated_accent_rgb), 3),
        "saturation": round(_color_saturation(generated_accent_rgb), 3),
        "generated": True,
    }
    if accent is None:
        accent = generated_accent

    return {
        "colors": colors,
        "dominant": dominant,
        "darkest": dark,
        "lightest": light,
        "accent": accent,
        "generated_accent": generated_accent,
        "complementary": complementary,
        "suggestions": {
            "text_on_dark": "#FFFFFF" if dark["luminance"] < 0.35 else "#0A0A0A",
            "highlight": accent["hex"],
            "highlight_text": "#0A0A0A" if accent["luminance"] > 0.55 else "#FFFFFF",
            "secondary_accent": complementary["hex"],
        },
    }


def _element_font(element: dict, default_font: str | None, default_font_index: int | None) -> ImageFont.FreeTypeFont:
    return load_font(
        element.get("font", default_font),
        int(element.get("size", 120)),
        element.get("font_index", default_font_index),
    )


def _draw_tracked_text(
    draw: ImageDraw.Draw,
    text: str,
    x: float,
    y: float,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    tracking: int = 0,
    stroke_width: int = 0,
    stroke_fill: tuple[int, int, int, int] | None = None,
) -> None:
    cursor = x
    for char in text:
        draw.text(
            (cursor, y),
            char,
            font=font,
            fill=fill,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill,
        )
        cursor += font.getlength(char) + tracking


def _text_metrics(
    text: str,
    font: ImageFont.FreeTypeFont,
    tracking: int = 0,
    line_height_ratio: float = 1.15,
) -> tuple[float, float, float, float]:
    lines = text.split("\n")
    widths = []
    for line in lines:
        width = sum(font.getlength(char) + tracking for char in line)
        widths.append(max(0.0, width - (tracking if line else 0)))
    ascent, descent = font.getmetrics()
    line_height = (ascent + descent) * line_height_ratio
    return max(widths), line_height * len(lines), ascent, descent, line_height


def _render_text_element(
    image: Image.Image,
    element: dict,
    default_font: str | None,
    default_font_index: int | None,
) -> None:
    text = str(element.get("text", ""))
    if not text:
        return
    size = int(element.get("size", 120))
    font = _element_font(element, default_font, default_font_index)
    tracking = int(element.get("tracking", 0))
    line_height_ratio = float(element.get("line_height_ratio", 1.15))
    color = tuple(_hex_to_rgb(element.get("color", "#FFFFFF"))) + (255,)
    stroke_width = int(element.get("stroke_width", 0))
    stroke_color = element.get("stroke_color")
    stroke_fill = tuple(_hex_to_rgb(stroke_color)) + (255,) if stroke_color else None

    text_width, text_height, ascent, descent, line_height = _text_metrics(
        text, font, tracking, line_height_ratio
    )
    margin = max(24, size // 2)
    if element.get("highlight"):
        highlight = element["highlight"]
        padding = highlight.get("padding", [round(size * 0.14), round(size * 0.10)])
        if isinstance(padding, int):
            padding = [padding, padding]
        pad_x, pad_y = padding
        margin = max(margin, pad_x + abs(int(element.get("shadow_offset_x", 0))) + size // 4)
    layer = Image.new("RGBA", (round(text_width + margin * 2), round(text_height + margin * 2)), (0, 0, 0, 0))
    layer_draw = ImageDraw.Draw(layer)
    origin_x, origin_y = margin, margin + (line_height - ascent - descent) // 2

    if element.get("highlight"):
        highlight = element["highlight"]
        padding = highlight.get("padding", [round(size * 0.14), round(size * 0.10)])
        if isinstance(padding, int):
            padding = [padding, padding]
        pad_x, pad_y = padding
        layer_draw.rounded_rectangle(
            (
                origin_x - pad_x,
                origin_y - pad_y,
                origin_x + text_width + pad_x,
                origin_y + ascent + descent + pad_y,
            ),
            radius=int(highlight.get("radius", size * 0.10)),
            fill=tuple(_hex_to_rgb(highlight.get("color", "#FFD400"))) + (255,),
        )

    alpha = max(0, min(255, int(float(element.get("opacity", 1)) * 255)))
    fill = tuple(color[:3]) + (alpha,)
    cursor_y = origin_y
    for line_index, line in enumerate(text.split("\n")):
        cursor_x = origin_x
        if tracking:
            _draw_tracked_text(
                layer_draw,
                line,
                cursor_x,
                cursor_y,
                font,
                fill,
                tracking,
                stroke_width,
                stroke_fill,
            )
        else:
            layer_draw.text(
                (cursor_x, cursor_y),
                line,
                font=font,
                fill=fill,
                stroke_width=stroke_width,
                stroke_fill=stroke_fill,
            )
        cursor_y += line_height

    rotation = float(element.get("rotation", 0))
    if rotation:
        layer = layer.rotate(rotation, expand=True, resample=Image.Resampling.BICUBIC)
        image.alpha_composite(layer, (round(element["x"] - layer.width / 2), round(element["y"] - layer.height / 2)))
    else:
        image.alpha_composite(layer, (round(element["x"]), round(element["y"])))


def render_design(spec: dict) -> Path:
    """Render an agent-authored, object-level cover design."""
    frame = Path(spec.get("frame", ""))
    if not frame.exists():
        raise SystemExit(f"frame not found: {frame}")
    output = Path(spec["output"])
    output.parent.mkdir(parents=True, exist_ok=True)
    width = int(spec.get("width", 1920))
    height = int(spec.get("height", 1080))
    default_font = spec.get("font")
    default_font_index = spec.get("font_index")

    image = cover_crop(Image.open(frame).convert("RGB"), width, height)
    background = spec.get("background", {})
    if background and background.get("type") != "none":
        image = add_gradient(image, background.get("direction", "left"))

    canvas = image.convert("RGBA")
    for element in spec.get("elements", []):
        kind = element.get("type", "text")
        if kind == "text" or kind == "char":
            _render_text_element(canvas, element, default_font, default_font_index)
        elif kind == "rect":
            draw = ImageDraw.Draw(canvas)
            box = element["box"]
            draw.rounded_rectangle(
                box,
                radius=int(element.get("radius", 0)),
                fill=tuple(_hex_to_rgb(element.get("color", "#000000"))) + (int(element.get("opacity", 1) * 255),),
            )
        else:
            raise SystemExit(f"unknown element type: {kind}")

    canvas.convert("RGB").save(output, quality=int(spec.get("quality", 95)), subsampling=1)
    return output


def command_palette(args: argparse.Namespace) -> None:
    frame = Path(args.frame)
    if not frame.exists():
        raise SystemExit(f"frame not found: {frame}")
    result = sample_palette(Image.open(frame), args.count)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def command_design(args: argparse.Namespace) -> None:
    design_path = Path(args.design)
    if not design_path.exists():
        raise SystemExit(f"design not found: {design_path}")
    try:
        spec = json.loads(design_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid design JSON: {exc}") from exc
    print(render_design(spec))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract frames and make long-video covers.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    frames = subparsers.add_parser("frames", help="extract candidate frames")
    frames.add_argument("--video", required=True)
    frames.add_argument("--out-dir", required=True)
    frames.add_argument("--timestamps", help="comma-separated seconds or HH:MM:SS values")
    frames.add_argument("--contact-sheet", action="store_true")
    frames.add_argument("--thumb-width", type=int, default=640)
    frames.add_argument("--quality", type=int, default=2)
    frames.set_defaults(func=command_frames)

    sheet = subparsers.add_parser("sheet", help="build a contact sheet from existing frames")
    sheet.add_argument("--frames-dir", required=True)
    sheet.add_argument("--out", required=True)
    sheet.add_argument("--limit", type=int)
    sheet.add_argument("--thumb-width", type=int, default=640)
    sheet.set_defaults(func=command_sheet)

    palette = subparsers.add_parser("palette", help="sample colors and suggest an accent from a frame")
    palette.add_argument("--frame", required=True)
    palette.add_argument("--count", type=int, default=8)
    palette.set_defaults(func=command_palette)

    design = subparsers.add_parser("design", help="render a flexible object/character-level cover from JSON")
    design.add_argument("--design", required=True, help="cover design JSON file")
    design.set_defaults(func=command_design)

    cover = subparsers.add_parser("cover", help="render a simple fallback cover from a frame or video timestamp")
    cover.add_argument("--frame", help="selected frame image")
    cover.add_argument("--video", help="video to extract from when --frame is absent")
    cover.add_argument("--at", help="seconds or HH:MM:SS when using --video")
    cover.add_argument("--text", required=True, help="cover phrase; use \\\\n for an explicit line break")
    cover.add_argument("--highlight", default="", help="phrase to emphasize with an accent block")
    cover.add_argument("--eyebrow", default="", help="small contextual label")
    cover.add_argument("--out", required=True)
    cover.add_argument("--width", type=int, default=1920)
    cover.add_argument("--height", type=int, default=1080)
    cover.add_argument("--layout", choices=["left", "bottom", "top"], default="bottom")
    cover.add_argument("--font-size", type=int, default=205)
    cover.add_argument("--font", help="font file path")
    cover.add_argument("--font-index", type=int)
    cover.add_argument("--accent", default="#FFD400")
    cover.add_argument("--text-color", default="#FFFFFF")
    cover.add_argument("--highlight-color", default="#0A0A0A")
    cover.add_argument("--eyebrow-bg", default="#FFD400")
    cover.add_argument("--eyebrow-color", default="#0A0A0A")
    cover.add_argument("--quality", type=int, default=95)
    cover.add_argument("--safe-area", default="none", help="optional text safe area, e.g. 4:3; default none preserves the subject")
    cover.add_argument("--show-safe-area", action="store_true", help="draw the safe-area boundary for checking")
    cover.add_argument("--bar", action="store_true", help="draw an accent bar beside the text")
    cover.set_defaults(func=command_cover)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
