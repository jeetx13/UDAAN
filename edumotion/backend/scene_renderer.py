"""Cinematic 2D/2.5D educational film renderer (Pillow + FFmpeg, 100% offline).

Applies charles-explainers-assets, charles-3d-explainers, and
charles-cinematic-grade principles within local CPU/6GB-VRAM constraints:
- Full-bleed film compositions (no cramped split-slide boxes).
- One clear focal subject per frame with directional key light, cool shadow
  fill, subtle organic film grain, and restrained halation on light sources.
- 17 topic-adaptive visual motifs including anatomical heart cutaway,
  solenoid/magnet electromagnetic induction, discrete vs. continuous graphs,
  live motion ODE simulation, step-by-step equation builds, CPU execution
  trace, optical prism, cell cutaway, timelines, and quiz/recap beats.
- Clean Unicode math rendering (never raw $...$ LaTeX), word-safe wrapping
  (never splits words mid-word), and natural sentence-boundary captions.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import AUDIO_DIR, BACKEND_DIR, CAPTAIN_SPARK_DIR, PREVIEWS_DIR, PYTHON_EXE, VIDEOS_DIR, WORK_DIR
from age_profiles import get_age_profile
from characters import resolve_character_pose_path
from indic_text import draw_indic_text, get_indic_font, has_indic_script
from narration_prep import clean_display_math, prepare_for_tts
from visual_schemas import validate_visual_data

WIDTH = 1280
HEIGHT = 720
FPS = 30

# Okabe-Ito-inspired colour-blind-safe accent replacements (zero red/green ambiguity)
CVD_SAFE_ACCENTS: dict[str, tuple[int, int, int]] = {
    "primary": (86, 180, 233),     # sky blue
    "secondary": (230, 159, 0),    # warm amber-orange
    "accent": (0, 158, 115),       # bluish green
    "warm": (213, 94, 0),          # vermilion
}

# Subject-specific cinema palettes (one temperature per world, restrained accents)
PALETTES: dict[str, dict[str, Any]] = {
    "physics": {
        "bg_top": (12, 16, 26),
        "bg_bot": (19, 25, 39),
        "primary": (108, 178, 224),    # tungsten-balanced steel blue
        "secondary": (158, 174, 198),  # cool slate
        "accent": (232, 168, 76),      # warm tungsten amber
        "warm": (214, 106, 78),        # copper/red coil & vector highlight
        "text": (244, 241, 234),
        "muted": (170, 169, 162),
        "panel": (18, 22, 32),
    },
    "biology": {
        "bg_top": (13, 21, 19),
        "bg_bot": (19, 32, 28),
        "primary": (110, 184, 146),    # botanical sage
        "secondary": (92, 152, 188),   # deoxygenated venous blue
        "accent": (214, 96, 84),       # oxygenated arterial crimson
        "warm": (228, 186, 104),       # sunlight / ATP gold
        "text": (244, 243, 236),
        "muted": (166, 174, 166),
        "panel": (17, 25, 23),
    },
    "mathematics": {
        "bg_top": (17, 17, 22),
        "bg_bot": (26, 25, 32),
        "primary": (223, 168, 86),     # drafting brass gold
        "secondary": (114, 174, 206),  # continuous curve cyan-slate
        "accent": (218, 114, 88),      # active term coral
        "warm": (128, 184, 142),       # verified result sage
        "text": (245, 242, 235),
        "muted": (174, 169, 160),
        "panel": (22, 22, 28),
    },
    "history": {
        "bg_top": (22, 17, 14),
        "bg_bot": (34, 26, 20),
        "primary": (222, 166, 82),     # archival amber
        "secondary": (188, 126, 84),   # terracotta
        "accent": (240, 214, 158),     # parchment highlight
        "warm": (146, 172, 138),       # olive map tint
        "text": (247, 242, 232),
        "muted": (184, 170, 152),
        "panel": (30, 24, 19),
    },
    "computer_science": {
        "bg_top": (13, 16, 22),
        "bg_bot": (20, 24, 33),
        "primary": (122, 174, 216),    # phosphor blue
        "secondary": (126, 186, 156),  # mint signal
        "accent": (232, 172, 82),      # active pointer amber
        "warm": (214, 112, 92),        # alert/branch coral
        "text": (242, 242, 238),
        "muted": (166, 169, 174),
        "panel": (18, 22, 30),
    },
    "chemistry": {
        "bg_top": (19, 15, 22),
        "bg_bot": (29, 22, 33),
        "primary": (216, 136, 154),    # warm rose glass
        "secondary": (114, 182, 198),  # titration cyan
        "accent": (232, 182, 88),      # reaction spark gold
        "warm": (126, 186, 144),       # stable bond sage
        "text": (246, 241, 240),
        "muted": (178, 168, 174),
        "panel": (25, 20, 29),
    },
    "general": {
        "bg_top": (16, 16, 15),
        "bg_bot": (24, 23, 22),
        "primary": (223, 160, 66),     # warm studio amber
        "secondary": (118, 172, 198),  # calm slate blue
        "accent": (118, 174, 138),     # sage
        "warm": (212, 116, 86),        # terracotta
        "text": (243, 240, 233),
        "muted": (176, 170, 160),
        "panel": (22, 21, 20),
    },
}

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_SPARK_CACHE: dict[tuple[str, int], Image.Image] = {}

# Dense full-frame technical shots where Captain Spark steps aside so visuals own 100% of frame
FULL_FRAME_TECHNICAL_MOTIFS = {
    "heart_pump",
    "em_induction",
    "generator_coil",
    "motion_ode",
    "discrete_vs_continuous",
    "misconception_compare",
    "code_logic",
    "card_probability",
}


def _load_character_sprite(character_id: str | None, pose: str, target_height: int = 238) -> Image.Image | None:
    """Load a plug-in character RGBA sprite (Captain Spark, Pip Lantern, or custom creator sprite)."""
    if not character_id or character_id in ("none", "plain"):
        return None
    if pose not in ("idle", "talk", "point", "point_left", "think", "excited"):
        return None
    key = (f"{character_id}:{pose}", target_height)
    if key in _SPARK_CACHE:
        return _SPARK_CACHE[key]
    p = resolve_character_pose_path(character_id, pose)
    if not p or not p.exists():
        return None
    try:
        im = Image.open(p).convert("RGBA")
        scale = target_height / float(im.height)
        resized = im.resize((max(1, int(im.width * scale)), target_height), Image.Resampling.LANCZOS)
        _SPARK_CACHE[key] = resized
        return resized
    except Exception:
        return None


def _load_captain_spark(pose: str, target_height: int = 238) -> Image.Image | None:
    return _load_character_sprite("captain_spark", pose, target_height)
_FONT_CANDIDATES = {
    "serif": ["cambria.ttc", "seguisym.ttf", "georgia.ttf"],
    "serif_bold": ["cambria.ttc", "seguisym.ttf", "georgiab.ttf"],
    "bold": ["segoeuib.ttf", "cambria.ttc", "arialbd.ttf"],
    "regular": ["segoeui.ttf", "cambria.ttc", "arial.ttf"],
    "mono": ["consolab.ttf", "consola.ttf", "segoeui.ttf"],
}


def get_font(size: int, style: str = "regular") -> ImageFont.FreeTypeFont:
    key = (style, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    for name in _FONT_CANDIDATES.get(style, _FONT_CANDIDATES["regular"]):
        try:
            f = ImageFont.truetype(name, size)
            _FONT_CACHE[key] = f
            return f
        except OSError:
            continue
    f = ImageFont.load_default(size=size)
    _FONT_CACHE[key] = f
    return f


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def rgba(rgb: tuple[int, int, int], alpha: int) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], max(0, min(255, int(alpha))))


def _blend(c1: tuple[int, int, int], c2: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    f = max(0.0, min(1.0, f))
    return (
        int(c1[0] + (c2[0] - c1[0]) * f),
        int(c1[1] + (c2[1] - c1[1]) * f),
        int(c1[2] + (c2[2] - c1[2]) * f),
    )


def _smart_trim(text: str, max_chars: int) -> str:
    t = clean_display_math(text)
    if len(t) <= max_chars:
        return t
    cut = t[: max_chars - 1].rsplit(" ", 1)[0]
    return (cut if len(cut) >= max_chars // 2 else t[: max_chars - 1]).rstrip(",;:") + "…"


def _wrap_safe(text: str, width_chars: int, max_lines: int) -> list[str]:
    clean = clean_display_math(text)
    lines = textwrap.wrap(clean, width=width_chars, break_long_words=False, break_on_hyphens=False)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _smart_trim(lines[-1], width_chars)
    return lines or [""]


def _wrap_caption_balanced(text: str, width_chars: int) -> list[str]:
    """Wrap caption into 1 or 2 visually balanced lines (avoids single-word orphans like 'heat.')."""
    clean = clean_display_math(text)
    if len(clean) <= width_chars:
        return [clean]
    words = clean.split()
    if len(words) <= 2:
        return _wrap_safe(clean, width_chars, 2)
    best_split = None
    best_diff = 10**9
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        if len(l1) <= width_chars and len(l2) <= width_chars:
            diff = abs(len(l1) - len(l2))
            if diff < best_diff:
                best_diff = diff
                best_split = [l1, l2]
    if best_split:
        return best_split
    return _wrap_safe(clean, width_chars, 2)


def _fit_text_font(draw: ImageDraw.ImageDraw, text: str, max_width: int, start_size: int, min_size: int, style: str = "bold") -> ImageFont.FreeTypeFont:
    size = start_size
    while size >= min_size:
        f = get_font(size, style)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_width:
            return f
        size -= 1
    return get_font(min_size, style)


def _split_caption_chunks(narration: str, max_chars: int = 98) -> list[str]:
    clean = clean_display_math(narration)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    chunks: list[str] = []
    for sent in sentences:
        if len(sent) <= max_chars:
            chunks.append(sent)
            continue
        clauses = [c.strip() for c in re.split(r"(?<=[,;:])\s+", sent) if c.strip()]
        buf = ""
        for cl in clauses:
            if not buf:
                buf = cl
            elif len(buf) + 1 + len(cl) <= max_chars:
                buf += " " + cl
            else:
                chunks.append(buf)
                buf = cl
        if buf:
            if len(buf) <= max_chars:
                chunks.append(buf)
            else:
                line = ""
                for w in buf.split():
                    if not line:
                        line = w
                    elif len(line) + 1 + len(w) <= max_chars:
                        line += " " + w
                    else:
                        chunks.append(line)
                        line = w
                if line:
                    chunks.append(line)
    return chunks or [clean]


def _draw_arrow(draw: ImageDraw.ImageDraw, p0: tuple[float, float], p1: tuple[float, float], color: tuple[int, int, int, int], width: int = 3, head: float = 11) -> None:
    draw.line([p0, p1], fill=color, width=width)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 1:
        return
    ux, uy = dx / length, dy / length
    lx, ly = -uy, ux
    tip = p1
    base1 = (p1[0] - ux * head + lx * (head * 0.55), p1[1] - uy * head + ly * (head * 0.55))
    base2 = (p1[0] - ux * head - lx * (head * 0.55), p1[1] - uy * head - ly * (head * 0.55))
    draw.polygon([tip, base1, base2], fill=color)


def _create_cinematic_backdrop(pal: dict[str, Any], seed: int) -> Image.Image:
    """Create directional-lit, softly textured film backdrop with subtle grain."""
    img = Image.new("RGB", (WIDTH, HEIGHT), pal["bg_top"])
    dr = ImageDraw.Draw(img)
    top, bot = pal["bg_top"], pal["bg_bot"]
    for y in range(HEIGHT):
        f = y / HEIGHT
        dr.line([(0, y), (WIDTH, y)], fill=_blend(top, bot, f))

    base = img.convert("RGBA")

    # Directional soft key light (upper-right hero wash + subtle warm horizon)
    light = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ld = ImageDraw.Draw(light)
    rng = random.Random(seed)
    kx = 860 + rng.randint(-80, 60)
    ky = 260 + rng.randint(-40, 40)
    ld.ellipse((kx - 440, ky - 360, kx + 440, ky + 360), fill=rgba(pal["primary"], 38))
    ld.ellipse((-180, -140, 520, 460), fill=rgba(pal["accent"], 18))
    ld.ellipse((240, 420, 1280, 860), fill=rgba(pal["secondary"], 16))
    light = light.filter(ImageFilter.GaussianBlur(radius=95))
    base = Image.alpha_composite(base, light)

    # Subtle architectural drafting grid (low opacity so it supports depth, never screams)
    grid = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gr = ImageDraw.Draw(grid)
    step = 64
    for x in range(0, WIDTH, step):
        gr.line([(x, 0), (x, HEIGHT)], fill=(255, 250, 240, 7))
    for y in range(0, HEIGHT, step):
        gr.line([(0, y), (WIDTH, y)], fill=(255, 250, 240, 7))
    base = Image.alpha_composite(base, grid)

    # Very fine subtle film grain (prevents gradient banding, adds analog texture)
    grain_rgb = Image.effect_noise((WIDTH // 2, HEIGHT // 2), 6.5).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    grain_rgba = Image.merge("RGBA", (grain_rgb, grain_rgb, grain_rgb, Image.new("L", (WIDTH, HEIGHT), 11)))
    base = Image.alpha_composite(base, grain_rgba)

    return base


# ---------- 17 Topic-Specific Animated Visual Scenes ----------

def _motif_heart_pump(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Shaded anatomical 4-chamber heart cutaway with animated beat and blood flow."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 16
    # Realistic double-thump cardiac cycle (lub-dub)
    cyc = (t * 1.15) % 1.0
    beat = (math.exp(-((cyc - 0.14) / 0.055) ** 2) * 1.0 + math.exp(-((cyc - 0.32) / 0.045) ** 2) * 0.55)
    sc = 1.0 + 0.045 * beat

    art_red = (208, 84, 72)      # oxygenated blood (left side of heart, viewer's right)
    ven_blue = (78, 138, 186)    # deoxygenated blood (right side of heart, viewer's left)
    muscle = (96, 48, 48)
    muscle_hi = (142, 68, 66)

    def S(dx: float, dy: float) -> tuple[float, float]:
        return (cx + dx * sc, cy + dy * sc)

    # Great vessels cleanly attached into the myocardium
    draw.rounded_rectangle((cx - 108, cy - 196, cx - 64, cy - 60), radius=16, fill=rgba(ven_blue, 225), outline=rgba((230, 238, 245), 110), width=2)  # Vena cava
    draw.rounded_rectangle((cx - 46, cy - 204, cx - 4, cy - 56), radius=16, fill=rgba(ven_blue, 205), outline=rgba((230, 238, 245), 110), width=2)    # Pulmonary artery
    draw.rounded_rectangle((cx + 10, cy - 216, cx + 62, cy - 54), radius=20, fill=rgba(art_red, 235), outline=rgba((250, 228, 220), 130), width=2)     # Aorta arch
    draw.rounded_rectangle((cx + 68, cy - 92, cx + 178, cy - 48), radius=14, fill=rgba(art_red, 220), outline=rgba((250, 228, 220), 115), width=2)    # Pulmonary veins connected to LA

    # Outer myocardium silhouette (shaded lobes + rounded apex)
    draw.ellipse((S(-156, -110)[0], S(-156, -110)[1], S(156, 152)[0], S(156, 152)[1]), fill=rgba(muscle, 245), outline=rgba(muscle_hi, 230), width=4)
    draw.polygon([S(-136, 34), S(132, 30), S(18, 174)], fill=rgba(muscle, 245))
    draw.ellipse((S(-18, 128)[0], S(-18, 128)[1], S(52, 180)[0], S(52, 180)[1]), fill=rgba(muscle, 245))
    draw.line([S(-136, 34), S(16, 174), S(132, 30)], fill=rgba(muscle_hi, 195), width=3)

    # 4 internal chambers
    draw.ellipse((S(-118, -76)[0], S(-118, -76)[1], S(-16, 4)[0], S(-16, 4)[1]), fill=rgba(ven_blue, 215), outline=rgba((240, 244, 248), 165), width=2)
    draw.ellipse((S(16, -76)[0], S(16, -76)[1], S(118, 4)[0], S(118, 4)[1]), fill=rgba(art_red, 215), outline=rgba((252, 236, 230), 165), width=2)
    draw.polygon([S(-112, 16), S(-16, 16), S(-10, 128), S(-68, 108)], fill=rgba(ven_blue, 230), outline=rgba((240, 244, 248), 175), width=2)
    draw.polygon([S(16, 16), S(112, 16), S(72, 120), S(12, 146)], fill=rgba(art_red, 235), outline=rgba((252, 236, 230), 175), width=2)

    # Animated flow dots along venous (blue) & arterial (red) paths
    for i in range(4):
        u = (t * 0.72 + i * 0.25) % 1.0
        if u < 0.45:
            p = (cx - 86, cy - 190 + (u / 0.45) * 160)
        elif u < 0.75:
            p = (cx - 72 + (u - 0.45) / 0.30 * 14, cy - 30 + (u - 0.45) / 0.30 * 96)
        else:
            p = (cx - 58 + (u - 0.75) / 0.25 * 34, cy + 66 - (u - 0.75) / 0.25 * 240)
        draw.ellipse((p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6), fill=(190, 228, 255, 245))

        if u < 0.35:
            q = (cx + 168 - (u / 0.35) * 86, cy - 70 + (u / 0.35) * 26)
        elif u < 0.68:
            q = (cx + 82 - (u - 0.35) / 0.33 * 22, cy - 44 + (u - 0.35) / 0.33 * 124)
        else:
            q = (cx + 60 - (u - 0.68) / 0.32 * 24, cy + 80 - (u - 0.68) / 0.32 * 276)
        draw.ellipse((q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6), fill=(255, 218, 206, 245))

    # Crisp anatomical callout labels on left & right margins
    callouts = [
        ((x0 + 38, cy - 125), S(-96, -135), "Vena cava (O₂-poor)", ven_blue),
        ((x0 + 38, cy - 35), S(-110, -34), "Right atrium", ven_blue),
        ((x0 + 38, cy + 65), S(-90, 62), "Right ventricle", ven_blue),
        ((x1 - 210, cy - 148), S(56, -162), "Aorta (to body)", art_red),
        ((x1 - 210, cy - 58), S(162, -70), "Pulmonary veins", art_red),
        ((x1 - 210, cy + 56), S(84, 64), "Left ventricle", art_red),
    ]
    for (lx, ly), target, label, col in callouts:
        is_left = lx < cx
        ax = lx + 168 if is_left else lx - 10
        draw.line([(ax, ly), target], fill=rgba(col, 150), width=2)
        draw.ellipse((target[0] - 4, target[1] - 4, target[0] + 4, target[1] + 4), fill=rgba(col, 255))
        draw.text((lx, ly), label, font=get_font(15, "regular"), fill=rgba(pal["text"], 238), anchor="lm")


def _motif_em_induction(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Bar magnet sliding into a copper solenoid coil driving a live galvanometer needle."""
    x0, y0, x1, y1 = box
    cy = (y0 + y1) // 2 + 12
    coil_cx = (x0 + x1) // 2 + 48
    copper = (206, 128, 72)
    copper_hi = (242, 184, 126)

    # Smooth periodic magnet motion into & out of coil
    phase = t * 1.1
    mag_dx = math.sin(phase) * 95
    velocity = math.cos(phase)  # Faraday EMF proportional to -dPhi/dt!

    # Magnetic field loops emanating from moving magnet
    mag_cx = coil_cx - 190 + mag_dx
    mag_w, mag_h = 128, 44
    for r_idx in range(3):
        rx = 92 + r_idx * 34
        ry = 48 + r_idx * 28
        draw.arc((mag_cx - rx, cy - ry, mag_cx + rx, cy + ry), -65, 65, fill=rgba(pal["primary"], 95 - r_idx * 22), width=2)
        draw.arc((mag_cx - rx, cy - ry, mag_cx + rx, cy + ry), 115, 245, fill=rgba(pal["primary"], 95 - r_idx * 22), width=2)

    # Solenoid core back half
    coil_l, coil_r = coil_cx - 88, coil_cx + 88
    draw.rounded_rectangle((coil_l - 8, cy - 66, coil_r + 8, cy + 66), radius=10, fill=rgba((28, 34, 46), 190), outline=rgba((140, 152, 170), 80), width=1)

    # Back wire turns
    turns = 8
    for i in range(turns):
        tx = coil_l + i * ((coil_r - coil_l) / (turns - 1))
        draw.arc((tx - 10, cy - 72, tx + 10, cy + 72), 90, 270, fill=rgba((136, 80, 48), 210), width=6)

    # Moving bar magnet (N red, S blue)
    draw.rectangle((mag_cx - mag_w // 2, cy - mag_h // 2, mag_cx, cy + mag_h // 2), fill=(76, 126, 184, 245), outline=(220, 232, 244, 180), width=2)
    draw.rectangle((mag_cx, cy - mag_h // 2, mag_cx + mag_w // 2, cy + mag_h // 2), fill=(198, 78, 68, 245), outline=(250, 224, 218, 180), width=2)
    draw.text((mag_cx - mag_w // 4, cy), "S", font=get_font(20, "bold"), fill=(255, 255, 255, 245), anchor="mm")
    draw.text((mag_cx + mag_w // 4, cy), "N", font=get_font(20, "bold"), fill=(255, 255, 255, 245), anchor="mm")

    # Front copper coil turns (creates genuine 2.5D wrap-around depth!)
    for i in range(turns):
        tx = coil_l + i * ((coil_r - coil_l) / (turns - 1))
        draw.arc((tx - 10, cy - 72, tx + 10, cy + 72), -90, 90, fill=rgba(copper_hi if abs(velocity) > 0.35 else copper, 240), width=7)

    # Connecting circuit wires down to galvanometer
    gx, gy = coil_cx + 18, cy + 168
    wire_col = _blend(copper, (246, 214, 118), min(1.0, abs(velocity) * 0.85))
    draw.line([(coil_l, cy + 68), (coil_l, gy), (gx - 54, gy)], fill=rgba(wire_col, 225), width=4)
    draw.line([(coil_r, cy + 68), (coil_r, gy), (gx + 54, gy)], fill=rgba(wire_col, 225), width=4)

    # Animated current electron dots moving proportionally to velocity (EMF)
    cur_offset = (t * velocity * 2.1) % 1.0
    for k in range(3):
        u = (cur_offset + k / 3.0) % 1.0
        px = coil_l + u * (gx - 54 - coil_l)
        if abs(velocity) > 0.12:
            draw.ellipse((px - 5, gy - 5, px + 5, gy + 5), fill=(255, 232, 138, 245))

    # Galvanometer dial showing live induced current deflection
    gr = 48
    draw.ellipse((gx - gr, gy - gr, gx + gr, gy + gr), fill=rgba((20, 24, 34), 245), outline=rgba(pal["muted"], 180), width=2)
    for tick in range(-4, 5):
        ang = math.radians(-90 + tick * 18)
        draw.line([(gx + (gr - 12) * math.cos(ang), gy + (gr - 12) * math.sin(ang)), (gx + (gr - 5) * math.cos(ang), gy + (gr - 5) * math.sin(ang))], fill=rgba(pal["muted"], 180), width=2)
    needle_ang = math.radians(-90 - velocity * 58)
    draw.line([(gx, gy + 8), (gx + (gr - 14) * math.cos(needle_ang), gy + (gr - 14) * math.sin(needle_ang))], fill=rgba(pal["accent"], 255), width=3)
    draw.ellipse((gx - 5, gy + 3, gx + 5, gy + 13), fill=rgba(pal["text"], 255))
    draw.text((gx, gy + 28), "CURRENT", font=get_font(10, "mono"), fill=rgba(pal["muted"], 220), anchor="mm")

    # Faraday's law annotation
    state_label = "Moving magnet → Current induced!" if abs(velocity) > 0.25 else "Magnet momentarily still → Zero current"
    draw.text((coil_cx - 40, y0 + 52), state_label, font=get_font(17, "bold"), fill=rgba(pal["accent"] if abs(velocity) > 0.25 else pal["muted"], 240), anchor="mm")
    draw.text((coil_cx - 40, y0 + 80), "ℰ = −N · dΦ/dt", font=get_font(20, "serif_bold"), fill=rgba(pal["text"], 220), anchor="mm")


def _motif_discrete_vs_continuous(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """True side-by-side comparison of smooth continuous flow vs. discrete stepped samples."""
    x0, y0, x1, y1 = box
    mid_x = (x0 + x1) // 2
    gap = 30
    left_box = (x0 + 24, y0 + 66, mid_x - gap // 2, y1 - 56)
    right_box = (mid_x + gap // 2, y0 + 66, x1 - 24, y1 - 56)

    for panel, label, sub in [
        (left_box, "Continuous (Differential)", "Smooth curve at every instant t"),
        (right_box, "Discrete (Difference)", "Jumps step by step: x₀, x₁, x₂…"),
    ]:
        px0, py0, px1, py1 = panel
        draw.rounded_rectangle(panel, radius=10, fill=rgba(pal["panel"], 220), outline=rgba((245, 240, 230), 28), width=1)
        draw.text((px0 + 18, py0 + 22), label, font=get_font(17, "bold"), fill=rgba(pal["text"], 245))
        draw.text((px0 + 18, py0 + 46), sub, font=get_font(13, "regular"), fill=rgba(pal["muted"], 215))

    def curve(u: float) -> float:
        return 0.16 + 0.68 * (1.0 - math.exp(-3.1 * u)) + 0.08 * math.sin(u * 9.0) * math.exp(-1.5 * u)

    # Left: smooth curve drawing left -> right
    prog = ease_out(min(1.0, (t % 5.5) / 2.6))
    lx0, ly0, lx1, ly1 = left_box
    base_y, top_y = ly1 - 44, ly0 + 92
    draw.line([(lx0 + 28, base_y), (lx1 - 24, base_y)], fill=rgba(pal["muted"], 110), width=2)
    draw.line([(lx0 + 28, base_y), (lx0 + 28, top_y)], fill=rgba(pal["muted"], 110), width=2)
    pts = []
    n_pts = max(2, int(90 * prog))
    for i in range(n_pts):
        u = (i / 89.0)
        sx = lx0 + 28 + u * (lx1 - lx0 - 52)
        sy = base_y - curve(u) * (base_y - top_y)
        pts.append((sx, sy))
    draw.line(pts, fill=rgba(pal["secondary"], 245), width=4)
    if pts:
        draw.ellipse((pts[-1][0] - 6, pts[-1][1] - 6, pts[-1][0] + 6, pts[-1][1] + 6), fill=rgba(pal["accent"], 255))
    draw.text((lx1 - 28, base_y + 18), "time t", font=get_font(13, "mono"), fill=rgba(pal["muted"], 200), anchor="rm")

    # Right: discrete stepped samples & bars
    rx0, ry0, rx1, ry1 = right_box
    draw.line([(rx0 + 28, base_y), (rx1 - 24, base_y)], fill=rgba(pal["muted"], 110), width=2)
    draw.line([(rx0 + 28, base_y), (rx0 + 28, top_y)], fill=rgba(pal["muted"], 110), width=2)
    steps = 8
    shown = max(1, int(steps * prog + 0.99))
    for i in range(min(steps, shown)):
        u = (i + 0.5) / steps
        sx = rx0 + 44 + u * (rx1 - rx0 - 78)
        sy = base_y - curve(u) * (base_y - top_y)
        draw.line([(sx, base_y), (sx, sy)], fill=rgba(pal["primary"], 180), width=4)
        draw.ellipse((sx - 7, sy - 7, sx + 7, sy + 7), fill=rgba(pal["primary"], 255), outline=rgba(pal["text"], 220), width=2)
        if i > 0:
            pu = (i - 0.5) / steps
            psx = rx0 + 44 + pu * (rx1 - rx0 - 78)
            psy = base_y - curve(pu) * (base_y - top_y)
            draw.line([(psx, psy), (sx, psy)], fill=rgba(pal["accent"], 140), width=2)
            draw.line([(sx, psy), (sx, sy)], fill=rgba(pal["accent"], 140), width=2)
        draw.text((sx, base_y + 18), f"n={i}", font=get_font(11, "mono"), fill=rgba(pal["muted"], 200), anchor="mm")


def _motif_motion_ode(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Damped spring-mass system synchronized live with position x(t) and velocity v(t) curves."""
    x0, y0, x1, y1 = box
    split_x = x0 + int((x1 - x0) * 0.38)
    # Physical mass-spring on left
    anchor_y = y0 + 82
    mass_x = (x0 + split_x) // 2
    eq_y = (y0 + y1) // 2 + 24

    def sim(tau: float) -> tuple[float, float]:
        # Damped harmonic motion: x(t) = exp(-0.28t) cos(2.6t)
        pos = math.exp(-0.24 * tau) * math.cos(2.6 * tau)
        vel = -math.exp(-0.24 * tau) * (0.24 * math.cos(2.6 * tau) + 2.6 * math.sin(2.6 * tau)) / 2.6
        return pos, vel

    tau_now = t % 6.0
    pos, vel = sim(tau_now)
    mass_y = eq_y + pos * 92

    # Ceiling mount
    draw.line([(mass_x - 66, anchor_y), (mass_x + 66, anchor_y)], fill=rgba(pal["muted"], 210), width=4)
    # Coiled spring zig-zag
    coils = 10
    s_pts = [(mass_x, anchor_y)]
    for k in range(1, coils):
        sy = anchor_y + (mass_y - 26 - anchor_y) * (k / coils)
        sx = mass_x + (18 if k % 2 == 0 else -18)
        s_pts.append((sx, sy))
    s_pts.append((mass_x, mass_y - 26))
    draw.line(s_pts, fill=rgba(pal["secondary"], 220), width=3)

    # Equilibrium dashed line
    draw.line([(mass_x - 68, eq_y), (mass_x + 68, eq_y)], fill=rgba(pal["muted"], 75), width=1)
    # Mass block + velocity arrow
    draw.rounded_rectangle((mass_x - 30, mass_y - 26, mass_x + 30, mass_y + 26), radius=8, fill=rgba(pal["primary"], 235), outline=rgba(pal["text"], 220), width=2)
    draw.text((mass_x, mass_y), "m", font=get_font(22, "serif_bold"), fill=(14, 14, 14, 245), anchor="mm")
    if abs(vel) > 0.08:
        _draw_arrow(draw, (mass_x + 42, mass_y), (mass_x + 42, mass_y + vel * 68), rgba(pal["accent"], 240), width=3)
        draw.text((mass_x + 56, mass_y + vel * 34), "v", font=get_font(16, "serif_bold"), fill=rgba(pal["accent"], 240), anchor="lm")

    # Right side: synchronized x(t) and v(t) graphs
    gx0, gx1 = split_x + 28, x1 - 36
    gy_mid = (y0 + y1) // 2 + 12
    amp_px = 104
    draw.line([(gx0, gy_mid), (gx1, gy_mid)], fill=rgba(pal["muted"], 100), width=2)
    draw.line([(gx0, gy_mid - amp_px - 20), (gx0, gy_mid + amp_px + 20)], fill=rgba(pal["muted"], 100), width=2)

    pts_x, pts_v = [], []
    samples = 120
    for i in range(samples):
        tt = (i / (samples - 1)) * 6.0
        if tt > tau_now:
            break
        px_v, pv_v = sim(tt)
        sx = gx0 + (tt / 6.0) * (gx1 - gx0)
        pts_x.append((sx, gy_mid + px_v * amp_px))
        pts_v.append((sx, gy_mid + pv_v * amp_px))

    if len(pts_x) > 1:
        draw.line(pts_x, fill=rgba(pal["primary"], 245), width=4)
        draw.line(pts_v, fill=rgba(pal["accent"], 210), width=3)
    if pts_x:
        draw.ellipse((pts_x[-1][0] - 6, pts_x[-1][1] - 6, pts_x[-1][0] + 6, pts_x[-1][1] + 6), fill=rgba(pal["primary"], 255))
        draw.ellipse((pts_v[-1][0] - 5, pts_v[-1][1] - 5, pts_v[-1][0] + 5, pts_v[-1][1] + 5), fill=rgba(pal["accent"], 255))

    draw.text((gx0 + 14, y0 + 62), "— Position x(t)", font=get_font(15, "bold"), fill=rgba(pal["primary"], 240))
    draw.text((gx0 + 168, y0 + 62), "— Velocity v(t) = dx/dt", font=get_font(15, "bold"), fill=rgba(pal["accent"], 240))
    draw.text((gx1, gy_mid + amp_px + 26), "time t →", font=get_font(13, "mono"), fill=rgba(pal["muted"], 200), anchor="rm")


def _motif_equation_build(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Clean drafting-board equation showcase revealing formula and plain-English parts."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    formula = clean_display_math(str(scene.get("formula") or (scene.get("on_screen_text") or [scene.get("title", "")])[0]))
    if not formula:
        formula = scene.get("title", "Core Relation")

    # Drafting card surface
    card = (x0 + 44, cy - 118, x1 - 44, cy + 56)
    draw.rounded_rectangle(card, radius=14, fill=rgba(pal["panel"], 235), outline=rgba(pal["primary"], 130), width=2)
    f_font = _fit_text_font(draw, formula, (card[2] - card[0]) - 64, 58, 26, "serif_bold")
    reveal = ease_out(min(1.0, t / 0.8))
    draw.text((cx, (card[1] + card[3]) // 2), formula, font=f_font, fill=rgba(pal["text"], int(255 * reveal)), anchor="mm")

    # Part breakdown labels underneath
    labels = list(scene.get("visual_labels") or scene.get("on_screen_text") or [])[:3]
    if labels:
        gap = (x1 - x0 - 120) / max(1, len(labels))
        for i, lb in enumerate(labels):
            p_in = ease_out(min(1.0, max(0.0, (t - 0.5 - i * 0.35) / 0.6)))
            lx = x0 + 60 + gap * (i + 0.5)
            ly = cy + 114 + int((1 - p_in) * 16)
            col = (pal["primary"], pal["accent"], pal["secondary"])[i % 3]
            draw.line([(lx, card[3] + 4), (lx, ly - 24)], fill=rgba(col, int(150 * p_in)), width=2)
            draw.rounded_rectangle((lx - 112, ly - 24, lx + 112, ly + 24), radius=8, fill=rgba(pal["panel"], int(225 * p_in)), outline=rgba(col, int(185 * p_in)), width=1)
            lb_txt = _smart_trim(str(lb), 24)
            draw.text((lx, ly), lb_txt, font=get_font(15, "regular"), fill=rgba(pal["text"], int(240 * p_in)), anchor="mm")


def _motif_orbit_gravity(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    for gi in range(-4, 5):
        pts = []
        base_y = cy + gi * 36
        for k in range(25):
            px = x0 + 36 + (x1 - x0 - 72) * (k / 24)
            dist = math.hypot(px - cx, base_y - cy) + 46
            wy = base_y + (58 * 75 / dist) * (0.65 if gi >= 0 else -0.45)
            pts.append((px, max(y0 + 30, min(y1 - 30, wy))))
        draw.line(pts, fill=rgba(pal["secondary"], 42), width=1)
    for oi, (rx, ry, spd, rad, ck) in enumerate([(230, 86, 0.72, 11, "secondary"), (156, 60, -1.08, 13, "primary"), (94, 38, 1.55, 8, "accent")]):
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=rgba(pal[ck], 115), width=2)
        ang = t * spd + oi * 2.2
        px, py = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
        draw.ellipse((px - rad - 5, py - rad - 5, px + rad + 5, py + rad + 5), fill=rgba(pal[ck], 70))
        draw.ellipse((px - rad, py - rad, px + rad, py + rad), fill=rgba(pal[ck], 255))
    draw.ellipse((cx - 46, cy - 46, cx + 46, cy + 46), fill=rgba(pal["accent"], 75))
    draw.ellipse((cx - 32, cy - 32, cx + 32, cy + 32), fill=rgba(pal["accent"], 245))


def _motif_wave_energy(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cy = (y0 + y1) // 2 + 8
    left, right = x0 + 50, x1 - 50
    draw.line([(left, cy), (right, cy)], fill=rgba(pal["muted"], 95), width=2)
    draw.line([(left, y0 + 68), (left, y1 - 68)], fill=rgba(pal["muted"], 95), width=2)
    for wi, (amp, freq, spd, ck, w) in enumerate([(94, 0.015, 2.3, "primary", 4), (52, 0.024, -1.6, "secondary", 2)]):
        pts = [(x, cy + math.sin((x - left) * freq - t * spd + wi) * amp) for x in range(left, right, 5)]
        draw.line(pts, fill=rgba(pal[ck], 235 if wi == 0 else 160), width=w)
    # Wavelength bracket
    wl_start, wl_end = left + 120, left + 120 + int((math.tau / 0.015))
    draw.line([(wl_start, cy - 118), (wl_end, cy - 118)], fill=rgba(pal["accent"], 210), width=2)
    draw.line([(wl_start, cy - 126), (wl_start, cy - 110)], fill=rgba(pal["accent"], 210), width=2)
    draw.line([(wl_end, cy - 126), (wl_end, cy - 110)], fill=rgba(pal["accent"], 210), width=2)
    draw.text(((wl_start + wl_end) // 2, cy - 134), "wavelength λ", font=get_font(15, "serif_bold"), fill=rgba(pal["accent"], 240), anchor="mm")


def _motif_prism_spectrum(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 12
    beam_y = cy + int(math.sin(t * 1.4) * 6)
    draw.line([(x0 + 40, beam_y + 18), (cx - 50, cy)], fill=rgba(pal["primary"], 115), width=18)
    draw.line([(x0 + 40, beam_y + 18), (cx - 50, cy)], fill=(255, 252, 245, 248), width=7)
    rays = [(232, 108, 96), (238, 152, 82), (242, 202, 92), (104, 192, 142), (98, 174, 224), (156, 134, 214)]
    for ri, col in enumerate(rays):
        spread = (ri - 2.5) * 32 + math.sin(t * 1.8 + ri * 0.4) * 4
        draw.line([(cx + 46, cy - 8 + ri * 4), (x1 - 40, cy + spread)], fill=rgba(col, 85), width=22)
        draw.line([(cx + 46, cy - 8 + ri * 4), (x1 - 40, cy + spread)], fill=rgba(col, 242), width=9)
    tri = [(cx, cy - 122), (cx - 114, cy + 92), (cx + 114, cy + 92)]
    draw.polygon(tri, fill=rgba(pal["primary"], 58), outline=(248, 246, 240, 235), width=4)
    inner = [(cx, cy - 78), (cx - 70, cy + 64), (cx + 70, cy + 64)]
    draw.polygon(inner, fill=rgba(pal["secondary"], 32), outline=rgba(pal["primary"], 160), width=2)


def _motif_cell_micro(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 12
    pts = [(cx + (176 + 10 * math.sin(k / 48 * math.tau * 5 + t * 1.3)) * math.cos(k / 48 * math.tau),
            cy + (142 + 8 * math.cos(k / 48 * math.tau * 3 - t * 1.1)) * math.sin(k / 48 * math.tau))
           for k in range(48)]
    draw.polygon(pts, fill=rgba(pal["primary"], 38), outline=rgba(pal["primary"], 220), width=5)
    for i in range(6):
        ang = i * (math.tau / 6) + t * 0.28
        ox, oy = cx + 96 * math.cos(ang), cy + 74 * math.sin(ang)
        col = pal["warm"] if i % 2 == 0 else pal["secondary"]
        draw.ellipse((ox - 28, oy - 18, ox + 28, oy + 18), fill=rgba(col, 95), outline=rgba(col, 235), width=2)
        draw.ellipse((ox - 9, oy - 6, ox + 9, oy + 6), fill=rgba(col, 230))
    draw.ellipse((cx - 50, cy - 50, cx + 50, cy + 50), fill=rgba(pal["secondary"], 165), outline=rgba(pal["text"], 225), width=3)
    draw.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), fill=rgba(pal["accent"], 235))
    labels = list(scene.get("visual_labels") or ["Nucleus", "Organelle", "Membrane"])[:3]
    spots = [
        ((cx - 262, cy - 92), (cx - 148, cy - 58)),
        ((cx + 220, cy - 92), (cx + 112, cy - 42)),
        ((cx + 220, cy + 92), (cx + 156, cy + 54)),
    ]
    for ((lx, ly), target), lb in zip(spots, labels):
        draw.line([(lx, ly), target], fill=rgba(pal["muted"], 140), width=2)
        draw.text((lx, ly - 16), _smart_trim(lb, 28), font=get_font(14, "regular"), fill=rgba(pal["text"], 235), anchor="mm")


def _motif_flow_network(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Generous rounded block diagram rendering ONLY real lesson labels (no fake placeholders)."""
    x0, y0, x1, y1 = box
    raw_items = [clean_display_math(str(c)).strip() for c in (scene.get("visual_labels") or []) if str(c).strip()]
    if len(raw_items) < 2:
        raw_items = [clean_display_math(str(c)).strip() for c in (lesson.get("key_concepts") or []) if str(c).strip()]
    if not raw_items:
        raw_items = [clean_display_math(str(scene.get("title", "Key step")))]
    items = [_smart_trim(c, 22) for c in raw_items[:4]]
    n = len(items)
    cy = (y0 + y1) // 2 + 8
    total_w = (x1 - x0) - 96
    if n == 1:
        card_w = min(380, total_w)
        step = 0.0
    else:
        card_w = min(220, max(138, int((total_w - (n - 1) * 34) / n)))
        step = (total_w - card_w) / (n - 1)
    active = int(t * 0.9) % n

    for i in range(n):
        cx = (x0 + x1) // 2 if n == 1 else int(x0 + 48 + i * step + card_w // 2)
        if i < n - 1:
            nx = int(x0 + 48 + (i + 1) * step)
            _draw_arrow(draw, (cx + card_w // 2 + 6, cy), (nx - 6, cy), rgba(pal["accent"] if i == active else pal["muted"], 195), width=3)
        col = pal["accent"] if i == active else pal["primary"]
        draw.rounded_rectangle((cx - card_w // 2, cy - 56, cx + card_w // 2, cy + 56), radius=10, fill=rgba(pal["panel"], 240), outline=rgba(col, 230 if i == active else 120), width=2)
        draw.text((cx, cy - 28), f"0{i + 1}", font=get_font(12, "mono"), fill=rgba(col, 220), anchor="mm")
        wrapped = _wrap_safe(items[i], 15, 2)
        draw.multiline_text((cx, cy + 12), "\n".join(wrapped), font=get_font(16, "bold"), fill=rgba(pal["text"], 245), anchor="mm", align="center", spacing=3)


def _motif_cycle_loop(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 12
    radius = 148
    raw_items = [clean_display_math(str(c)).strip() for c in (scene.get("visual_labels") or []) if str(c).strip()]
    if len(raw_items) < 2:
        raw_items = [clean_display_math(str(c)).strip() for c in (lesson.get("key_concepts") or []) if str(c).strip()]
    if not raw_items:
        raw_items = [clean_display_math(str(scene.get("title", "Process")))]
    labels = [_smart_trim(c, 26) for c in raw_items[:4]]
    n = len(labels)
    cols = [pal["primary"], pal["secondary"], pal["accent"], pal["warm"]]
    arc_span = 360.0 / max(1, n)
    for i in range(n):
        sa = i * arc_span + 14 + t * 18
        draw.arc((cx - radius, cy - radius, cx + radius, cy + radius), sa, sa + max(24, arc_span - 28), fill=rgba(cols[i % 4], 220), width=9)
    draw.ellipse((cx - 64, cy - 64, cx + 64, cy + 64), fill=rgba(pal["panel"], 235), outline=rgba(pal["accent"], 170), width=2)
    draw.text((cx, cy), "CYCLE", font=get_font(14, "mono"), fill=rgba(pal["accent"], 235), anchor="mm")
    for i in range(n):
        ang = math.radians(i * arc_span - 90)
        px, py = cx + (radius + 36) * math.cos(ang), cy + (radius + 14) * math.sin(ang)
        pw = max(148, min(244, len(labels[i]) * 9 + 34))
        draw.rounded_rectangle((px - pw // 2, py - 21, px + pw // 2, py + 21), radius=8, fill=rgba(pal["panel"], 242), outline=rgba(cols[i % 4], 215), width=2)
        draw.text((px, py), labels[i], font=get_font(14, "bold"), fill=rgba(pal["text"], 245), anchor="mm")


def _motif_timeline_era(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cy = (y0 + y1) // 2 + 16
    left, right = x0 + 70, x1 - 70
    draw.line([(left, cy), (right, cy)], fill=rgba(pal["muted"], 100), width=3)
    prog = ease_out(min(1.0, t / 2.8))
    ax = left + (right - left) * prog
    draw.line([(left, cy), (ax, cy)], fill=rgba(pal["primary"], 245), width=4)
    # Use ONLY real lesson events (never pad with fake "Origin"/"Shift"/"Spread"/"Legacy" placeholders)
    ev_list = (scene.get("visual_data") or {}).get("events") if isinstance(scene.get("visual_data"), dict) else None
    if isinstance(ev_list, list) and ev_list:
        labels = [
            f"{str(e.get('year', '')).strip()} {str(e.get('label', '')).strip()}".strip()
            for e in ev_list
            if str(e.get("year") or e.get("label") or "").strip()
        ]
    else:
        labels = [clean_display_math(str(c)).strip() for c in (scene.get("visual_labels") or []) if str(c).strip()]
    if not labels:
        labels = [clean_display_math(str(c)).strip() for c in (lesson.get("key_concepts") or []) if str(c).strip()]
    labels = labels[:4]
    if not labels:
        labels = [clean_display_math(str(scene.get("title", "Key Event")))]
    n = len(labels)
    for i, label in enumerate(labels):
        nx = (left + right) / 2 if n == 1 else left + (right - left) * (i / (n - 1))
        above = (i % 2 == 0)
        cy0 = cy - 122 if above else cy + 50
        reached = ax >= nx - 4
        col = pal["accent"] if reached else pal["muted"]
        draw.line([(nx, cy), (nx, cy0 + (62 if above else 0))], fill=rgba(col, 155), width=2)
        draw.ellipse((nx - 8, cy - 8, nx + 8, cy + 8), fill=rgba(col, 255))
        bw = 188 if n >= 3 else 240
        draw.rounded_rectangle((nx - bw // 2, cy0, nx + bw // 2, cy0 + 62), radius=8, fill=rgba(pal["panel"], 240), outline=rgba(col, 195 if reached else 75), width=1)
        draw.text((nx, cy0 + 18), f"0{i + 1}", font=get_font(11, "mono"), fill=rgba(col, 225), anchor="mm")
        wrapped = _wrap_safe(label, 20 if n >= 3 else 26, 2)
        draw.multiline_text((nx, cy0 + 42), "\n".join(wrapped), font=get_font(13, "bold"), fill=rgba(pal["text"], 245), anchor="mm", align="center", spacing=1)


def _motif_bars_comparison(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Comparison bars driven STRICTLY by validated real numeric lesson values (no hardcoded heights)."""
    vcheck = validate_visual_data("bars_comparison", scene, lesson)
    if vcheck["motif"] != "bars_comparison":
        _motif_flow_network(draw, box, t, pal, scene, lesson)
        return

    bars = vcheck["data"]["bars"]
    unit = vcheck["data"].get("unit") or ""
    source_note = vcheck["data"].get("source_note") or ""
    x0, y0, x1, y1 = box
    base_y, top_y = y1 - 102, y0 + 88
    left, right = x0 + 96, x1 - 96
    chart_h = base_y - top_y
    n = len(bars)
    max_val = max(float(b["value"]) for b in bars) or 1.0

    header_txt = source_note if source_note else (f"Lesson comparison ({unit})" if unit else "Lesson comparison (check source)")
    draw.text((left, y0 + 48), _smart_trim(header_txt, 64), font=get_font(13, "mono"), fill=rgba(pal["muted"], 205))
    for gi in range(4):
        gy = base_y - chart_h * (gi / 3)
        draw.line([(left, gy), (right, gy)], fill=rgba(pal["muted"], 42), width=1)
        tick_val = max_val * (gi / 3)
        tick_lbl = f"{int(round(tick_val))}" if max_val >= 10 else f"{tick_val:.1f}"
        draw.text((left - 12, gy), tick_lbl, font=get_font(12, "mono"), fill=rgba(pal["muted"], 175), anchor="rm")

    cols = [pal["secondary"], pal["primary"], pal["accent"], pal["warm"]]
    grow = ease_out(min(1.0, t / 1.8))
    gap = (right - left) / max(1, n)
    for i, bar in enumerate(bars):
        bw = min(140, max(58, gap - 36))
        bx = left + i * gap + (gap - bw) / 2
        val = float(bar["value"])
        bh = chart_h * (val / max_val) * grow
        by = base_y - bh
        cap = _blend(cols[i % 4], (255, 255, 255), 0.24)
        draw.rounded_rectangle((bx, by, bx + bw, base_y), radius=8, fill=rgba(cols[i % 4], 230))
        if bh > 8:
            draw.rounded_rectangle((bx, by, bx + bw, min(base_y, by + 10)), radius=8, fill=rgba(cap, 240))
        b_unit = bar.get("unit") or unit
        val_txt = f"{int(round(val))}" if abs(val - round(val)) < 1e-6 else f"{val:.2g}"
        if b_unit:
            val_txt = f"{val_txt} {b_unit}"
        draw.text((bx + bw / 2, by - 16), _smart_trim(val_txt, 16), font=get_font(14, "bold"), fill=rgba(pal["text"], 240), anchor="mm")
        wrapped = _wrap_safe(str(bar["label"]), 16, 2)
        draw.multiline_text((bx + bw / 2, base_y + 28), "\n".join(wrapped), font=get_font(14, "bold"), fill=rgba(pal["text"], 235), anchor="mm", align="center", spacing=2)


def _motif_code_logic(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Topic-grounded execution trace built from the actual scene labels, formula, and title."""
    x0, y0, x1, y1 = box
    wx0, wy0, wx1, wy1 = x0 + 66, y0 + 58, x1 - 66, y1 - 52
    draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=10, fill=rgba((14, 17, 23), 245), outline=rgba(pal["primary"], 135), width=2)
    draw.line([(wx0, wy0 + 40), (wx1, wy0 + 40)], fill=rgba(pal["muted"], 50), width=1)
    fn_name = re.sub(r"[^a-z0-9]+", "_", str(scene.get("title", "step")).lower()).strip("_")[:22] or "step"
    draw.text((wx0 + 20, wy0 + 20), f"trace / {fn_name}", font=get_font(13, "mono"), fill=rgba(pal["muted"], 220), anchor="lm")

    steps = [clean_display_math(str(x)).strip() for x in (scene.get("visual_labels") or []) if str(x).strip()][:4]
    if len(steps) < 2:
        steps = [clean_display_math(str(x)).strip() for x in (lesson.get("key_concepts") or []) if str(x).strip()][:4]
    formula = clean_display_math(str(scene.get("formula") or "")).strip()

    lines = [f"procedure {fn_name}(input):"]
    for si, st in enumerate(steps, 1):
        lines.append(f"  step_{si}: {st}")
    if formula:
        lines.append(f"  rule  → {formula}")
    else:
        lines.append("  verify(invariant_holds)")
    lines.append("  return updated_state")

    active = int(t * 1.1) % len(lines)
    for li, ln in enumerate(lines):
        ly = wy0 + 82 + li * 48
        if ly > wy1 - 24:
            break
        if li == active:
            draw.rectangle((wx0 + 14, ly - 16, wx1 - 14, ly + 18), fill=rgba(pal["primary"], 48))
            draw.rectangle((wx0 + 14, ly - 16, wx0 + 18, ly + 18), fill=rgba(pal["accent"], 255))
        draw.text((wx0 + 36, ly), _smart_trim(ln, 58), font=get_font(19, "mono"), fill=rgba(pal["text"] if li == active else pal["secondary"], 242), anchor="lm")


def _motif_thinking_pause(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    for ri in range(2):
        ph = (t * 0.5 + ri * 0.5) % 1.0
        r = 68 + ph * 110
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=rgba(pal["accent"], int((1 - ph) * 140)), width=2)
    draw.ellipse((cx - 62, cy - 62, cx + 62, cy + 62), fill=rgba(pal["panel"], 235), outline=rgba(pal["accent"], 220), width=3)
    draw.text((cx, cy - 4), "?", font=get_font(74, "serif_bold"), fill=rgba(pal["accent"], 255), anchor="mm")
    q = _smart_trim(scene.get("narration", "Pause and predict what happens next."), 86)
    wrapped = _wrap_safe(q, 48, 2)
    draw.multiline_text((cx, cy + 128), "\n".join(wrapped), font=get_font(20, "serif"), fill=rgba(pal["text"], 238), anchor="mm", align="center", spacing=6)


def _motif_recap_cards(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Render full recap sentences without cutting them off — dynamically scales font & row height."""
    x0, y0, x1, y1 = box
    items = [clean_display_math(str(r)).strip() for r in (lesson.get("recap") or scene.get("on_screen_text") or []) if str(r).strip()][:3]
    if not items:
        return
    avail_h = (y1 - y0) - 24
    gap = 16
    row_h = min(128, max(88, (avail_h - (len(items) - 1) * gap) // len(items)))
    start_y = y0 + (avail_h - (len(items) * row_h + (len(items) - 1) * gap)) // 2 + 12
    card_x0, card_x1 = x0 + 72, x1 - 72
    text_max_w = (card_x1 - 24) - (card_x0 + 82)

    for i, item in enumerate(items):
        p = ease_out(min(1.0, max(0.0, (t - i * 0.45) / 0.65)))
        y = start_y + i * (row_h + gap) + int((1 - p) * 18)
        a = int(242 * p)
        draw.rounded_rectangle((card_x0, y, card_x1, y + row_h), radius=10, fill=rgba(pal["panel"], a), outline=rgba(pal["primary"] if i != len(items) - 1 else pal["accent"], a), width=1)
        draw.text((card_x0 + 38, y + row_h // 2), f"0{i + 1}", font=get_font(22, "mono"), fill=rgba(pal["accent"], a), anchor="mm")

        # Pick largest readable font that fits the COMPLETE sentence inside the row height without ellipsis
        chosen_font = get_font(14, "regular")
        chosen_lines = [item]
        for fsize in (20, 18, 16, 15, 14):
            fnt = get_font(fsize, "regular")
            words = item.split()
            lines: list[str] = []
            cur = ""
            for w in words:
                cand = f"{cur} {w}".strip()
                if draw.textbbox((0, 0), cand, font=fnt)[2] <= text_max_w:
                    cur = cand
                else:
                    if cur:
                        lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
            line_h = fsize + 6
            if len(lines) * line_h <= (row_h - 18):
                chosen_font = fnt
                chosen_lines = lines
                break
            chosen_font = fnt
            chosen_lines = lines[: max(1, (row_h - 18) // (fsize + 5))]
        draw.multiline_text((card_x0 + 82, y + row_h // 2), "\n".join(chosen_lines), font=chosen_font, fill=rgba(pal["text"], a), anchor="lm", spacing=5)


def _motif_quiz_card(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    qc = lesson.get("quick_check") or {}
    vd = scene.get("visual_data") if isinstance(scene.get("visual_data"), dict) else {}
    q_text = str(qc.get("question") or vd.get("question") or scene.get("narration") or "Quick Check")
    q_lines = _wrap_safe(q_text, 54, 3)
    draw.text((x0 + 84, y0 + 48), "QUICK CHECK", font=get_font(14, "mono"), fill=rgba(pal["accent"], 235))
    draw.multiline_text((x0 + 84, y0 + 82), "\n".join(q_lines), font=get_font(28, "serif_bold"), fill=rgba(pal["text"], 250), spacing=6)
    opts = list(qc.get("options") or vd.get("options") or [])[:3]
    oy0 = y0 + 216
    card_x0, card_x1 = x0 + 84, x1 - 76
    opt_max_w = card_x1 - (card_x0 + 84)
    for i, opt in enumerate(opts):
        p = ease_out(min(1.0, max(0.0, (t - 0.3 - i * 0.25) / 0.55)))
        oy = oy0 + i * 76
        a = int(242 * p)
        opt_txt = clean_display_math(str(opt)).strip()
        draw.rounded_rectangle((card_x0, oy, card_x1, oy + 62), radius=8, fill=rgba(pal["panel"], a), outline=rgba(pal["primary"], a), width=1)
        draw.text((card_x0 + 32, oy + 31), chr(65 + i), font=get_font(18, "mono"), fill=rgba(pal["accent"], a), anchor="mm")
        # Fit full option text cleanly inside wide option box (shrink slightly or wrap to 2 lines — never truncate!)
        fnt = get_font(20, "regular")
        if draw.textbbox((0, 0), opt_txt, font=fnt)[2] <= opt_max_w:
            draw.text((card_x0 + 66, oy + 31), opt_txt, font=fnt, fill=rgba(pal["text"], a), anchor="lm")
        elif draw.textbbox((0, 0), opt_txt, font=get_font(17, "regular"))[2] <= opt_max_w:
            draw.text((card_x0 + 66, oy + 31), opt_txt, font=get_font(17, "regular"), fill=rgba(pal["text"], a), anchor="lm")
        else:
            wrapped = _wrap_safe(opt_txt, max(44, opt_max_w // 9), 2)
            draw.multiline_text((card_x0 + 66, oy + 31), "\n".join(wrapped), font=get_font(16, "regular"), fill=rgba(pal["text"], a), anchor="lm", spacing=3)


def _motif_generator_coil(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Rotating armature coil inside N/S stator magnets outputting live AC sine wave."""
    x0, y0, x1, y1 = box
    cx = x0 + int((x1 - x0) * 0.34)
    cy = (y0 + y1) // 2 + 12
    angle = t * 1.9
    flux_rate = math.sin(angle)  # induced EMF peaks when coil edge slices field lines perpendicularly

    # Stator poles (North left red, South right blue)
    draw.rounded_rectangle((cx - 195, cy - 82, cx - 108, cy + 82), radius=10, fill=(192, 82, 72, 235), outline=(248, 224, 218, 175), width=2)
    draw.rounded_rectangle((cx + 108, cy - 82, cx + 195, cy + 82), radius=10, fill=(76, 128, 184, 235), outline=(224, 236, 248, 175), width=2)
    draw.text((cx - 152, cy), "N", font=get_font(28, "bold"), fill=(255, 255, 255, 245), anchor="mm")
    draw.text((cx + 152, cy), "S", font=get_font(28, "bold"), fill=(255, 255, 255, 245), anchor="mm")

    # Magnetic field lines across gap
    for fy in (-52, -26, 0, 26, 52):
        _draw_arrow(draw, (cx - 102, cy + fy), (cx + 102, cy + fy), rgba(pal["primary"], 68), width=2, head=8)

    # Rotating wire loop projected in 2.5D
    half_w = 78 * math.cos(angle)
    depth = 16 * math.sin(angle)
    tl = (cx - half_w, cy - 58 - depth)
    tr = (cx + half_w, cy - 58 + depth)
    br = (cx + half_w, cy + 58 + depth)
    bl = (cx - half_w, cy + 58 - depth)
    copper = _blend((196, 122, 68), (248, 212, 114), abs(flux_rate))
    draw.line([tl, tr, br, bl, tl], fill=rgba(copper, 248), width=6)
    draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=rgba(pal["muted"], 220))
    draw.text((cx, cy + 122), "Spinning coil slices magnetic field lines", font=get_font(15, "regular"), fill=rgba(pal["muted"], 225), anchor="mm")

    # Right side: Live alternating voltage output waveform
    gx0, gx1 = x0 + int((x1 - x0) * 0.56), x1 - 44
    gy_mid = cy
    amp = 92
    draw.rounded_rectangle((gx0 - 16, y0 + 78, gx1 + 16, y1 - 66), radius=10, fill=rgba(pal["panel"], 225), outline=rgba((245, 240, 230), 28), width=1)
    draw.line([(gx0, gy_mid), (gx1, gy_mid)], fill=rgba(pal["muted"], 90), width=1)
    draw.text((gx0, y0 + 96), "Output voltage (AC)", font=get_font(16, "bold"), fill=rgba(pal["text"], 242))
    pts = []
    for i in range(96):
        u = i / 95.0
        px = gx0 + u * (gx1 - gx0)
        py = gy_mid - math.sin(angle - (1.0 - u) * 5.2) * amp
        pts.append((px, py))
    draw.line(pts, fill=rgba(pal["accent"], 245), width=4)
    draw.ellipse((pts[-1][0] - 7, pts[-1][1] - 7, pts[-1][0] + 7, pts[-1][1] + 7), fill=rgba(pal["accent"], 255))
    draw.text((gx1, gy_mid + amp + 18), "time →", font=get_font(13, "mono"), fill=rgba(pal["muted"], 200), anchor="rm")


def _split_myth_and_reality(scene: dict[str, Any], lesson: dict[str, Any]) -> tuple[str, str]:
    """Split a misconception statement cleanly into (myth_text, real_text) without dumping corrections into Myth."""
    # Avoid duplicating lesson.misconception verbatim when a lesson has multiple misconception_compare scenes
    all_misc = [s for s in (lesson.get("scenes") or []) if s.get("visual_motif") == "misconception_compare"]
    is_first_misc = (not all_misc) or (all_misc[0].get("scene_number") == scene.get("scene_number"))
    raw_src = str(lesson.get("misconception") if (is_first_misc and lesson.get("misconception")) else (scene.get("narration") or lesson.get("misconception") or "Common oversimplification."))
    misconception_txt = clean_display_math(raw_src)

    # Split explicit corrections cleanly ("Correction:", "corrected by explaining [that]", "whereas", "rather than", etc.)
    m_corr = re.split(
        r"[.;]\s*(?:the\s+)?correction(?:\s+is(?:\s+that)?)?\s*:?\s*|,\s*corrected\s+by\s+(?:explaining|saying|showing)\s+(?:that\s+)?|\bcorrected\s+by\s+(?:explaining|saying|showing)\s+(?:that\s+)?|,?\s*\bwhereas\s+|,\s*rather\s+than\s+(?:being\s+)?|\bactually,\s*|\bin reality[,:]?\s*|\binstead[,:]?\s*|\bhowever[,:]?\s*|\bbut\b",
        misconception_txt,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    myth_text = re.sub(r"^(?:the\s+)?(?:common\s+)?(?:misconception|myth|belief)(?:\s+is(?:\s+that)?)?\s*:?\s*", "", m_corr[0].strip(), flags=re.IGNORECASE).strip(" ,.;:")
    real_text = m_corr[1].strip(" ,.;:") if len(m_corr) > 1 else ""
    if not real_text:
        real_text = clean_display_math(str(scene.get("key_fact") or scene.get("purpose") or "The true mechanism depends on the underlying rule.")).strip(" ,.;:")
    if myth_text:
        myth_text = myth_text[0].upper() + myth_text[1:]
        if not myth_text.endswith("."):
            myth_text += "."
    if real_text:
        real_text = real_text[0].upper() + real_text[1:]
        if not real_text.endswith("."):
            real_text += "."
    return myth_text, real_text


def _motif_misconception_compare(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Side-by-side Myth vs. Reality contrast frame (charles-explainers-assets principle)."""
    x0, y0, x1, y1 = box
    mid_x = (x0 + x1) // 2
    gap = 28
    left = (x0 + 36, y0 + 96, mid_x - gap // 2, y1 - 92)
    right = (mid_x + gap // 2, y0 + 96, x1 - 36, y1 - 92)
    myth_text, real_text = _split_myth_and_reality(scene, lesson)

    err_col = (209, 106, 92)
    ok_col = (110, 168, 132)
    p_l = ease_out(min(1.0, t / 0.5))
    p_r = ease_out(min(1.0, max(0.0, (t - 0.55) / 0.6)))

    # Left: Myth (terracotta) — dynamically scaled font so full sentence never clips
    m_size = 22 if len(myth_text) < 95 else (19 if len(myth_text) < 145 else 17)
    m_wrap = 32 if m_size >= 21 else (38 if m_size >= 19 else 43)
    draw.rounded_rectangle(left, radius=12, fill=rgba(pal["panel"], int(235 * p_l)), outline=rgba(err_col, int(190 * p_l)), width=2)
    draw.text((left[0] + 28, left[1] + 34), "COMMON MYTH", font=get_font(13, "mono"), fill=rgba(err_col, int(240 * p_l)))
    draw.line([(left[0] + 28, left[1] + 58), (left[2] - 28, left[1] + 58)], fill=rgba(err_col, int(80 * p_l)), width=1)
    m_lines = _wrap_safe(myth_text, m_wrap, 7)
    draw.multiline_text((left[0] + 28, left[1] + 82), "\n".join(m_lines), font=get_font(m_size, "serif"), fill=rgba(pal["text"], int(235 * p_l)), spacing=8)

    # Right: Reality (sage)
    r_size = 22 if len(real_text) < 95 else (19 if len(real_text) < 145 else 17)
    r_wrap = 32 if r_size >= 21 else (38 if r_size >= 19 else 43)
    draw.rounded_rectangle(right, radius=12, fill=rgba(pal["panel"], int(235 * p_r)), outline=rgba(ok_col, int(210 * p_r)), width=2)
    draw.text((right[0] + 28, right[1] + 34), "WHAT ACTUALLY HAPPENS", font=get_font(13, "mono"), fill=rgba(ok_col, int(245 * p_r)))
    draw.line([(right[0] + 28, right[1] + 58), (right[2] - 28, right[1] + 58)], fill=rgba(ok_col, int(90 * p_r)), width=1)
    r_lines = _wrap_safe(real_text, r_wrap, 7)
    draw.multiline_text((right[0] + 28, right[1] + 82), "\n".join(r_lines), font=get_font(r_size, "serif_bold"), fill=rgba(pal["text"], int(250 * p_r)), spacing=8)

    # Transition arrow between Myth -> Reality
    _draw_arrow(draw, (left[2] + 4, (left[1] + left[3]) // 2), (right[0] - 4, (right[1] + right[3]) // 2), rgba(pal["accent"], int(220 * p_r)), width=3, head=10)


def _motif_card_probability(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    """Visual demonstration of a standard 52-card deck shrinking when drawing without replacement."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    slide = ease_out(min(1.0, max(0.0, (t - 0.5) / 1.4)))

    # Left: Initial deck pool (52 = 26 red + 26 black)
    deck_x, deck_y = x0 + 96, cy - 84
    for k in range(5):
        off = k * 3
        draw.rounded_rectangle((deck_x + off, deck_y - off, deck_x + 116 + off, deck_y + 168 - off), radius=10, fill=rgba((246, 242, 234), 235), outline=rgba((60, 58, 54), 170), width=2)
    draw.text((deck_x + 68, deck_y + 62), "52", font=get_font(42, "serif_bold"), fill=(22, 22, 20, 245), anchor="mm")
    draw.text((deck_x + 68, deck_y + 104), "TOTAL CARDS", font=get_font(12, "mono"), fill=(96, 92, 86, 240), anchor="mm")
    draw.text((deck_x + 68, deck_y + 128), "26 Red · 26 Black", font=get_font(13, "regular"), fill=(182, 58, 52, 240), anchor="mm")

    # Animated drawn card sliding out without replacement
    card_x = deck_x + 116 + int(slide * 130)
    card_y = deck_y - int(slide * 16)
    draw.rounded_rectangle((card_x, card_y, card_x + 112, card_y + 162), radius=10, fill=(250, 247, 242, 250), outline=(198, 66, 58, 255), width=3)
    draw.text((card_x + 18, card_y + 24), "A", font=get_font(22, "serif_bold"), fill=(198, 66, 58, 255), anchor="mm")
    # Vector heart symbol (zero font-glyph dependency)
    hx, hy = card_x + 56, card_y + 80
    heart_col = (198, 66, 58, 255)
    draw.ellipse((hx - 23, hy - 18, hx + 1, hy + 6), fill=heart_col)
    draw.ellipse((hx - 1, hy - 18, hx + 23, hy + 6), fill=heart_col)
    draw.polygon([(hx - 21, hy), (hx + 21, hy), (hx, hy + 28)], fill=heart_col)
    draw.text((card_x + 56, card_y + 138), "Drawn (kept out)", font=get_font(11, "mono"), fill=(92, 88, 82, 235), anchor="mm")

    # Right: Updated sample space & exact conditional fraction
    panel = (x0 + 530, cy - 114, x1 - 56, cy + 114)
    p_in = ease_out(min(1.0, max(0.0, (t - 1.1) / 0.8)))
    draw.rounded_rectangle(panel, radius=12, fill=rgba(pal["panel"], int(238 * p_in)), outline=rgba(pal["accent"], int(185 * p_in)), width=2)
    px = (panel[0] + panel[2]) // 2
    draw.text((px, panel[1] + 34), "WITHOUT REPLACEMENT", font=get_font(13, "mono"), fill=rgba(pal["accent"], int(240 * p_in)), anchor="mm")
    draw.text((px, panel[1] + 82), "Remaining red:  26 − 1 = 25", font=get_font(21, "regular"), fill=rgba(pal["text"], int(242 * p_in)), anchor="mm")
    draw.text((px, panel[1] + 118), "Remaining total: 52 − 1 = 51", font=get_font(21, "regular"), fill=rgba(pal["text"], int(242 * p_in)), anchor="mm")
    draw.line([(panel[0] + 40, panel[1] + 148), (panel[2] - 40, panel[1] + 148)], fill=rgba(pal["muted"], int(70 * p_in)), width=1)
    draw.text((px, panel[1] + 184), "P(2nd red | 1st red) = 25 / 51  ≈ 49.0%", font=get_font(25, "serif_bold"), fill=rgba(pal["accent"], int(250 * p_in)), anchor="mm")


MOTIF_DRAWERS = {
    "heart_pump": _motif_heart_pump,
    "em_induction": _motif_em_induction,
    "generator_coil": _motif_generator_coil,
    "misconception_compare": _motif_misconception_compare,
    "card_probability": _motif_card_probability,
    "discrete_vs_continuous": _motif_discrete_vs_continuous,
    "motion_ode": _motif_motion_ode,
    "equation_build": _motif_equation_build,
    "orbit_gravity": _motif_orbit_gravity,
    "wave_energy": _motif_wave_energy,
    "flow_network": _motif_flow_network,
    "cycle_loop": _motif_cycle_loop,
    "timeline_era": _motif_timeline_era,
    "bars_comparison": _motif_bars_comparison,
    "cell_micro": _motif_cell_micro,
    "prism_spectrum": _motif_prism_spectrum,
    "code_logic": _motif_code_logic,
    "thinking_pause": _motif_thinking_pause,
    "recap_cards": _motif_recap_cards,
    "quiz_card": _motif_quiz_card,
}


def render_frame(
    base_bg: Image.Image,
    pal: dict[str, Any],
    scene: dict[str, Any],
    lesson: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    local_t: float,
    duration: float,
    character_id: str | None = "captain_spark",
    calm_motion: bool = False,
    color_blind_safe: bool = False,
) -> Image.Image:
    """Compose one full-bleed cinematic 1280x720 educational film frame."""
    age_prof = get_age_profile(lesson.get("age_group") or lesson.get("target_age") or 13)
    if color_blind_safe:
        pal = {**pal, **CVD_SAFE_ACCENTS}
    frame = base_bg.copy()
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top restrained editorial chrome (chapter code + lesson title + scene title)
    title_str = _smart_trim(scene.get("title", "Scene"), 46)
    lesson_title_str = _smart_trim(lesson.get("title", "EduMotion AI"), 40)
    draw.text((52, 34), f"{scene_idx + 1:02d} / {total_scenes:02d}", font=get_font(14, "mono"), fill=rgba(pal["accent"], 235), anchor="lm")
    if has_indic_script(title_str):
        draw_indic_text(draw, (130, 34), title_str, age_prof["title_font_size"], rgba(pal["text"], 248), anchor="lm", target_image=overlay)
    else:
        draw.text((130, 34), title_str, font=get_font(age_prof["title_font_size"], "serif_bold"), fill=rgba(pal["text"], 248), anchor="lm")
    if has_indic_script(lesson_title_str):
        draw_indic_text(draw, (WIDTH - 52, 34), lesson_title_str, 13, rgba(pal["muted"], 195), anchor="rm", target_image=overlay)
    else:
        draw.text((WIDTH - 52, 34), lesson_title_str, font=get_font(13, "regular"), fill=rgba(pal["muted"], 195), anchor="rm")
    draw.line([(52, 60), (WIDTH - 52, 60)], fill=(245, 240, 230, 26), width=1)

    # Determine whether the plug-in character guides this shot:
    # shrinks smoothly to a quiet badge corner or steps aside during dense technical diagrams!
    raw_motif = scene.get("visual_motif", "flow_network")
    vcheck = validate_visual_data(str(raw_motif), scene, lesson)
    motif_name = vcheck["motif"]
    spark_pose = str(scene.get("spark_pose") or "none").lower().strip()
    is_technical = motif_name in FULL_FRAME_TECHNICAL_MOTIFS
    eff_char_id = None if (not character_id or character_id in ("none", "plain") or spark_pose == "none") else character_id
    if eff_char_id and is_technical:
        # Step aside to a small unobtrusive corner badge so diagram owns 95%+ of the frame
        spark_img = None
    elif eff_char_id:
        spark_img = _load_character_sprite(eff_char_id, spark_pose, target_height=age_prof["character_height"])
    else:
        spark_img = None

    # Full-width hero visual stage, shifted cleanly right when character hosts on the left
    stage_left = (min(260, (spark_img.width + 64)) if spark_img is not None else 52)
    stage_box = (stage_left, 72, WIDTH - 52, 566)
    drawer = MOTIF_DRAWERS.get(motif_name, _motif_flow_network)
    anim_t = local_t if not calm_motion else min(local_t, 2.2)
    drawer(draw, stage_box, anim_t, pal, {**scene, "visual_data": vcheck["data"]}, lesson)

    # Composite plug-in character cleanly in lower-left host lane with grounded shadow & gentle bob
    if spark_img is not None:
        enter_p = 1.0 if calm_motion else ease_out(min(1.0, local_t / 0.55))
        slide_x = int((1.0 - enter_p) * -42)
        bob_y = 0 if calm_motion else int(math.sin(local_t * 2.1) * 3)
        sx = 40 + slide_x
        sy = 576 - spark_img.height + bob_y
        draw.ellipse((sx + 18, 568, sx + spark_img.width - 18, 584), fill=(0, 0, 0, 92))
        overlay.alpha_composite(spark_img, (sx, sy))

    # Predict-then-reveal timed pause bar on `think` scenes (no shaming, calm countdown)
    if motif_name == "thinking_pause" and duration > 3.5:
        pause_len = min(3.5, duration * 0.35)
        pause_start = max(0.5, duration - pause_len - 0.5)
        if local_t >= pause_start:
            rem = max(0.0, min(pause_len, pause_start + pause_len - local_t))
            frac = rem / pause_len
            bar_x0, bar_x1 = stage_left + 120, WIDTH - 172
            draw.rounded_rectangle((bar_x0, 520, bar_x1, 534), radius=7, fill=rgba((255, 250, 240), 36))
            draw.rounded_rectangle((bar_x0, 520, bar_x0 + int((bar_x1 - bar_x0) * frac), 534), radius=7, fill=rgba(pal["accent"], 240))
            draw.text(((bar_x0 + bar_x1) // 2, 504), "Pause and make a guess…", font=get_font(15, "bold"), fill=rgba(pal["accent"], 245), anchor="mm")

    # Quiet key fact corner stamp (omit for very young 4-7 learners; fit full fact without mid-phrase ellipsis!)
    fact = clean_display_math(str(scene.get("key_fact") or "")).strip()
    if fact and age_prof["id"] != "4-7" and motif_name not in ("quiz_card", "recap_cards", "thinking_pause"):
        f_in = 1.0 if calm_motion else ease_out(min(1.0, max(0.0, (local_t - 0.7) / 0.6)))
        if f_in > 0.05:
            max_tw = (WIDTH - 56) - stage_left
            fnt = get_indic_font(14) if has_indic_script(fact) else get_font(14, "mono")
            ft = fact
            if draw.textbbox((0, 0), ft, font=fnt)[2] + 28 > max_tw:
                if not has_indic_script(fact) and draw.textbbox((0, 0), ft, font=get_font(12, "mono"))[2] + 24 <= max_tw:
                    fnt = get_font(12, "mono")
                else:
                    ft = _smart_trim(fact, max(46, int(max_tw // 9.2)))
            tw = min(max_tw, draw.textbbox((0, 0), ft, font=fnt)[2] + 28)
            fx = stage_left
            draw.rounded_rectangle((fx, 536, fx + tw, 568), radius=6, fill=rgba(pal["panel"], int(220 * f_in)), outline=rgba(pal["accent"], int(145 * f_in)), width=1)
            draw.text((fx + 14, 552), ft, font=fnt, fill=rgba(pal["accent"], int(245 * f_in)), anchor="lm")

    # Real sentence-timed high-contrast captions (uses exact TTS durations when available!)
    narration = str(scene.get("narration") or "").strip()
    if narration:
        sent_timings = scene.get("sentence_timings") or []
        caption = ""
        if isinstance(sent_timings, list) and sent_timings:
            for st in sent_timings:
                if float(st.get("start", 0.0)) <= local_t <= float(st.get("end", 0.0)) + float(st.get("pause_after", 0.3)):
                    caption = clean_display_math(str(st.get("text") or ""))
                    break
            if not caption:
                caption = clean_display_math(str(sent_timings[-1].get("text") or ""))
        else:
            chunks = _split_caption_chunks(narration, max_chars=118)
            ratio = max(0.0, min(0.999, local_t / max(0.1, duration)))
            caption = chunks[int(ratio * len(chunks))]

        cap_size = int(age_prof["caption_font_size"])
        wrap_chars = 66 if cap_size >= 26 else (76 if cap_size >= 24 else 84)
        cap_lines = _wrap_caption_balanced(caption, wrap_chars)
        draw.rounded_rectangle((46, 586, WIDTH - 46, 680), radius=10, fill=rgba((6, 6, 8), 236), outline=(255, 250, 240, 48), width=1)
        if has_indic_script(caption):
            if len(cap_lines) == 1:
                draw_indic_text(draw, (WIDTH // 2, 633), cap_lines[0], cap_size, (255, 255, 255, 255), anchor="mm", target_image=overlay)
            else:
                draw_indic_text(draw, (WIDTH // 2, 614), cap_lines[0], cap_size, (255, 255, 255, 255), anchor="mm", target_image=overlay)
                draw_indic_text(draw, (WIDTH // 2, 650), cap_lines[1], cap_size, (255, 255, 255, 255), anchor="mm", target_image=overlay)
        else:
            draw.multiline_text((WIDTH // 2, 633), "\n".join(cap_lines), font=get_font(cap_size, "regular"), fill=(255, 255, 255, 255), anchor="mm", align="center", spacing=4)

    # Bottom hairline timeline ruler (signature detail)
    draw.rectangle((0, HEIGHT - 4, WIDTH, HEIGHT), fill=(255, 250, 240, 20))
    global_prog = (scene_idx + min(1.0, local_t / max(0.1, duration))) / max(1, total_scenes)
    draw.rectangle((0, HEIGHT - 4, int(WIDTH * global_prog), HEIGHT), fill=rgba(pal["accent"], 235))

    composed = Image.alpha_composite(frame, overlay).convert("RGB")

    # Motivated, restrained camera move (disabled cleanly under calm_motion for accessibility!)
    if calm_motion:
        zoom = 1.0
    else:
        move = str(scene.get("camera_movement") or "push_in")
        u = ease_in_out(min(1.0, local_t / max(0.1, duration)))
        if move == "pull_back":
            zoom = 1.030 - 0.030 * u
        elif move == "static_hold":
            zoom = 1.0
        else:
            zoom = 1.0 + 0.026 * u

    if zoom > 1.001:
        cw, ch = int(WIDTH / zoom), int(HEIGHT / zoom)
        pan_shift = 0.5
        if move == "pan_right":
            pan_shift = 0.25 + 0.5 * u
        elif move == "pan_left":
            pan_shift = 0.75 - 0.5 * u
        ox = int((WIDTH - cw) * pan_shift)
        oy = int((HEIGHT - ch) * 0.48)
        composed = composed.crop((ox, oy, ox + cw, oy + ch)).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)

    # Smooth screening-room dip fade at scene edges (gentle, never rapid flashing)
    fade_len = min(0.42, duration * 0.12)
    fade = 1.0
    if local_t < fade_len:
        fade = local_t / fade_len
    elif local_t > duration - fade_len:
        fade = max(0.0, (duration - local_t) / fade_len)
    if fade < 0.995:
        dip = Image.new("RGB", (WIDTH, HEIGHT), pal["bg_top"])
        composed = Image.blend(dip, composed, max(0.0, min(1.0, fade)))

    return composed


def _generate_scene_tts(
    raw_narration: str,
    wav_path: Path,
    voice: str,
    text_file: Path,
    speed: float = 1.0,
    scene_type: str = "concept",
    pause_scale: float = 1.0,
) -> tuple[float | None, str, list[dict[str, Any]]]:
    """Preprocess math/symbols to natural spoken English, then run sentence-tagged offline tts_worker."""
    spoken = prepare_for_tts(raw_narration)
    text_file.write_text(spoken, encoding="utf-8")
    worker = BACKEND_DIR / "tts_worker.py"
    py = str(PYTHON_EXE) if PYTHON_EXE.exists() else "python"
    try:
        proc = subprocess.run(
            [
                py, str(worker),
                "--text-file", str(text_file),
                "--out", str(wav_path),
                "--voice", voice,
                "--speed", f"{speed:.3f}",
                "--scene-type", scene_type,
                "--pause-scale", f"{pause_scale:.3f}",
            ],
            capture_output=True,
            text=True,
            timeout=140,
            check=False,
        )
        if proc.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 1000:
            data = json.loads(proc.stdout.strip().splitlines()[-1])
            return float(data.get("duration", 0.0)) or None, str(data.get("engine", "local")), list(data.get("sentences") or [])
    except Exception:
        return None, "none", []
    return None, "none", []


def _encode_scene_mp4(
    out_mp4: Path,
    audio_wav: Path | None,
    duration: float,
    base_bg: Image.Image,
    pal: dict[str, Any],
    scene: dict[str, Any],
    lesson: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    preview_path: Path,
    character_id: str | None = "captain_spark",
    calm_motion: bool = False,
    color_blind_safe: bool = False,
) -> None:
    total_frames = max(24, int(round(duration * FPS)))
    preview_frame_idx = min(total_frames - 1, max(1, int(total_frames * 0.48)))

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "pipe:0",
    ]
    if audio_wav and audio_wav.exists():
        af = f"apad,afade=t=in:st=0:d=0.08,afade=t=out:st={max(0.1, duration - 0.24):.2f}:d=0.22"
        cmd += ["-i", str(audio_wav), "-af", af]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]

    cmd += [
        "-t", f"{duration:.3f}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for fi in range(total_frames):
            local_t = fi / float(FPS)
            frame = render_frame(
                base_bg, pal, scene, lesson, scene_idx, total_scenes, local_t, duration,
                character_id=character_id,
                calm_motion=calm_motion,
                color_blind_safe=color_blind_safe,
            )
            if fi == preview_frame_idx:
                preview_path.parent.mkdir(parents=True, exist_ok=True)
                frame.save(preview_path, "PNG", optimize=True)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait(timeout=240)
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed encoding scene {scene_idx + 1}: {stderr[:400]}")
    finally:
        if proc.poll() is None:
            proc.kill()


def render_lesson_video(
    job_id: str,
    lesson: dict[str, Any],
    enable_tts: bool = True,
    voice: str = "lessac",
    speed: float = 1.0,
    character_id: str | None = "captain_spark",
    calm_motion: bool | None = None,
    color_blind_safe: bool = False,
    progress_cb: Callable[[str, int, str, int | None, str | None], None] | None = None,
) -> dict[str, Any]:
    """Render full animated 30 FPS lesson MP4 into generated/videos/<job_id>.mp4."""
    import time as _time
    t_render_start = _time.time()
    subject = str(lesson.get("subject") or "general")
    pal = PALETTES.get(subject, PALETTES["general"])
    age_prof = get_age_profile(lesson.get("age_group") or lesson.get("target_age") or 13)
    eff_calm = bool(age_prof["default_calm_motion"]) if calm_motion is None else bool(calm_motion)
    eff_speed = max(0.72, min(1.35, float(speed) * float(age_prof["speech_speed"])))
    eff_pause_scale = float(age_prof["pause_scale"])
    scenes = lesson["scenes"]
    total_scenes = len(scenes)

    job_work = WORK_DIR / job_id
    job_audio = AUDIO_DIR / job_id
    job_preview = PREVIEWS_DIR / job_id
    job_work.mkdir(parents=True, exist_ok=True)
    job_audio.mkdir(parents=True, exist_ok=True)
    job_preview.mkdir(parents=True, exist_ok=True)

    scene_mp4s: list[Path] = []
    audio_durations: list[float | None] = []
    engines_used: set[str] = set()
    audio_success_count = 0

    for idx, scene in enumerate(scenes):
        if enable_tts:
            pct = 32 + int((idx / max(1, total_scenes)) * 18)
            if progress_cb:
                progress_cb("narration", pct, f"Generating voiceover for scene {idx + 1}/{total_scenes}…", idx + 1, "narrating")
            wav_path = job_audio / f"scene_{idx + 1}.wav"
            txt_path = job_audio / f"scene_{idx + 1}.txt"
            dur, eng, timings = _generate_scene_tts(
                scene["narration"],
                wav_path,
                voice,
                txt_path,
                speed=eff_speed,
                scene_type=str(scene.get("scene_type") or "concept"),
                pause_scale=eff_pause_scale,
            )
            if dur:
                audio_success_count += 1
                engines_used.add(eng)
                audio_durations.append(dur)
                scene["sentence_timings"] = timings
            else:
                audio_durations.append(None)
        else:
            audio_durations.append(None)

    actual_durations: list[float] = []
    for idx, scene in enumerate(scenes):
        pct = 52 + int((idx / max(1, total_scenes)) * 34)
        if progress_cb:
            progress_cb("rendering", pct, f"Animating scene {idx + 1}/{total_scenes}: {scene['title']}", idx + 1, "rendering")

        seed_src = f"{job_id}-{idx}-{scene.get('title', '')}".encode("utf-8")
        seed = int(hashlib.sha256(seed_src).hexdigest()[:8], 16)
        base_bg = _create_cinematic_backdrop(pal, seed)

        tts_dur = audio_durations[idx]
        # Give thinking_pause scenes extra quiet timed pause so viewers can predict before reveal!
        extra_pause = 3.2 if scene.get("visual_motif") == "thinking_pause" else 0.72
        scene_dur = max(5.5, tts_dur + extra_pause) if tts_dur is not None else max(6.5, float(scene.get("duration_seconds", 10)))
        actual_durations.append(round(scene_dur, 2))
        scene["actual_duration_seconds"] = round(scene_dur, 2)
        scene["has_audio"] = tts_dur is not None

        wav_path = (job_audio / f"scene_{idx + 1}.wav") if tts_dur is not None else None
        out_mp4 = job_work / f"scene_{idx + 1}.mp4"
        preview_png = job_preview / f"scene_{idx + 1}.png"

        _encode_scene_mp4(
            out_mp4=out_mp4,
            audio_wav=wav_path,
            duration=scene_dur,
            base_bg=base_bg,
            pal=pal,
            scene=scene,
            lesson=lesson,
            scene_idx=idx,
            total_scenes=total_scenes,
            preview_path=preview_png,
            character_id=character_id,
            calm_motion=eff_calm,
            color_blind_safe=color_blind_safe,
        )
        scene_mp4s.append(out_mp4)
        if progress_cb:
            progress_cb("rendering", pct + int(34 / max(1, total_scenes)), f"Scene {idx + 1} ready", idx + 1, "done")

    if progress_cb:
        progress_cb("assembling", 88, "Assembling 30 FPS H.264/AAC MP4 with FFmpeg…", None, None)

    concat_txt = job_work / "concat.txt"
    concat_txt.write_text("".join(f"file '{p.name}'\n" for p in scene_mp4s), encoding="utf-8")

    final_mp4 = VIDEOS_DIR / f"{job_id}.mp4"
    concat_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy",
        "-movflags", "+faststart",
        str(final_mp4),
    ]
    res = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=180, check=False)
    if res.returncode != 0 or not final_mp4.exists() or final_mp4.stat().st_size < 10_000:
        raise RuntimeError(f"FFmpeg assembly failed: {res.stderr[:400]}")

    shutil.rmtree(job_work, ignore_errors=True)
    render_seconds = round(_time.time() - t_render_start, 2)

    eng_label = ", ".join(sorted(engines_used)) if engines_used else "none"
    if audio_success_count == total_scenes and enable_tts:
        if "kokoro:" in eng_label:
            audio_mode = f"Kokoro Neural ({voice.replace('kokoro_', '').title()}, offline)"
        elif "piper:" in eng_label:
            audio_mode = f"Piper Neural ({voice.title()}, offline)"
        else:
            audio_mode = f"SAPI5 Fallback ({voice.title()}, offline)"
    elif audio_success_count > 0:
        audio_mode = f"Partial Audio ({audio_success_count}/{total_scenes})"
    else:
        audio_mode = "Silent Visual Mode"

    return {
        "video_filename": final_mp4.name,
        "video_size_bytes": final_mp4.stat().st_size,
        "duration_seconds": round(sum(actual_durations), 2),
        "render_seconds": render_seconds,
        "fps": FPS,
        "audio_mode": audio_mode,
        "audio_engine": eng_label,
        "has_audio": audio_success_count > 0,
        "scenes_rendered": total_scenes,
        "character_id": character_id,
        "calm_motion": eff_calm,
        "color_blind_safe": color_blind_safe,
        "visual_source": "Procedural 2D/2.5D motion engine (local, 30 FPS)",
    }
