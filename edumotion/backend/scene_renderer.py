"""Universal 2D/2.5D animated motion-graphics renderer using Pillow + FFmpeg.

Renders topic-adaptive educational scenes directly to FFmpeg via rawvideo pipe
(no thousands of temp PNGs), producing H.264/AAC MP4 with real motion, captions,
per-scene preview PNGs, and zero modifications to legacy project renderers.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import BACKEND_DIR, PREVIEWS_DIR, PYTHON_EXE, VIDEOS_DIR, WORK_DIR

WIDTH = 1280
HEIGHT = 720
FPS = 15

# Subject-adaptive cinema palettes: bg_top, bg_bot, primary, secondary, accent, glow, badge_bg
PALETTES: dict[str, dict[str, Any]] = {
    "physics": {
        "bg_top": (7, 11, 26),
        "bg_bot": (13, 21, 48),
        "primary": (56, 189, 248),     # electric cyan
        "secondary": (129, 140, 248),  # indigo
        "accent": (251, 191, 36),      # amber
        "text": (241, 245, 249),
        "muted": (148, 163, 184),
        "card": (17, 25, 48, 200),
    },
    "biology": {
        "bg_top": (6, 20, 21),
        "bg_bot": (10, 34, 32),
        "primary": (52, 211, 153),     # emerald
        "secondary": (34, 211, 238),   # teal cyan
        "accent": (190, 242, 100),     # lime
        "text": (240, 253, 250),
        "muted": (148, 193, 184),
        "card": (13, 35, 36, 205),
    },
    "mathematics": {
        "bg_top": (12, 10, 28),
        "bg_bot": (24, 18, 49),
        "primary": (167, 139, 250),    # violet
        "secondary": (56, 189, 248),   # sky
        "accent": (251, 191, 36),      # gold
        "text": (245, 243, 255),
        "muted": (165, 160, 198),
        "card": (25, 20, 52, 205),
    },
    "history": {
        "bg_top": (20, 14, 14),
        "bg_bot": (36, 24, 19),
        "primary": (245, 158, 11),     # amber gold
        "secondary": (249, 115, 22),   # terracotta
        "accent": (253, 224, 71),      # parchment glow
        "text": (254, 249, 238),
        "muted": (196, 174, 148),
        "card": (42, 28, 22, 210),
    },
    "computer_science": {
        "bg_top": (6, 12, 24),
        "bg_bot": (11, 23, 42),
        "primary": (96, 165, 250),     # electric blue
        "secondary": (45, 212, 191),   # mint cyan
        "accent": (192, 132, 252),     # neon purple
        "text": (239, 246, 255),
        "muted": (148, 163, 184),
        "card": (14, 26, 48, 210),
    },
    "chemistry": {
        "bg_top": (18, 10, 28),
        "bg_bot": (28, 15, 44),
        "primary": (244, 114, 182),    # magenta pink
        "secondary": (34, 211, 238),   # cyan
        "accent": (250, 204, 21),      # solar yellow
        "text": (253, 242, 248),
        "muted": (192, 164, 186),
        "card": (32, 18, 48, 205),
    },
    "general": {
        "bg_top": (9, 12, 24),
        "bg_bot": (17, 23, 42),
        "primary": (99, 102, 241),     # indigo
        "secondary": (34, 211, 238),   # cyan
        "accent": (251, 191, 36),      # amber
        "text": (241, 245, 249),
        "muted": (148, 163, 184),
        "card": (20, 27, 48, 205),
    },
}

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_FONT_CANDIDATES = {
    "bold": ["bahnschrift.ttf", "arialbd.ttf", "calibrib.ttf"],
    "regular": ["calibri.ttf", "arial.ttf", "georgia.ttf"],
    "mono": ["consolab.ttf", "consola.ttf", "arial.ttf"],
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


def ease_out_cubic(t: float) -> float:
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


def _create_base_backdrop(pal: dict[str, Any], seed: int) -> tuple[Image.Image, list[dict[str, float]]]:
    """Generate rich atmospheric studio backdrop once per scene (cached)."""
    img = Image.new("RGB", (WIDTH, HEIGHT), pal["bg_top"])
    px = ImageDraw.Draw(img)
    top, bot = pal["bg_top"], pal["bg_bot"]
    for y in range(HEIGHT):
        f = y / HEIGHT
        col = _blend(top, bot, f)
        px.line([(0, y), (WIDTH, y)], fill=col)

    base = img.convert("RGBA")

    # Atmospheric radial glow orbs
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    rng = random.Random(seed)
    orb1_x = 920 + rng.randint(-90, 90)
    orb1_y = 320 + rng.randint(-60, 70)
    gd.ellipse((orb1_x - 360, orb1_y - 360, orb1_x + 360, orb1_y + 360), fill=rgba(pal["primary"], 58))
    gd.ellipse((-120, -140, 480, 420), fill=rgba(pal["secondary"], 38))
    gd.ellipse((520, 440, 1280, 920), fill=rgba(pal["accent"], 22))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=90))
    base = Image.alpha_composite(base, glow)

    # Subtle architectural dot/line grid
    grid = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gr = ImageDraw.Draw(grid)
    step = 48
    for x in range(0, WIDTH, step):
        gr.line([(x, 0), (x, HEIGHT)], fill=(255, 255, 255, 8))
    for y in range(0, HEIGHT, step):
        gr.line([(0, y), (WIDTH, y)], fill=(255, 255, 255, 8))
    # Subtle vignette corners
    base = Image.alpha_composite(base, grid)

    # Ambient particles metadata
    particles = []
    for _ in range(36):
        particles.append(
            {
                "x": rng.uniform(0, WIDTH),
                "y": rng.uniform(0, HEIGHT),
                "r": rng.uniform(1.2, 3.8),
                "speed": rng.uniform(8, 26),
                "phase": rng.uniform(0, math.tau),
                "tint": rng.choice((0, 1, 2)),
            }
        )
    return base, particles


def _draw_particles(draw: ImageDraw.ImageDraw, particles: list[dict[str, float]], pal: dict[str, Any], t: float) -> None:
    colors = (pal["primary"], pal["secondary"], pal["accent"])
    for p in particles:
        x = (p["x"] + math.sin(t * 0.45 + p["phase"]) * 18) % WIDTH
        y = (p["y"] - t * p["speed"] * 0.4) % HEIGHT
        alpha = int(35 + 45 * (0.5 + 0.5 * math.sin(t * 1.4 + p["phase"])))
        r = p["r"]
        c = colors[int(p["tint"])]
        draw.ellipse((x - r, y - r, x + r, y + r), fill=rgba(c, alpha))


def _fit_wrapped(text: str, width_chars: int, max_lines: int) -> list[str]:
    lines = textwrap.wrap(text, width=width_chars)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        if len(lines[-1]) > 3:
            lines[-1] = lines[-1][:-3].rstrip() + "..."
    return lines


def _smart_trim(text: str, max_chars: int) -> str:
    text = text.strip()
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars - 1].rsplit(" ", 1)[0]
    return (cut if len(cut) >= max_chars // 2 else text[: max_chars - 1]).rstrip(",;:") + "…"


def _split_caption_chunks(narration: str, max_chars: int = 110) -> list[str]:
    """Split narration into natural phrase/sentence chunks instead of cutting mid-phrase."""
    import re as _re
    sentences = [s.strip() for s in _re.split(r"(?<=[.!?])\s+", narration.strip()) if s.strip()]
    chunks: list[str] = []
    for sent in sentences:
        if len(sent) <= max_chars:
            chunks.append(sent)
            continue
        clauses = [c.strip() for c in _re.split(r"(?<=[,;:])\s+", sent) if c.strip()]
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
                words = buf.split()
                line = ""
                for w in words:
                    if not line:
                        line = w
                    elif len(line) + 1 + len(w) <= max_chars:
                        line += " " + w
                    else:
                        chunks.append(line)
                        line = w
                if line:
                    chunks.append(line)
    return chunks or [narration.strip()]


def _draw_stage_frame(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], pal: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(
        box,
        radius=26,
        fill=rgba((10, 15, 29), 145),
        outline=rgba(pal["primary"], 65),
        width=2,
    )
    # Corner accent ticks
    ln = 24
    col = rgba(pal["accent"], 170)
    draw.line([(x0 + 18, y0), (x0 + 18 + ln, y0)], fill=col, width=3)
    draw.line([(x1 - 18 - ln, y1), (x1 - 18, y1)], fill=rgba(pal["secondary"], 170), width=3)


# ---------- 12 Universal Animated Visual Motifs ----------

def _motif_orbit_gravity(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

    # Curved spacetime grid lines
    for gi in range(-5, 6):
        pts = []
        base_y = cy + gi * 32
        for k in range(25):
            px = x0 + 28 + (x1 - x0 - 56) * (k / 24)
            dx = px - cx
            dy = base_y - cy
            dist = math.sqrt(dx * dx + dy * dy) + 38
            warp = 4600 / (dist + 60)
            wy = base_y + (warp * math.sin(t * 0.9 + gi * 0.2) * 0.08) + (42 if gi >= 0 else -18) * (70 / dist) * (0.5 if gi == 0 else 1)
            pts.append((px, max(y0 + 20, min(y1 - 20, wy))))
        draw.line(pts, fill=rgba(pal["secondary"], 42), width=1)

    # Orbit rings + bodies
    for oi, (rx, ry, spd, rad, col_key) in enumerate([
        (210, 82, 0.75, 11, "secondary"),
        (150, 58, -1.15, 14, "primary"),
        (95, 36, 1.65, 8, "accent"),
    ]):
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=rgba(pal[col_key], 95), width=2)
        ang = t * spd + oi * 2.1
        # Trail
        for tr in range(1, 7):
            ta = ang - tr * 0.14 * (1 if spd > 0 else -1)
            tx = cx + rx * math.cos(ta)
            ty = cy + ry * math.sin(ta)
            draw.ellipse((tx - 4, ty - 4, tx + 4, ty + 4), fill=rgba(pal[col_key], max(15, 120 - tr * 18)))
        px = cx + rx * math.cos(ang)
        py = cy + ry * math.sin(ang)
        draw.ellipse((px - rad - 6, py - rad - 6, px + rad + 6, py + rad + 6), fill=rgba(pal[col_key], 65))
        draw.ellipse((px - rad, py - rad, px + rad, py + rad), fill=rgba(pal[col_key], 255), outline=(255, 255, 255, 200), width=2)

    # Central glowing core / body
    pulse = 1.0 + 0.08 * math.sin(t * 2.8)
    for mult, alpha in ((2.1, 30), (1.55, 60), (1.2, 110)):
        r = int(42 * mult * pulse)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgba(pal["accent"], alpha))
    draw.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=rgba(pal["accent"], 245))
    draw.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), fill=(255, 248, 220, 230))
    label = (scene.get("on_screen_text") or [scene.get("title", "")])[0][:24]
    draw.text((cx, y1 - 36), label, font=get_font(18, "mono"), fill=rgba(pal["text"], 210), anchor="mm")


def _motif_wave_energy(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cy = (y0 + y1) // 2
    left, right = x0 + 36, x1 - 36

    # Baseline axes
    draw.line([(left, cy), (right, cy)], fill=rgba(pal["muted"], 80), width=2)
    draw.line([(left, y0 + 50), (left, y1 - 70)], fill=rgba(pal["muted"], 80), width=2)

    for w_idx, (amp, freq, speed, col_key, width) in enumerate([
        (92, 0.014, 2.4, "primary", 4),
        (56, 0.022, -1.8, "secondary", 3),
        (32, 0.035, 3.2, "accent", 2),
    ]):
        pts = []
        for x in range(left, right, 6):
            y = cy + math.sin((x - left) * freq - t * speed + w_idx) * amp * (0.85 + 0.15 * math.cos(t + x * 0.005))
            pts.append((x, y))
        if len(pts) > 1:
            draw.line(pts, fill=rgba(pal[col_key], 220 if w_idx == 0 else 155), width=width)
        # Animated crest marker
        mx = left + int(((t * 95 + w_idx * 170) % max(10, right - left)))
        my = cy + math.sin((mx - left) * freq - t * speed + w_idx) * amp
        draw.ellipse((mx - 12, my - 12, mx + 12, my + 12), fill=rgba(pal[col_key], 70))
        draw.ellipse((mx - 6, my - 6, mx + 6, my + 6), fill=rgba(pal[col_key], 255))

    # Equalizer bars along bottom
    bar_count = 20
    bw = (right - left) / bar_count
    for i in range(bar_count):
        h = 10 + 26 * (0.5 + 0.5 * math.sin(t * 3.5 + i * 0.55))
        bx = left + i * bw + 4
        draw.rounded_rectangle((bx, y1 - 46 - h, bx + bw - 10, y1 - 46), radius=4, fill=rgba(pal["primary"], 130))


def _motif_flow_network(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    concepts = list(lesson.get("key_concepts") or [])
    if len(concepts) < 4:
        concepts += ["Input", "Process", "Mechanism", "Outcome"]

    nodes = [
        (x0 + int(w * 0.22), y0 + int(h * 0.30), concepts[0]),
        (x0 + int(w * 0.52), y0 + int(h * 0.22), concepts[1]),
        (x0 + int(w * 0.79), y0 + int(h * 0.38), concepts[2]),
        (x0 + int(w * 0.34), y0 + int(h * 0.72), concepts[3]),
        (x0 + int(w * 0.68), y0 + int(h * 0.72), (concepts[4] if len(concepts) > 4 else "Impact")),
    ]
    edges = [(0, 1), (1, 2), (0, 3), (3, 1), (1, 4), (3, 4), (4, 2)]

    for ei, (a, b) in enumerate(edges):
        ax, ay, _ = nodes[a]
        bx, by, _ = nodes[b]
        draw.line([(ax, ay), (bx, by)], fill=rgba(pal["primary"], 95), width=3)
        # Moving glowing packet
        u = (t * 0.55 + ei * 0.21) % 1.0
        px = ax + (bx - ax) * u
        py = ay + (by - ay) * u
        draw.ellipse((px - 10, py - 10, px + 10, py + 10), fill=rgba(pal["accent"], 80))
        draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=rgba(pal["accent"], 255))

    for ni, (nx, ny, label) in enumerate(nodes):
        pulse = 3 * math.sin(t * 2.5 + ni * 1.1)
        r = 46 + pulse
        col = pal["primary"] if ni % 2 == 0 else pal["secondary"]
        draw.ellipse((nx - r - 9, ny - r - 9, nx + r + 9, ny + r + 9), fill=rgba(col, 40))
        draw.ellipse((nx - r, ny - r, nx + r, ny + r), fill=rgba((14, 22, 42), 240), outline=rgba(col, 235), width=3)
        wrapped = _fit_wrapped(str(label), 11, 2)
        fsize = 12 if any(len(ln) >= 11 for ln in wrapped) else 13
        draw.multiline_text((nx, ny), "\n".join(wrapped), font=get_font(fsize, "bold"), fill=rgba(pal["text"], 248), anchor="mm", align="center", spacing=2)


def _motif_cycle_loop(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    radius = 148
    concepts = (lesson.get("key_concepts") or []) + ["Stage 1", "Stage 2", "Stage 3", "Stage 4"]
    labels = [_smart_trim(str(c), 18) for c in concepts[:4]]
    colors = [pal["primary"], pal["secondary"], pal["accent"], pal["primary"]]

    # Segmented glowing arcs
    for i in range(4):
        start_ang = i * 90 + 12 + t * 22
        end_ang = start_ang + 66
        draw.arc((cx - radius, cy - radius, cx + radius, cy + radius), start_ang, end_ang, fill=rgba(colors[i], 220), width=10)

    # Inner pulsing ring
    ir = 64 + 6 * math.sin(t * 2.4)
    draw.ellipse((cx - ir, cy - ir, cx + ir, cy + ir), fill=rgba(pal["primary"], 35), outline=rgba(pal["accent"], 170), width=3)
    draw.text((cx, cy - 10), "CYCLE", font=get_font(16, "mono"), fill=rgba(pal["accent"], 230), anchor="mm")
    draw.text((cx, cy + 16), lesson.get("subject", "").replace("_", " ").upper()[:12], font=get_font(13, "bold"), fill=rgba(pal["text"], 210), anchor="mm")

    # Orbiting stage pills
    for i in range(4):
        ang = math.radians(i * 90 - 90 + t * 14)
        px = cx + (radius + 30) * math.cos(ang)
        py = cy + (radius + 10) * math.sin(ang)
        pill_w = max(136, min(176, len(labels[i]) * 9 + 28))
        draw.rounded_rectangle((px - pill_w // 2, py - 21, px + pill_w // 2, py + 21), radius=12, fill=rgba((15, 23, 42), 238), outline=rgba(colors[i], 220), width=2)
        draw.text((px, py), labels[i], font=get_font(14, "bold"), fill=rgba(pal["text"], 245), anchor="mm")


def _motif_timeline_era(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cy = (y0 + y1) // 2 + 12
    left, right = x0 + 58, x1 - 58
    draw.line([(left, cy), (right, cy)], fill=rgba(pal["muted"], 100), width=4)

    prog = ease_out_cubic(min(1.0, t / 3.2))
    active_x = left + (right - left) * prog
    draw.line([(left, cy), (active_x, cy)], fill=rgba(pal["primary"], 240), width=5)

    stages = ["Origin", "Turning Point", "Expansion", "Legacy"]
    concepts = lesson.get("key_concepts") or []
    labels = [concepts[i][:15] if i < len(concepts) else stages[i] for i in range(4)]

    for i in range(4):
        nx = left + (right - left) * (i / 3)
        above = (i % 2 == 0)
        card_y = cy - 115 if above else cy + 55
        reached = active_x >= nx - 6
        col = pal["accent"] if reached else pal["muted"]
        draw.line([(nx, cy), (nx, card_y + (56 if above else 0))], fill=rgba(col, 150), width=2)
        draw.ellipse((nx - 14, cy - 14, nx + 14, cy + 14), fill=rgba(col, 70 if reached else 30))
        draw.ellipse((nx - 8, cy - 8, nx + 8, cy + 8), fill=rgba(col, 255))
        draw.rounded_rectangle((nx - 66, card_y, nx + 66, card_y + 56), radius=12, fill=rgba((18, 24, 42), 230), outline=rgba(col, 190 if reached else 80), width=2)
        draw.text((nx, card_y + 18), f"0{i + 1}", font=get_font(12, "mono"), fill=rgba(col, 220), anchor="mm")
        draw.text((nx, card_y + 39), labels[i], font=get_font(13, "bold"), fill=rgba(pal["text"], 240), anchor="mm")


def _motif_bars_comparison(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    base_y = y1 - 76
    top_y = y0 + 78
    chart_h = base_y - top_y
    left, right = x0 + 60, x1 - 50

    for gi in range(5):
        gy = base_y - chart_h * (gi / 4)
        draw.line([(left, gy), (right, gy)], fill=rgba(pal["muted"], 45), width=1)

    concepts = list(lesson.get("key_concepts") or []) + ["Step A", "Step B", "Step C", "Step D"]
    heights = [0.42, 0.78, 0.58, 0.92]
    colors = [pal["secondary"], pal["primary"], pal["accent"], pal["primary"]]
    grow = ease_out_cubic(min(1.0, t / 2.2))
    gap = (right - left) / 4

    for i in range(4):
        bx = left + i * gap + 18
        bw = gap - 36
        bh = chart_h * heights[i] * grow * (0.94 + 0.06 * math.sin(t * 2.0 + i))
        by = base_y - bh
        base_col = colors[i]
        cap_col = _blend(base_col, (255, 255, 255), 0.28)
        draw.rounded_rectangle((bx, by, bx + bw, base_y), radius=12, fill=rgba(base_col, 230))
        draw.rounded_rectangle((bx, by, bx + bw, min(base_y, by + 16)), radius=12, fill=rgba(cap_col, 235))
        draw.text((bx + bw / 2, by - 16), f"0{i + 1}", font=get_font(14, "mono"), fill=rgba(pal["text"], 225), anchor="mm")
        lbl_lines = _fit_wrapped(str(concepts[i]), 11, 2)
        draw.multiline_text((bx + bw / 2, base_y + 28), "\n".join(lbl_lines), font=get_font(13, "bold"), fill=rgba(pal["muted"], 235), anchor="mm", align="center", spacing=2)


def _motif_cell_micro(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

    # Outer organic membrane ring (breathing polygons)
    pts = []
    for k in range(48):
        ang = k / 48 * math.tau
        rad = 152 + 12 * math.sin(ang * 5 + t * 1.4) + 7 * math.cos(ang * 3 - t * 1.1)
        pts.append((cx + rad * math.cos(ang), cy + rad * 0.88 * math.sin(ang)))
    draw.polygon(pts, fill=rgba(pal["primary"], 35), outline=rgba(pal["primary"], 210), width=5)

    # Floating organelles / atomic shells
    for i in range(6):
        ang = i * (math.tau / 6) + t * 0.35
        rr = 82 + 14 * math.sin(t * 1.6 + i)
        ox = cx + rr * math.cos(ang)
        oy = cy + rr * 0.78 * math.sin(ang)
        col = pal["secondary"] if i % 2 == 0 else pal["accent"]
        draw.ellipse((ox - 24, oy - 16, ox + 24, oy + 16), fill=rgba(col, 85), outline=rgba(col, 230), width=2)
        draw.ellipse((ox - 8, oy - 6, ox + 8, oy + 6), fill=rgba(col, 220))

    # Central nucleus
    nr = 44 + 4 * math.sin(t * 2.1)
    draw.ellipse((cx - nr - 12, cy - nr - 12, cx + nr + 12, cy + nr + 12), fill=rgba(pal["accent"], 45))
    draw.ellipse((cx - nr, cy - nr, cx + nr, cy + nr), fill=rgba(pal["secondary"], 165), outline=rgba(pal["text"], 220), width=3)
    draw.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=rgba(pal["accent"], 230))


def _motif_prism_spectrum(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

    # Incoming white beam (glow drawn first, crisp bright core second)
    beam_y = cy + int(math.sin(t * 1.6) * 8)
    draw.line([(x0 + 28, beam_y + 20), (cx - 48, cy)], fill=rgba(pal["primary"], 130), width=18)
    draw.line([(x0 + 28, beam_y + 20), (cx - 48, cy)], fill=(255, 255, 255, 245), width=7)

    # Dispersed rainbow / energy rays (glow underneath, radiant core on top)
    ray_colors = [
        (248, 113, 113),
        (251, 146, 60),
        (250, 204, 21),
        (52, 211, 153),
        (56, 189, 248),
        (167, 139, 250),
    ]
    for ri, col in enumerate(ray_colors):
        spread = (ri - 2.5) * 34 + math.sin(t * 2.0 + ri * 0.4) * 5
        draw.line([(cx + 42, cy - 8 + ri * 4), (x1 - 28, cy + spread)], fill=rgba(col, 85), width=22)
        draw.line([(cx + 42, cy - 8 + ri * 4), (x1 - 28, cy + spread)], fill=rgba(col, 240), width=9)

    # Glowing triangle prism
    tri = [(cx, cy - 115), (cx - 108, cy + 90), (cx + 108, cy + 90)]
    draw.polygon(tri, fill=rgba(pal["primary"], 55), outline=(255, 255, 255, 235), width=4)
    inner = [(cx, cy - 72), (cx - 66, cy + 62), (cx + 66, cy + 62)]
    draw.polygon(inner, fill=rgba(pal["secondary"], 35), outline=rgba(pal["primary"], 180), width=2)


def _motif_code_logic(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    pad = 32
    wx0, wy0, wx1, wy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    draw.rounded_rectangle((wx0, wy0, wx1, wy1), radius=16, fill=(8, 13, 24, 240), outline=rgba(pal["primary"], 150), width=2)
    # Window dots
    for di, dc in enumerate(((248, 113, 113), (251, 191, 36), (52, 211, 153))):
        draw.ellipse((wx0 + 18 + di * 22, wy0 + 16, wx0 + 30 + di * 22, wy0 + 28), fill=rgba(dc, 220))
    draw.line([(wx0, wy0 + 42), (wx1, wy0 + 42)], fill=rgba(pal["muted"], 50), width=1)

    concept = (lesson.get("key_concepts") or ["concept"])[0].lower().replace(" ", "_")[:14]
    code_lines = [
        f"function explain_{concept}(input):",
        "    state = initialize(input)",
        "    for step in core_pipeline:",
        "        state = transform(state, step)",
        "    if check_insight(state):",
        "        return verify(state)",
        "    return iterate(state)",
    ]
    active_line = int(t * 1.4) % len(code_lines)
    for li, line in enumerate(code_lines):
        ly = wy0 + 68 + li * 42
        if li == active_line:
            draw.rounded_rectangle((wx0 + 14, ly - 8, wx1 - 14, ly + 26), radius=8, fill=rgba(pal["primary"], 52))
            draw.rectangle((wx0 + 14, ly - 8, wx0 + 19, ly + 26), fill=rgba(pal["accent"], 255))
        draw.text((wx0 + 28, ly + 9), f"{li + 1}", font=get_font(16, "mono"), fill=rgba(pal["muted"], 140), anchor="lm")
        draw.text((wx0 + 60, ly + 9), line, font=get_font(16, "mono"), fill=rgba(pal["text"] if li == active_line else pal["secondary"], 240), anchor="lm")


def _motif_thinking_pause(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    for ri in range(3):
        phase = (t * 0.65 + ri * 0.33) % 1.0
        r = 62 + phase * 125
        alpha = int((1.0 - phase) * 180)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=rgba(pal["accent"], alpha), width=3)

    draw.ellipse((cx - 72, cy - 72, cx + 72, cy + 72), fill=rgba(pal["primary"], 55), outline=rgba(pal["accent"], 240), width=4)
    draw.text((cx, cy - 4), "?", font=get_font(86, "bold"), fill=rgba(pal["accent"], 255), anchor="mm")

    prompt = "PAUSE & THINK"
    draw.text((cx, y1 - 44), prompt, font=get_font(18, "mono"), fill=rgba(pal["text"], 230), anchor="mm")


def _motif_recap_cards(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    items = (lesson.get("recap") or scene.get("on_screen_text") or ["Key takeaway"])[:3]
    card_h = 92
    gap = 20
    total_h = len(items) * card_h + (len(items) - 1) * gap
    start_y = (y0 + y1 - total_h) // 2

    for i, item in enumerate(items):
        appear = ease_out_cubic(min(1.0, max(0.0, (t - i * 0.6) / 0.8)))
        slide = int((1.0 - appear) * 40)
        cy0 = start_y + i * (card_h + gap) + slide
        alpha = int(230 * appear)
        draw.rounded_rectangle(
            (x0 + 36, cy0, x1 - 36, cy0 + card_h),
            radius=16,
            fill=rgba((18, 26, 48), alpha),
            outline=rgba(pal["primary"] if i % 2 == 0 else pal["accent"], alpha),
            width=2,
        )
        draw.ellipse((x0 + 58, cy0 + 28, x0 + 94, cy0 + 64), fill=rgba(pal["accent"], alpha))
        draw.text((x0 + 76, cy0 + 46), f"{i + 1}", font=get_font(20, "bold"), fill=(10, 14, 24, alpha), anchor="mm")
        wrapped = _fit_wrapped(str(item), 38, 2)
        draw.multiline_text((x0 + 114, cy0 + 20), "\n".join(wrapped), font=get_font(17, "regular"), fill=rgba(pal["text"], alpha), spacing=6)


def _motif_quiz_card(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], t: float, pal: dict[str, Any], scene: dict[str, Any], lesson: dict[str, Any]) -> None:
    x0, y0, x1, y1 = box
    qc = lesson.get("quick_check") or {}
    question = str(qc.get("question") or scene.get("narration") or "Quick Check!")
    options = list(qc.get("options") or [])[:3]

    q_lines = _fit_wrapped(question, 40, 3)
    draw.text((x0 + 40, y0 + 34), "QUICK CHECK", font=get_font(15, "mono"), fill=rgba(pal["accent"], 240))
    draw.multiline_text((x0 + 40, y0 + 66), "\n".join(q_lines), font=get_font(22, "bold"), fill=rgba(pal["text"], 250), spacing=6)

    opt_y = y0 + 178
    letters = ["A", "B", "C"]
    for i, opt in enumerate(options):
        appear = ease_out_cubic(min(1.0, max(0.0, (t - 0.35 - i * 0.35) / 0.6)))
        oy = opt_y + i * 74
        alpha = int(240 * appear)
        pulse = 0.5 + 0.5 * math.sin(t * 2.4 + i)
        border = pal["primary"] if i != 0 else _blend(pal["primary"], pal["accent"], pulse * 0.35)
        draw.rounded_rectangle(
            (x0 + 36, oy, x1 - 36, oy + 58),
            radius=14,
            fill=rgba((17, 25, 46), alpha),
            outline=rgba(border, alpha),
            width=2,
        )
        draw.rounded_rectangle((x0 + 48, oy + 11, x0 + 84, oy + 47), radius=8, fill=rgba(pal["secondary"], alpha))
        draw.text((x0 + 66, oy + 29), letters[i], font=get_font(18, "bold"), fill=(8, 12, 24, alpha), anchor="mm")
        opt_txt = _fit_wrapped(str(opt), 34, 1)[0]
        draw.text((x0 + 102, oy + 29), opt_txt, font=get_font(18, "regular"), fill=rgba(pal["text"], alpha), anchor="lm")


MOTIF_DRAWERS = {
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
    particles: list[dict[str, float]],
    pal: dict[str, Any],
    scene: dict[str, Any],
    lesson: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    local_t: float,
    duration: float,
) -> Image.Image:
    """Compose one 1280x720 RGB animated frame for the given scene & timestamp."""
    frame = base_bg.copy()
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    _draw_particles(draw, particles, pal, local_t)

    # Top chrome bar: Lesson title + EduMotion AI badge + scene pill
    draw.text((54, 40), _smart_trim(lesson.get("title", "EduMotion AI"), 68), font=get_font(17, "bold"), fill=rgba(pal["muted"], 225), anchor="lm")
    draw.rounded_rectangle((WIDTH - 210, 22, WIDTH - 54, 58), radius=18, fill=rgba((18, 25, 46), 190), outline=rgba(pal["primary"], 110), width=1)
    draw.text((WIDTH - 132, 40), f"SCENE {scene_idx + 1} / {total_scenes}", font=get_font(14, "mono"), fill=rgba(pal["primary"], 245), anchor="mm")

    # Left editorial text block
    enter = ease_out_cubic(min(1.0, local_t / 0.75))
    y_shift = int((1.0 - enter) * 26)
    alpha_txt = int(255 * enter)

    stype = scene.get("scene_type", "concept").upper()
    badge_w = max(110, len(stype) * 11 + 36)
    draw.rounded_rectangle((54, 108 + y_shift, 54 + badge_w, 140 + y_shift), radius=10, fill=rgba(pal["primary"], int(55 * enter)), outline=rgba(pal["primary"], int(190 * enter)), width=1)
    draw.text((54 + badge_w // 2, 124 + y_shift), stype, font=get_font(13, "mono"), fill=rgba(pal["primary"], alpha_txt), anchor="mm")

    title_lines = _fit_wrapped(scene.get("title", "Scene"), 18, 3)
    draw.multiline_text((54, 162 + y_shift), "\n".join(title_lines), font=get_font(44, "bold"), fill=rgba(pal["text"], alpha_txt), spacing=8)

    # On-screen key phrases (staggered reveal)
    phrases = (scene.get("on_screen_text") or [])[:3]
    py = 162 + y_shift + len(title_lines) * 52 + 24
    for pi, phrase in enumerate(phrases):
        p_in = ease_out_cubic(min(1.0, max(0.0, (local_t - 0.35 - pi * 0.32) / 0.6)))
        if p_in <= 0.02:
            continue
        pa = int(235 * p_in)
        px_shift = int((1.0 - p_in) * 18)
        draw.ellipse((58 + px_shift, py + 7, 68 + px_shift, py + 17), fill=rgba(pal["accent"], pa))
        p_lines = _fit_wrapped(str(phrase), 34, 2)
        draw.multiline_text((82 + px_shift, py - 2), "\n".join(p_lines), font=get_font(22, "regular"), fill=rgba(pal["muted"], pa), spacing=4)
        py += len(p_lines) * 30 + 16

    # Optional highlighted key fact chip
    fact = scene.get("key_fact", "").strip()
    if fact and py < 485:
        f_in = ease_out_cubic(min(1.0, max(0.0, (local_t - 1.0) / 0.7)))
        if f_in > 0.05:
            fa = int(245 * f_in)
            fw = min(480, max(220, len(fact) * 11 + 44))
            draw.rounded_rectangle((54, 498, 54 + fw, 544), radius=12, fill=rgba(pal["accent"], int(38 * f_in)), outline=rgba(pal["accent"], int(165 * f_in)), width=1)
            draw.text((74, 521), fact[:42], font=get_font(17, "mono"), fill=rgba(pal["accent"], fa), anchor="lm")

    # Right visual stage (animated motif)
    stage_box = (590, 96, 1226, 560)
    _draw_stage_frame(draw, stage_box, pal)
    motif_name = scene.get("visual_motif", "flow_network")
    drawer = MOTIF_DRAWERS.get(motif_name, _motif_flow_network)
    drawer(draw, stage_box, local_t, pal, scene, lesson)

    # Bottom caption glass bar (natural sentence/clause chunks synced across scene duration)
    narration = str(scene.get("narration") or "").strip()
    if narration:
        chunks = _split_caption_chunks(narration, max_chars=105)
        if chunks:
            ratio = max(0.0, min(0.999, local_t / max(0.1, duration)))
            caption = chunks[int(ratio * len(chunks))]
            draw.rounded_rectangle((54, 588, WIDTH - 54, 668), radius=18, fill=rgba((6, 10, 20), 215), outline=rgba((255, 255, 255), 32), width=1)
            cap_lines = _fit_wrapped(caption, 76, 2)
            draw.multiline_text((WIDTH // 2, 628), "\n".join(cap_lines), font=get_font(21, "regular"), fill=rgba(pal["text"], 248), anchor="mm", align="center", spacing=4)

    # Overall video progress rail along the bottom edge
    draw.rectangle((0, HEIGHT - 8, WIDTH, HEIGHT), fill=(255, 255, 255, 24))
    global_prog = (scene_idx + min(1.0, local_t / max(0.1, duration))) / max(1, total_scenes)
    draw.rectangle((0, HEIGHT - 8, int(WIDTH * global_prog), HEIGHT), fill=rgba(pal["primary"], 235))
    draw.text((WIDTH - 54, HEIGHT - 22), "EduMotion AI", font=get_font(12, "mono"), fill=rgba(pal["muted"], 140), anchor="rm")

    composed = Image.alpha_composite(frame, overlay).convert("RGB")

    # Gentle Ken Burns zoom + smooth fade in/out dip to deep backdrop
    zoom = 1.0 + 0.032 * ease_in_out(min(1.0, local_t / max(0.1, duration)))
    if zoom > 1.001:
        zw, zh = int(WIDTH * zoom), int(HEIGHT * zoom)
        # Fast bilinear crop-zoom centered slightly toward visual stage
        crop_w, crop_h = int(WIDTH / zoom), int(HEIGHT / zoom)
        cx_off = int((WIDTH - crop_w) * 0.52)
        cy_off = int((HEIGHT - crop_h) * 0.48)
        composed = composed.crop((cx_off, cy_off, cx_off + crop_w, cy_off + crop_h)).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)

    fade_len = min(0.45, duration * 0.18)
    fade = 1.0
    if local_t < fade_len:
        fade = local_t / fade_len
    elif local_t > duration - fade_len:
        fade = max(0.0, (duration - local_t) / fade_len)
    if fade < 0.995:
        bg_fade = Image.new("RGB", (WIDTH, HEIGHT), pal["bg_top"])
        composed = Image.blend(bg_fade, composed, max(0.0, min(1.0, fade)))

    return composed


def _generate_scene_tts(text: str, wav_path: Path, voice: str, text_file: Path) -> float | None:
    """Invoke isolated tts_worker.py subprocess so COM never hangs."""
    text_file.write_text(text, encoding="utf-8")
    worker = BACKEND_DIR / "tts_worker.py"
    py = str(PYTHON_EXE) if PYTHON_EXE.exists() else "python"
    try:
        proc = subprocess.run(
            [py, str(worker), "--text-file", str(text_file), "--out", str(wav_path), "--voice", voice, "--rate", "162"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 200:
            data = json.loads(proc.stdout.strip().splitlines()[-1])
            return float(data.get("duration", 0.0)) or None
    except Exception:
        return None
    return None


def _encode_scene_mp4(
    out_mp4: Path,
    audio_wav: Path | None,
    duration: float,
    base_bg: Image.Image,
    particles: list[dict[str, float]],
    pal: dict[str, Any],
    scene: dict[str, Any],
    lesson: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    preview_path: Path,
) -> None:
    total_frames = max(12, int(round(duration * FPS)))
    preview_frame_idx = min(total_frames - 1, max(1, int(total_frames * 0.45)))

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "pipe:0",
    ]
    if audio_wav and audio_wav.exists():
        af = f"apad,afade=t=in:st=0:d=0.12,afade=t=out:st={max(0.1, duration - 0.28):.2f}:d=0.25"
        cmd += ["-i", str(audio_wav), "-af", af]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]

    cmd += [
        "-t", f"{duration:.3f}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for fi in range(total_frames):
            local_t = fi / float(FPS)
            frame = render_frame(base_bg, particles, pal, scene, lesson, scene_idx, total_scenes, local_t, duration)
            if fi == preview_frame_idx:
                preview_path.parent.mkdir(parents=True, exist_ok=True)
                frame.save(preview_path, "PNG", optimize=True)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait(timeout=180)
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed encoding scene {scene_idx + 1}: {stderr[:400]}")
    finally:
        if proc.poll() is None:
            proc.kill()


def render_lesson_video(
    job_id: str,
    lesson: dict[str, Any],
    enable_tts: bool = True,
    voice: str = "zira",
    progress_cb: Callable[[str, int, str, int | None, str | None], None] | None = None,
) -> dict[str, Any]:
    """Render full animated lesson MP4 into generated/videos/<job_id>.mp4.

    Returns dict with video_path, duration_seconds, audio_mode, scenes_rendered, preview_count.
    """
    subject = str(lesson.get("subject") or "general")
    pal = PALETTES.get(subject, PALETTES["general"])
    scenes = lesson["scenes"]
    total_scenes = len(scenes)

    job_work = WORK_DIR / job_id
    job_preview = PREVIEWS_DIR / job_id
    job_work.mkdir(parents=True, exist_ok=True)
    job_preview.mkdir(parents=True, exist_ok=True)

    scene_mp4s: list[Path] = []
    audio_durations: list[float | None] = []
    audio_success_count = 0

    # Stage 1: Generate optional local TTS narration per scene
    for idx, scene in enumerate(scenes):
        if enable_tts:
            pct = 26 + int((idx / max(1, total_scenes)) * 18)
            if progress_cb:
                progress_cb("narration", pct, f"Generating voiceover for scene {idx + 1}/{total_scenes}…", idx + 1, "narrating")
            wav_path = job_work / f"scene_{idx + 1}.wav"
            txt_path = job_work / f"scene_{idx + 1}.txt"
            dur = _generate_scene_tts(scene["narration"], wav_path, voice, txt_path)
            if dur:
                audio_success_count += 1
                audio_durations.append(dur)
            else:
                audio_durations.append(None)
        else:
            audio_durations.append(None)

    # Stage 2: Render animated frames + encode each scene MP4
    actual_durations: list[float] = []
    for idx, scene in enumerate(scenes):
        pct = 46 + int((idx / max(1, total_scenes)) * 40)
        if progress_cb:
            progress_cb("rendering", pct, f"Animating scene {idx + 1}/{total_scenes}: {scene['title']}", idx + 1, "rendering")

        seed_src = f"{job_id}-{idx}-{scene.get('title', '')}".encode("utf-8")
        seed = int(hashlib.sha256(seed_src).hexdigest()[:8], 16)
        base_bg, particles = _create_base_backdrop(pal, seed)

        tts_dur = audio_durations[idx]
        if tts_dur is not None:
            scene_dur = max(5.0, tts_dur + 0.75)
        else:
            scene_dur = max(6.0, float(scene.get("duration_seconds", 10)))
        actual_durations.append(round(scene_dur, 2))
        scene["actual_duration_seconds"] = round(scene_dur, 2)
        scene["has_audio"] = tts_dur is not None

        wav_path = (job_work / f"scene_{idx + 1}.wav") if tts_dur is not None else None
        out_mp4 = job_work / f"scene_{idx + 1}.mp4"
        preview_png = job_preview / f"scene_{idx + 1}.png"

        _encode_scene_mp4(
            out_mp4=out_mp4,
            audio_wav=wav_path,
            duration=scene_dur,
            base_bg=base_bg,
            particles=particles,
            pal=pal,
            scene=scene,
            lesson=lesson,
            scene_idx=idx,
            total_scenes=total_scenes,
            preview_path=preview_png,
        )
        scene_mp4s.append(out_mp4)
        if progress_cb:
            progress_cb("rendering", pct + int(40 / max(1, total_scenes)), f"Scene {idx + 1} ready", idx + 1, "done")

    # Stage 3: Concatenate into final playable MP4 in generated/videos/
    if progress_cb:
        progress_cb("assembling", 90, "Assembling final H.264 MP4 with FFmpeg…", None, None)

    concat_txt = job_work / "concat.txt"
    concat_lines = [f"file '{p.name}'\n" for p in scene_mp4s]
    concat_txt.write_text("".join(concat_lines), encoding="utf-8")

    final_mp4 = VIDEOS_DIR / f"{job_id}.mp4"
    concat_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy",
        "-movflags", "+faststart",
        str(final_mp4),
    ]
    res = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=120, check=False)
    if res.returncode != 0 or not final_mp4.exists() or final_mp4.stat().st_size < 1000:
        raise RuntimeError(f"FFmpeg assembly failed: {res.stderr[:400]}")

    # Clean up heavy temp work files while keeping previews and final MP4
    shutil.rmtree(job_work, ignore_errors=True)

    if audio_success_count == total_scenes and enable_tts:
        audio_mode = f"Local SAPI5 Narration ({voice.title()})"
    elif audio_success_count > 0:
        audio_mode = f"Partial Narration ({audio_success_count}/{total_scenes} scenes)"
    else:
        audio_mode = "Silent Visual Mode (No Narration)"

    total_duration = round(sum(actual_durations), 2)
    file_size = final_mp4.stat().st_size

    return {
        "video_filename": final_mp4.name,
        "video_size_bytes": file_size,
        "duration_seconds": total_duration,
        "audio_mode": audio_mode,
        "has_audio": audio_success_count > 0,
        "scenes_rendered": total_scenes,
    }
