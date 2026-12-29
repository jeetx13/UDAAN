"""Configuration and safe path helpers for EduMotion AI backend."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]  # D:\AI\AdaptiveLearningDemo
BACKEND_DIR = Path(__file__).resolve().parent
EDUMOTION_DIR = BACKEND_DIR.parent
CAPTAIN_SPARK_DIR = EDUMOTION_DIR / "assets" / "captain_spark"
MODELS_DIR = EDUMOTION_DIR / "models"
VOICES_DIR = MODELS_DIR / "voices"
PYTHON_EXE = ROOT_DIR / ".venv" / "Scripts" / "python.exe"

GENERATED_DIR = ROOT_DIR / "generated"
VIDEOS_DIR = GENERATED_DIR / "videos"
AUDIO_DIR = GENERATED_DIR / "audio"
JOBS_DIR = GENERATED_DIR / "jobs"
PREVIEWS_DIR = GENERATED_DIR / "previews"
LESSON_PLANS_DIR = GENERATED_DIR / "lesson_plans"
WORK_DIR = GENERATED_DIR / "work"

OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_CHAT_URL = f"{OLLAMA_BASE_URL}/api/chat"
OLLAMA_TAGS_URL = f"{OLLAMA_BASE_URL}/api/tags"
DEFAULT_MODEL = "gemma4:e2b-it-qat"

HOST = "127.0.0.1"
PORT = 8000

SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{3,80}$")

# Preserved legacy files are intentionally never written or modified.
PROTECTED_PATHS = (
    ROOT_DIR / "render.py",
    ROOT_DIR / "render_working.py",
    ROOT_DIR / "render_story_final_v3.py",
    ROOT_DIR / "videos" / "captain_spark_pizza_mission_final.mp4",
)


def ensure_dirs() -> None:
    for directory in (
        GENERATED_DIR,
        VIDEOS_DIR,
        AUDIO_DIR,
        JOBS_DIR,
        PREVIEWS_DIR,
        LESSON_PLANS_DIR,
        WORK_DIR,
        VOICES_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def validate_job_id(job_id: str) -> str:
    if not SAFE_ID_RE.match(job_id):
        raise ValueError("Invalid job identifier.")
    return job_id


def slugify(value: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return (slug[:max_len].strip("-") or "lesson")


def safe_child(base: Path, name: str) -> Path:
    resolved_base = base.resolve()
    target = (resolved_base / name).resolve()
    if resolved_base not in target.parents and target != resolved_base:
        raise ValueError("Path escapes allowed directory.")
    return target


def disk_free_gb() -> float:
    try:
        usage = shutil.disk_usage(ROOT_DIR)
        return round(usage.free / (1024 ** 3), 2)
    except Exception:
        return 0.0
