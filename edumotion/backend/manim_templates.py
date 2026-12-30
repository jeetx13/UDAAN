"""Safe, data-only Manim templates for maths & physics (Phase 4).

SECURITY: The AI model supplies ONLY validated numeric parameters inside JSON.
Model-written Python code is NEVER executed (zero eval/exec).
If Manim is not installed in the environment, `manim_available()` returns False
and the main Pillow procedural renderer handles the scene cleanly.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

from config import PYTHON_EXE, WORK_DIR

VALID_TEMPLATES = ("quadratic_graph", "sine_wave", "vector_addition")


def manim_available() -> bool:
    try:
        res = subprocess.run(
            [str(PYTHON_EXE) if PYTHON_EXE.exists() else sys.executable, "-c", "import manim"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        return res.returncode == 0
    except Exception:
        return False


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(f):
        return default
    return max(lo, min(hi, f))


def validate_manim_params(template: str, raw: dict[str, Any] | None) -> dict[str, float]:
    """Validate strictly numeric parameters for a fixed Manim template."""
    d = raw if isinstance(raw, dict) else {}
    if template == "quadratic_graph":
        return {
            "a": _clamp_float(d.get("a"), -5.0, 5.0, 1.0),
            "b": _clamp_float(d.get("b"), -10.0, 10.0, 0.0),
            "c": _clamp_float(d.get("c"), -10.0, 10.0, 0.0),
        }
    if template == "sine_wave":
        return {
            "amplitude": _clamp_float(d.get("amplitude"), 0.3, 3.0, 1.5),
            "frequency": _clamp_float(d.get("frequency"), 0.5, 4.0, 1.0),
            "phase": _clamp_float(d.get("phase"), -3.14, 3.14, 0.0),
        }
    if template == "vector_addition":
        return {
            "ax": _clamp_float(d.get("ax"), -4.0, 4.0, 2.0),
            "ay": _clamp_float(d.get("ay"), -3.0, 3.0, 1.0),
            "bx": _clamp_float(d.get("bx"), -4.0, 4.0, 1.5),
            "by": _clamp_float(d.get("by"), -3.0, 3.0, 2.0),
        }
    raise ValueError(f"Unsupported Manim template: {template}")


# Static, reviewed Python script invoked with JSON numeric params file (never interpolated with LLM code!)
_TEMPLATE_RUNNER = r'''
import json, math, sys
from pathlib import Path
from manim import (
    Axes, Create, FadeIn, Scene, Text, VGroup, Arrow, Dot,
    BLUE, YELLOW, GREEN, RED, WHITE, ORIGIN, config,
)

cfg_path = Path(sys.argv[1])
cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
tpl = cfg["template"]
params = cfg["params"]
out_file = cfg["out_file"]
dur = float(cfg.get("duration", 6.0))

config.pixel_width = 1280
config.pixel_height = 720
config.frame_rate = 30
config.background_color = "#111116"
config.media_dir = str(Path(out_file).parent / "manim_media")
config.output_file = Path(out_file).name
config.verbosity = "ERROR"

class DataDrivenScene(Scene):
    def construct(self):
        title = Text(str(cfg.get("title", tpl.replace("_", " ").title()))[:44], font_size=32, color=WHITE).to_edge((0, 1, 0), buff=0.45)
        self.play(FadeIn(title), run_time=0.6)
        if tpl == "quadratic_graph":
            a, b, c = params["a"], params["b"], params["c"]
            axes = Axes(x_range=[-4, 4, 1], y_range=[-4, 8, 2], x_length=8.5, y_length=4.6, tips=False).shift((0, -0.3, 0))
            graph = axes.plot(lambda x: max(-4, min(8, a * x * x + b * x + c)), color=YELLOW)
            lbl = Text(f"y = {a:.1f}x^2 + {b:.1f}x + {c:.1f}", font_size=26, color=YELLOW).next_to(axes, (0, 1, 0), buff=0.15)
            self.play(Create(axes), run_time=0.9)
            self.play(Create(graph), FadeIn(lbl), run_time=1.8)
        elif tpl == "sine_wave":
            amp, freq, ph = params["amplitude"], params["frequency"], params["phase"]
            axes = Axes(x_range=[0, 6.28, 1], y_range=[-3.5, 3.5, 1], x_length=9.2, y_length=4.4, tips=False).shift((0, -0.3, 0))
            graph = axes.plot(lambda x: amp * math.sin(freq * x + ph), color=BLUE)
            lbl = Text(f"y = {amp:.1f} sin({freq:.1f}x + {ph:.1f})", font_size=26, color=BLUE).next_to(axes, (0, 1, 0), buff=0.15)
            self.play(Create(axes), run_time=0.8)
            self.play(Create(graph), FadeIn(lbl), run_time=1.9)
        else:  # vector_addition
            ax, ay, bx, by = params["ax"], params["ay"], params["bx"], params["by"]
            axes = Axes(x_range=[-5, 6, 1], y_range=[-4, 5, 1], x_length=8.6, y_length=4.6, tips=False).shift((0, -0.3, 0))
            va = Arrow(axes.c2p(0, 0), axes.c2p(ax, ay), buff=0, color=BLUE)
            vb = Arrow(axes.c2p(ax, ay), axes.c2p(ax + bx, ay + by), buff=0, color=GREEN)
            vr = Arrow(axes.c2p(0, 0), axes.c2p(ax + bx, ay + by), buff=0, color=YELLOW)
            self.play(Create(axes), run_time=0.7)
            self.play(Create(va), run_time=0.9)
            self.play(Create(vb), run_time=0.9)
            self.play(Create(vr), run_time=1.0)
        self.wait(max(0.5, dur - 3.6))

DataDrivenScene().render()
'''


def render_manim_clip(
    template: str,
    raw_params: dict[str, Any] | None,
    title: str,
    duration: float,
    out_mp4: Path,
) -> dict[str, Any]:
    """Render a safe data-only Manim template clip. Returns {ok, path, error}."""
    if template not in VALID_TEMPLATES:
        return {"ok": False, "error": f"Unknown Manim template '{template}'"}
    if not manim_available():
        return {"ok": False, "error": "Manim is not installed in .venv; using Pillow renderer fallback."}

    params = validate_manim_params(template, raw_params)
    job_dir = WORK_DIR / "manim_jobs"
    job_dir.mkdir(parents=True, exist_ok=True)
    runner = job_dir / "_template_runner.py"
    runner.write_text(_TEMPLATE_RUNNER, encoding="utf-8")
    cfg_file = job_dir / f"{out_mp4.stem}.json"
    cfg_file.write_text(
        json.dumps({"template": template, "params": params, "title": title, "duration": duration, "out_file": str(out_mp4)}),
        encoding="utf-8",
    )

    py = str(PYTHON_EXE) if PYTHON_EXE.exists() else sys.executable
    try:
        res = subprocess.run([py, str(runner), str(cfg_file)], capture_output=True, text=True, timeout=120, check=False)
        if res.returncode != 0:
            return {"ok": False, "error": (res.stderr or res.stdout)[-400:]}
        # Manim saves inside media_dir/videos/...
        media_dir = out_mp4.parent / "manim_media"
        candidates = sorted(media_dir.rglob(out_mp4.name), key=lambda p: p.stat().st_mtime, reverse=True) if media_dir.exists() else []
        if candidates and candidates[0].exists() and candidates[0].stat().st_size > 10_000:
            out_mp4.write_bytes(candidates[0].read_bytes())
            return {"ok": True, "path": str(out_mp4), "params": params}
        return {"ok": False, "error": "Manim completed without producing expected MP4."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
