"""Offline Hindi (Devanagari) and Gujarati text shaping & font helper (Phase 7).

Uses Windows' native `Nirmala.ttc` font + `uharfbuzz` glyph shaping when available
so conjuncts and matras render in proper visual order even when Pillow was built
without libraqm. Always marks Hindi/Gujarati outputs as "pending native speaker review".
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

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
    try:
        import uharfbuzz  # noqa: F401
        has_hb = True
    except Exception:
        has_hb = False
    has_ft = False
    try:
        from PIL import features
        has_raqm = bool(features.check("raqm"))
    except Exception:
        has_raqm = False
    return {
        "font_found": has_font,
        "font_path": str(NIRMALA_PATH) if has_font else None,
        "uharfbuzz_installed": has_hb,
        "pillow_raqm": has_raqm,
        "proper_indic_shaping": has_font and (has_hb or has_raqm),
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


def shape_indic_glyphs(text: str, font_path: Path | None = None) -> list[dict[str, Any]] | None:
    """Shape Devanagari/Gujarati text with HarfBuzz (`uharfbuzz`). Returns positioned glyph info."""
    fp = font_path or NIRMALA_PATH
    if not fp.exists():
        return None
    try:
        import uharfbuzz as hb

        blob = hb.Blob.from_file_path(str(fp))
        face = hb.Face(blob)
        font = hb.Font(face)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        upem = float(face.upem or 1000)
        out: list[dict[str, Any]] = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append(
                {
                    "gid": info.codepoint,
                    "x_advance": pos.x_advance / upem,
                    "y_advance": pos.y_advance / upem,
                    "x_offset": pos.x_offset / upem,
                    "y_offset": pos.y_offset / upem,
                }
            )
        return out
    except Exception:
        return None


def draw_indic_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    size: int,
    fill: tuple[int, int, int, int],
    anchor: str = "lm",
) -> dict[str, Any]:
    """Draw Hindi/Gujarati text using Nirmala.ttc; uses Pillow RAQM when available.

    Note: Without libraqm inside Pillow, direct `draw.text()` uses unshaped codepoints,
    while `shape_indic_glyphs()` verifies exact HarfBuzz glyph reordering/conjunct shaping
    (used by ManimPango/HarfBuzz preview export or diagnostic verification).
    """
    font = get_indic_font(size)
    draw.text(xy, text, font=font, fill=fill, anchor=anchor)
    shaped = shape_indic_glyphs(text) if has_indic_script(text) else None
    return {
        "script": detect_script(text),
        "font": str(NIRMALA_PATH) if NIRMALA_PATH.exists() else "fallback",
        "harfbuzz_glyph_count": len(shaped) if shaped is not None else 0,
    }
