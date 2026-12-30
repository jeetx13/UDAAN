"""Offline Hindi (Devanagari) and Gujarati text shaping & rasterization (Phase 7).

Uses Windows' native `Nirmala.ttc` font + `uharfbuzz.RasterDraw` so Devanagari
and Gujarati conjuncts, matras, and ligatures render in TRUE shaped visual order
even though Pillow on Windows ships without libraqm.

Always marks Hindi/Gujarati outputs as "pending native speaker review".
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

NIRMALA_PATH = Path(r"C:\Windows\Fonts\Nirmala.ttc")

SUPPORTED_LANGUAGES: dict[str, dict[str, Any]] = {
    "en": {
        "code": "en",
        "label": "English",
        "native_label": "English",
        "review_label": None,
        "tts_engines": ["kokoro", "piper", "sapi5"],
    },
    "hi": {
        "code": "hi",
        "label": "Hindi",
        "native_label": "हिन्दी",
        "review_label": "pending native speaker review",
        "tts_engines": ["piper_hi", "sapi5_hi"],
    },
    "gu": {
        "code": "gu",
        "label": "Gujarati",
        "native_label": "ગુજરાતી",
        "review_label": "pending native speaker review",
        "tts_engines": ["sapi5_gu", "none_honest"],
    },
}

_HB_CACHE: dict[str, Any] = {}


def has_indic_script(text: str) -> bool:
    for ch in text:
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F or 0x0A80 <= cp <= 0x0AFF:
            return True
    return False


def detect_script(text: str) -> str:
    for ch in text:
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:
            return "deva"
        if 0x0A80 <= cp <= 0x0AFF:
            return "gujr"
    return "latn"


def shaping_status() -> dict[str, Any]:
    has_font = NIRMALA_PATH.exists()
    has_hb = False
    has_raster = False
    try:
        import uharfbuzz as hb
        has_hb = True
        has_raster = hasattr(hb, "RasterDraw")
    except Exception:
        has_hb = False
    try:
        from PIL import features
        has_raqm = bool(features.check("raqm"))
    except Exception:
        has_raqm = False
    return {
        "font_found": has_font,
        "font_path": str(NIRMALA_PATH) if has_font else None,
        "uharfbuzz_installed": has_hb,
        "harfbuzz_raster": has_raster,
        "pillow_raqm": has_raqm,
        "proper_indic_shaping": has_font and ((has_hb and has_raster) or has_raqm),
    }


def get_indic_font(size: int) -> ImageFont.FreeTypeFont:
    if NIRMALA_PATH.exists():
        try:
            return ImageFont.truetype(str(NIRMALA_PATH), size)
        except OSError:
            pass
    for fallback in ("mangal.ttf", "shruti.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(fallback, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _get_hb_face_font(font_path: Path, face_index: int = 0) -> tuple[Any, Any]:
    import uharfbuzz as hb

    key = f"{font_path}:{face_index}"
    if key not in _HB_CACHE:
        blob = hb.Blob.from_file_path(str(font_path))
        face = hb.Face(blob, face_index)
        font = hb.Font(face)
        _HB_CACHE[key] = (face, font)
    return _HB_CACHE[key]


def shape_indic_glyphs(text: str, font_path: Path | None = None) -> list[dict[str, Any]] | None:
    """Shape Devanagari/Gujarati text with HarfBuzz (`uharfbuzz`). Returns positioned glyph info."""
    fp = font_path or NIRMALA_PATH
    if not fp.exists():
        return None
    try:
        import uharfbuzz as hb

        face, font = _get_hb_face_font(fp, 0)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        upem = float(face.upem or 1000)
        return [
            {
                "gid": info.codepoint,
                "x_advance": pos.x_advance / upem,
                "y_advance": pos.y_advance / upem,
                "x_offset": pos.x_offset / upem,
                "y_offset": pos.y_offset / upem,
            }
            for info, pos in zip(buf.glyph_infos, buf.glyph_positions)
        ]
    except Exception:
        return None


def render_shaped_text_rgba(
    text: str,
    size: int,
    fill: tuple[int, int, int, int],
    font_path: Path | None = None,
) -> Image.Image | None:
    """Rasterize TRUE HarfBuzz-shaped text (proper Hindi & Gujarati conjuncts/matras) into RGBA image."""
    fp = font_path or NIRMALA_PATH
    if not fp.exists() or not text:
        return None
    try:
        import uharfbuzz as hb

        face, font = _get_hb_face_font(fp, 0)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)

        upem = float(face.upem or 1000)
        scale = float(size) / upem
        rdraw = hb.RasterDraw()

        # Accumulate all shaped glyphs with flipped Y (font Y-up -> image Y-down)
        pen_x = 0.0
        pen_y = 0.0
        drawn = 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            gx = pen_x + pos.x_offset * scale
            gy = pen_y - pos.y_offset * scale
            rdraw.transform = (scale, 0.0, 0.0, -scale, gx, gy)
            if rdraw.draw_glyph_or_fail(font, info.codepoint):
                drawn += 1
            pen_x += pos.x_advance * scale
            pen_y -= pos.y_advance * scale

        if drawn == 0:
            return None
        rimg = rdraw.render()
        if rimg is None or rimg.extents is None:
            return None

        # Extract A8 alpha bitmap from RasterImage.buffer and colorize with `fill`
        raw_buf = rimg.buffer
        h = int(rimg.extents.height)
        w = int(rimg.extents.width)
        stride = int(rimg.extents.stride)
        if w <= 0 or h <= 0:
            return None
        arr = np.frombuffer(raw_buf, dtype=np.uint8)
        rows = arr.reshape((h, stride))[:, :w]
        rgba_arr = np.zeros((h, w, 4), dtype=np.uint8)
        rgba_arr[..., 0] = fill[0]
        rgba_arr[..., 1] = fill[1]
        rgba_arr[..., 2] = fill[2]
        rgba_arr[..., 3] = (rows.astype(np.float32) * (fill[3] / 255.0)).astype(np.uint8)
        return Image.fromarray(rgba_arr, mode="RGBA")
    except Exception:
        return None


def draw_indic_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    size: int,
    fill: tuple[int, int, int, int],
    anchor: str = "lm",
    target_image: Image.Image | None = None,
) -> dict[str, Any]:
    """Draw Hindi/Gujarati text with TRUE HarfBuzz RasterDraw shaping when `target_image` is provided."""
    shaped = shape_indic_glyphs(text) if has_indic_script(text) else None
    if target_image is not None and has_indic_script(text):
        glyph_img = render_shaped_text_rgba(text, size, fill)
        if glyph_img is not None:
            tx, ty = int(xy[0]), int(xy[1])
            if "m" in anchor[1:]:
                ty -= glyph_img.height // 2
            elif "b" in anchor[1:]:
                ty -= glyph_img.height
            if anchor[0] == "m":
                tx -= glyph_img.width // 2
            elif anchor[0] == "r":
                tx -= glyph_img.width
            target_image.alpha_composite(glyph_img, (tx, ty))
            return {
                "script": detect_script(text),
                "font": str(NIRMALA_PATH),
                "mode": "harfbuzz_raster",
                "harfbuzz_glyph_count": len(shaped) if shaped else 0,
            }

    # Fallback: direct Pillow draw
    font = get_indic_font(size)
    draw.text(xy, text, font=font, fill=fill, anchor=anchor)
    return {
        "script": detect_script(text),
        "font": str(NIRMALA_PATH) if NIRMALA_PATH.exists() else "fallback",
        "mode": "pillow_fallback",
        "harfbuzz_glyph_count": len(shaped) if shaped else 0,
    }
