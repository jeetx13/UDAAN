"""Lightweight offline-first HTTP API server for EduMotion AI.

Uses only Python stdlib + local installed packages. Binds to 127.0.0.1 only,
restricts CORS strictly to localhost dev/app origins, serializes renders
through a single-worker FIFO queue, and enforces safe job-ID validation with
zero arbitrary filesystem access.
"""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from age_profiles import clamp_age, get_age_profile, list_age_profiles
from characters import create_custom_character, list_characters
from config import (
    AUDIO_DIR,
    BACKEND_DIR,
    DEFAULT_MODEL,
    HOST,
    JOBS_DIR,
    PORT,
    PREVIEWS_DIR,
    PYTHON_EXE,
    VIDEOS_DIR,
    WORK_DIR,
    disk_free_gb,
    ensure_dirs,
    safe_child,
    slugify,
    validate_job_id,
)
from indic_text import SUPPORTED_LANGUAGES, shaping_status
from lesson_generator import (
    MathVerificationBlockedError,
    _call_ollama,
    _extract_json_object,
    check_ollama,
    generate_lesson_plan,
)
from lesson_library import (
    approve_library_lesson,
    edit_library_lesson,
    find_approved_lesson,
    get_library_lesson,
    list_library_lessons,
    revoke_library_approval,
    save_library_lesson,
)
from manim_templates import manim_available
from pronunciation_dict import load_pronunciation_dict, save_pronunciation_dict
from qa_checker import run_qa_checks
from render_queue import SingleRenderQueue
from scene_renderer import render_lesson_video
from teacher_auth import (
    PinInvalidError,
    PinLockedError,
    PinNotConfiguredError,
    TeacherPinError,
    get_pin_status,
    set_teacher_pin,
    verify_teacher_pin,
)

ALLOWED_CORS_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:4173",
    "http://localhost:4173",
}

_JOBS_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}


def _job_file(job_id: str) -> Path:
    return safe_child(JOBS_DIR, f"{validate_job_id(job_id)}.json")


def _save_job(job: dict[str, Any]) -> None:
    job_id = job["id"]
    with _JOBS_LOCK:
        _JOBS[job_id] = job
        snapshot = json.loads(json.dumps(job))
    _job_file(job_id).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _load_existing_jobs() -> None:
    ensure_dirs()
    for p in sorted(JOBS_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            jid = validate_job_id(str(data.get("id", "")))
            if data.get("status") in ("queued", "running"):
                data["status"] = "failed"
                data["error"] = "Generation was interrupted by a server restart."
            _JOBS[jid] = data
        except Exception:
            continue


def _public_job_view(job: dict[str, Any]) -> dict[str, Any]:
    jid = job["id"]
    video_file = VIDEOS_DIR / f"{jid}.mp4"
    has_video = video_file.exists() and video_file.stat().st_size > 1000
    view = json.loads(json.dumps(job))
    if view.get("status") == "running" and view.get("created_at"):
        try:
            started_dt = datetime.fromisoformat(view["created_at"])
            view["elapsed_seconds"] = round(max(0.0, (datetime.now() - started_dt).total_seconds()), 1)
        except Exception:
            pass
    view["video_url"] = f"/api/media/{jid}/video.mp4" if has_video else None
    view["download_url"] = f"/api/media/{jid}/video.mp4?download=1" if has_video else None
    lesson = view.get("lesson")
    if lesson and isinstance(lesson.get("scenes"), list):
        for s in lesson["scenes"]:
            num = s.get("scene_number")
            preview = PREVIEWS_DIR / jid / f"scene_{num}.png"
            s["preview_url"] = f"/api/media/{jid}/scene/{num}.png" if preview.exists() else None
    first_thumb = PREVIEWS_DIR / jid / "scene_1.png"
    view["thumbnail_url"] = f"/api/media/{jid}/scene/1.png" if first_thumb.exists() else None
    cs_path = PREVIEWS_DIR / jid / "contact_sheet.png"
    view["contact_sheet_url"] = f"/api/media/{jid}/contact_sheet.png" if cs_path.exists() else None
    return view


def _run_pipeline(job_id: str) -> None:
    started = time.time()

    def update(stage: str, progress: int, message: str, scene_num: int | None = None, scene_state: str | None = None) -> None:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if not job:
                return
            job["stage"] = stage
            job["progress"] = max(job.get("progress", 0), min(100, progress))
            job["message"] = message
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job["updated_at"] = datetime.now().isoformat(timespec="seconds")
            if scene_num is not None and scene_state is not None:
                job.setdefault("scene_states", {})[str(scene_num)] = scene_state
            logs = job.setdefault("logs", [])
            if not logs or logs[-1].get("message") != message:
                logs.append({"time": datetime.now().strftime("%H:%M:%S"), "stage": stage, "message": message})
                if len(logs) > 60:
                    del logs[:-60]
        _save_job(job)

    try:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if not job:
                return
            topic = job["topic"]
            age = clamp_age(job["age"])
            minutes = int(job["duration_minutes"])
            enable_tts = bool(job["enable_tts"])
            voice = str(job["voice"])
            speed = float(job.get("speed") or 1.0)
            model = str(job.get("model") or DEFAULT_MODEL)
            character_id = job.get("character_id", "captain_spark")
            calm_motion = job.get("calm_motion")
            color_blind_safe = bool(job.get("color_blind_safe", False))
            source_notes = str(job.get("source_notes") or "")
            language = str(job.get("language") or "en")
            prebuilt_lesson = job.get("lesson")
            bypass_library = bool(job.get("bypass_library", False))

        prof = get_age_profile(age)
        lesson = prebuilt_lesson

        if lesson is None and not bypass_library:
            approved = find_approved_lesson(topic, prof["id"], language)
            if approved and isinstance(approved.get("lesson"), dict):
                lesson = json.loads(json.dumps(approved["lesson"]))
                lesson["reused_approved_library_id"] = approved["id"]
                lesson["reviewed_by"] = approved.get("reviewer")
                update("reviewing", 28, f"Reusing teacher-approved lesson ({approved.get('reviewer')})…")

        if lesson is None:
            update("connecting_ai", 6, f"Connecting to local Ollama ({model})…")
            status = check_ollama(model=model)
            if not status["online"]:
                raise RuntimeError(status["error"] or "Ollama is unreachable.")
            if not status["model_available"]:
                raise RuntimeError(f"Model '{model}' not found in Ollama. Available: {', '.join(status['models']) or 'none'}.")

            update("planning", 14, f"Planning objectives, facts, script & storyboard for '{topic}'…")
            lesson = generate_lesson_plan(
                topic=topic,
                age=age,
                minutes=minutes,
                model=model,
                job_id=job_id,
                run_review=True,
                source_notes=source_notes,
            )
            lesson["age_group"] = prof["id"]
            lesson["language"] = language
            if language in ("hi", "gu"):
                lesson["language_review_status"] = "pending native speaker review"

        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["lesson"] = lesson
            job["title"] = lesson.get("title", topic.title())
            job["subject"] = lesson.get("subject", "general")
            job["scene_states"] = {str(s["scene_number"]): "pending" for s in lesson["scenes"]}
        _save_job(job)

        rev = (lesson.get("accuracy_review") or {}).get("status", "needs_manual_verification")
        update("reviewing", 30, f"Structured {len(lesson['scenes'])} scenes (accuracy: {rev})")

        render_info = render_lesson_video(
            job_id=job_id,
            lesson=lesson,
            enable_tts=enable_tts,
            voice=voice,
            speed=speed,
            character_id=character_id,
            calm_motion=calm_motion,
            color_blind_safe=color_blind_safe,
            progress_cb=update,
        )

        update("qa", 93, "Running automated QA checks & building contact sheet…")
        qa_report = run_qa_checks(
            mp4_path=VIDEOS_DIR / f"{job_id}.mp4",
            preview_dir=PREVIEWS_DIR / job_id,
            lesson=lesson,
            expect_audio=enable_tts,
        )
        if qa_report["overall_status"] == "fail":
            raise RuntimeError("QA verification failed: " + "; ".join(c["detail"] for c in qa_report["checks"] if c["status"] == "fail"))

        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["status"] = "completed"
            job["stage"] = "completed"
            job["progress"] = 100
            job["message"] = "Film ready to watch and download."
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job["duration_seconds"] = render_info["duration_seconds"]
            job["render_seconds"] = render_info.get("render_seconds")
            job["fps"] = render_info.get("fps", 30)
            job["video_size_bytes"] = render_info["video_size_bytes"]
            job["audio_mode"] = render_info["audio_mode"]
            job["visual_source"] = render_info["visual_source"]
            job["has_audio"] = render_info["has_audio"]
            job["qa_report"] = qa_report
            job["completed_at"] = datetime.now().isoformat(timespec="seconds")
            job["error"] = None
            job.setdefault("logs", []).append(
                {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "stage": "completed",
                    "message": f"Exported {render_info['video_filename']} ({render_info['duration_seconds']}s @ {render_info.get('fps', 30)}fps in {render_info.get('render_seconds')}s, QA: {qa_report['overall_status']})",
                }
            )
        _save_job(job)
    except MathVerificationBlockedError as exc:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if not job:
                return
            job["status"] = "blocked"
            job["stage"] = "blocked"
            job["lesson"] = exc.lesson
            job["title"] = exc.lesson.get("title", job["topic"].title())
            job["math_block_reasons"] = list(exc.errors)
            job["error"] = str(exc)
            job["message"] = "Video blocked: unresolved math error after one rewrite."
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job.setdefault("logs", []).append(
                {"time": datetime.now().strftime("%H:%M:%S"), "stage": "blocked", "message": str(exc)}
            )
        _save_job(job)
    except Exception as exc:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if not job:
                return
            job["status"] = "failed"
            job["stage"] = "error"
            job["error"] = str(exc)
            job["message"] = f"Pipeline error: {exc}"
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job.setdefault("logs", []).append(
                {"time": datetime.now().strftime("%H:%M:%S"), "stage": "error", "message": str(exc)}
            )
        _save_job(job)


_RENDER_QUEUE = SingleRenderQueue(_run_pipeline)


def _sanitize_model_name(raw: Any) -> str:
    m = str(raw or DEFAULT_MODEL).strip()
    if not re.match(r"^[a-zA-Z0-9._:/-]{2,80}$", m):
        return DEFAULT_MODEL
    return m


def _create_job(payload: dict[str, Any]) -> dict[str, Any]:
    topic = str(payload.get("topic") or "").strip()
    if len(topic) < 2:
        raise ValueError("Please enter a topic with at least 2 characters.")
    if len(topic) > 240:
        raise ValueError("Topic must be 240 characters or fewer.")

    age = clamp_age(payload.get("age", 14))
    prof = get_age_profile(payload.get("age_group") or age)
    if payload.get("age_group") and "age" not in payload:
        age = prof["default_age"]

    try:
        minutes = int(payload.get("duration_minutes", 1))
    except (TypeError, ValueError):
        minutes = 1
    minutes = max(1, min(5, minutes))

    try:
        speed = float(payload.get("speed", 1.0))
    except (TypeError, ValueError):
        speed = 1.0
    speed = max(0.7, min(1.35, speed))

    enable_tts = bool(payload.get("enable_tts", True))
    voice = re.sub(r"[^a-zA-Z0-9_-]", "", str(payload.get("voice") or "lessac").lower())[:32] or "lessac"
    model = _sanitize_model_name(payload.get("model"))
    character_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(payload.get("character_id") or "captain_spark").lower())[:40] or "captain_spark"
    calm_motion = payload.get("calm_motion")
    if calm_motion is not None:
        calm_motion = bool(calm_motion)
    color_blind_safe = bool(payload.get("color_blind_safe", False))
    source_notes = str(payload.get("source_notes") or "").strip()[:12000]
    language = str(payload.get("language") or "en").lower()
    if language not in SUPPORTED_LANGUAGES:
        language = "en"
    prebuilt_lesson = payload.get("lesson") if isinstance(payload.get("lesson"), dict) else None
    bypass_library = bool(payload.get("bypass_library", False))

    short_uid = uuid.uuid4().hex[:6]
    job_id = f"{slugify(topic, 26)}_{datetime.now().strftime('%H%M%S')}_{short_uid}"
    validate_job_id(job_id)

    job = {
        "id": job_id,
        "topic": topic,
        "title": (prebuilt_lesson or {}).get("title") or topic.title(),
        "subject": (prebuilt_lesson or {}).get("subject") or "general",
        "age": age,
        "age_group": prof["id"],
        "duration_minutes": minutes,
        "enable_tts": enable_tts,
        "voice": voice,
        "speed": speed,
        "model": model,
        "character_id": character_id,
        "calm_motion": calm_motion,
        "color_blind_safe": color_blind_safe,
        "source_notes": source_notes,
        "language": language,
        "bypass_library": bypass_library,
        "status": "running",
        "stage": "queued",
        "progress": 2,
        "message": "Queued in single-worker offline render queue…",
        "elapsed_seconds": 0.0,
        "duration_seconds": None,
        "video_size_bytes": None,
        "audio_mode": None,
        "visual_source": "Procedural 2D/2.5D motion engine (local, 30 FPS)",
        "has_audio": False,
        "lesson": prebuilt_lesson,
        "scene_states": {},
        "qa_report": None,
        "logs": [{"time": datetime.now().strftime("%H:%M:%S"), "stage": "queued", "message": f"Queued '{topic}'"}],
        "error": None,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _save_job(job)
    pos = _RENDER_QUEUE.enqueue(job_id)
    if pos > 0:
        with _JOBS_LOCK:
            job["message"] = f"Queued at position {pos + 1} (single-worker queue)…"
        _save_job(job)
    return _public_job_view(job)


def _get_ffmpeg_info() -> dict[str, Any]:
    try:
        res = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=4, check=False)
        first = (res.stdout or "").splitlines()[0] if res.stdout else "Available"
        return {"available": res.returncode == 0, "version": first}
    except Exception as exc:
        return {"available": False, "version": str(exc)}


def _get_tts_info() -> dict[str, Any]:
    worker = BACKEND_DIR / "tts_worker.py"
    py = str(PYTHON_EXE) if PYTHON_EXE.exists() else "python"
    try:
        res = subprocess.run([py, str(worker), "--list-voices"], capture_output=True, text=True, timeout=15, check=False)
        if res.returncode == 0:
            voices = json.loads(res.stdout.strip())
            has_kokoro = any(v.get("engine") == "kokoro" for v in voices)
            has_piper = any(v.get("engine") == "piper" for v in voices)
            if has_kokoro and has_piper:
                label = "Kokoro Neural + Piper + SAPI5 fallback (offline)"
            elif has_piper:
                label = "Piper Neural (offline) + SAPI5 fallback"
            else:
                label = "Windows SAPI5 (pyttsx3)"
            return {
                "available": len(voices) > 0,
                "engine": label,
                "neural_available": has_kokoro or has_piper,
                "kokoro_available": has_kokoro,
                "voices": voices,
            }
    except Exception:
        pass
    return {"available": False, "engine": "Unavailable", "neural_available": False, "kokoro_available": False, "voices": []}


_ENV_CACHE: dict[str, Any] = {}


class EduMotionHandler(BaseHTTPRequestHandler):
    server_version = "EduMotionAI/3.0"

    def log_message(self, format: str, *args: Any) -> None:
        if args and str(args[0]).startswith(("POST ", "PUT ", "DELETE ")):
            print(f"[API] {self.address_string()} - {format % args}")

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_CORS_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Range, X-Teacher-Pin")
        self.send_header("Access-Control-Expose-Headers", "Content-Length, Content-Range, Accept-Ranges, Retry-After")

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self, max_bytes: int = 256_000) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > max_bytes:
            raise ValueError("Invalid request body size.")
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _serve_file(self, path: Path, content_type: str | None = None, download_name: str | None = None) -> None:
        if not path.exists() or not path.is_file():
            self._send_json(404, {"error": "File not found."})
            return
        size = path.stat().st_size
        ctype = content_type or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        range_hdr = self.headers.get("Range")

        start, end = 0, size - 1
        status = 200
        if range_hdr and range_hdr.startswith("bytes="):
            m = re.match(r"bytes=(\d*)-(\d*)", range_hdr)
            if m:
                s_str, e_str = m.groups()
                if s_str:
                    start = int(s_str)
                if e_str:
                    end = min(size - 1, int(e_str))
                if start <= end < size:
                    status = 206
                else:
                    self.send_response(416)
                    self._cors_headers()
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return

        length = end - start + 1
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if download_name:
            safe_dl = re.sub(r"[^a-zA-Z0-9._-]", "_", download_name)
            self.send_header("Content-Disposition", f'attachment; filename="{safe_dl}"')
        self.end_headers()

        with path.open("rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                remaining -= len(chunk)

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        m_video = re.fullmatch(r"/api/media/([a-zA-Z0-9_-]+)/video\.mp4", parsed.path)
        if m_video:
            jid = validate_job_id(m_video.group(1))
            mp4 = safe_child(VIDEOS_DIR, f"{jid}.mp4")
            if not mp4.exists():
                self.send_response(404)
                self._cors_headers()
                self.end_headers()
                return
            self.send_response(200)
            self._cors_headers()
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(mp4.stat().st_size))
            self.end_headers()
            return
        self.send_response(404)
        self._cors_headers()
        self.end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/health":
            if "ffmpeg" not in _ENV_CACHE:
                _ENV_CACHE["ffmpeg"] = _get_ffmpeg_info()
            if "tts" not in _ENV_CACHE or qs.get("refresh", ["0"])[0] == "1":
                _ENV_CACHE["tts"] = _get_tts_info()
            if "manim" not in _ENV_CACHE or qs.get("refresh", ["0"])[0] == "1":
                _ENV_CACHE["manim"] = manim_available()
            req_model = _sanitize_model_name(qs.get("model", [DEFAULT_MODEL])[0])
            ollama_status = check_ollama(req_model)
            completed_count = sum(1 for j in _JOBS.values() if j.get("status") == "completed")
            offline_ready = bool(
                ollama_status["online"]
                and ollama_status["model_available"]
                and _ENV_CACHE["ffmpeg"]["available"]
                and _ENV_CACHE["tts"]["available"]
            )
            self._send_json(
                200,
                {
                    "status": "ok",
                    "app": "EduMotion AI",
                    "offline_ready": offline_ready,
                    "ollama": ollama_status,
                    "ffmpeg": _ENV_CACHE["ffmpeg"],
                    "tts": _ENV_CACHE["tts"],
                    "manim_available": _ENV_CACHE["manim"],
                    "indic_shaping": shaping_status(),
                    "queue": _RENDER_QUEUE.status(),
                    "visual_engine": {
                        "mode": "procedural_2d_25d_30fps",
                        "label": "Local procedural 2D/2.5D motion engine (Pillow + FFmpeg, 30 FPS)",
                        "diffusion_installed": False,
                    },
                    "storage": {
                        "output_dir": "generated/videos",
                        "disk_free_gb": disk_free_gb(),
                        "total_videos": completed_count,
                    },
                    "output_dir": "generated/videos",
                    "total_videos": completed_count,
                },
            )
            return

        if path == "/api/queue":
            self._send_json(200, _RENDER_QUEUE.status())
            return

        if path == "/api/age-profiles":
            self._send_json(200, {"profiles": list_age_profiles()})
            return

        if path == "/api/characters":
            self._send_json(200, {"characters": list_characters()})
            return

        if path == "/api/languages":
            self._send_json(200, {"languages": list(SUPPORTED_LANGUAGES.values()), "shaping": shaping_status()})
            return

        if path == "/api/pronunciation":
            self._send_json(200, {"entries": load_pronunciation_dict()})
            return

        if path == "/api/library/pin/status":
            self._send_json(200, get_pin_status())
            return

        if path == "/api/library":
            self._send_json(200, {"items": list_library_lessons()})
            return

        m_lib = re.fullmatch(r"/api/library/([a-zA-Z0-9_-]+)", path)
        if m_lib:
            try:
                rec = get_library_lesson(m_lib.group(1))
                if not rec:
                    self._send_json(404, {"error": "Library lesson not found."})
                    return
                self._send_json(200, rec)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/videos":
            with _JOBS_LOCK:
                jobs = sorted(_JOBS.values(), key=lambda j: j.get("created_at", ""), reverse=True)
            self._send_json(200, {"videos": [_public_job_view(j) for j in jobs]})
            return

        m_job = re.fullmatch(r"/api/jobs/([a-zA-Z0-9_-]+)", path)
        if m_job:
            with _JOBS_LOCK:
                job = _JOBS.get(m_job.group(1))
            if not job:
                self._send_json(404, {"error": "Job not found."})
                return
            self._send_json(200, _public_job_view(job))
            return

        m_video = re.fullmatch(r"/api/media/([a-zA-Z0-9_-]+)/video\.mp4", path)
        if m_video:
            jid = validate_job_id(m_video.group(1))
            mp4 = safe_child(VIDEOS_DIR, f"{jid}.mp4")
            is_dl = qs.get("download", ["0"])[0] == "1"
            self._serve_file(mp4, content_type="video/mp4", download_name=f"edumotion-{jid}.mp4" if is_dl else None)
            return

        m_cs = re.fullmatch(r"/api/media/([a-zA-Z0-9_-]+)/contact_sheet\.png", path)
        if m_cs:
            jid = validate_job_id(m_cs.group(1))
            cs = safe_child(safe_child(PREVIEWS_DIR, jid), "contact_sheet.png")
            self._serve_file(cs, content_type="image/png")
            return

        m_scene = re.fullmatch(r"/api/media/([a-zA-Z0-9_-]+)/scene/(\d+)\.png", path)
        if m_scene:
            jid = validate_job_id(m_scene.group(1))
            snum = int(m_scene.group(2))
            if not 1 <= snum <= 12:
                self._send_json(400, {"error": "Invalid scene number."})
                return
            png = safe_child(safe_child(PREVIEWS_DIR, jid), f"scene_{snum}.png")
            self._serve_file(png, content_type="image/png")
            return

        m_prev_wav = re.fullmatch(r"/api/media/preview_voice/([a-zA-Z0-9_-]+)\.wav", path)
        if m_prev_wav:
            wav = safe_child(WORK_DIR / "voice_previews", f"{validate_job_id(m_prev_wav.group(1))}.wav")
            self._serve_file(wav, content_type="audio/wav")
            return

        self._send_json(404, {"error": "Endpoint not found."})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)

        # Stage-only storyboard preview before rendering (Phase 6!)
        if parsed.path == "/api/plan":
            try:
                body = self._read_json_body()
                topic = str(body.get("topic") or "").strip()
                if len(topic) < 2:
                    raise ValueError("Please enter a topic with at least 2 characters.")
                age = clamp_age(body.get("age", 14))
                minutes = max(1, min(5, int(body.get("duration_minutes", 1))))
                model = _sanitize_model_name(body.get("model"))
                notes = str(body.get("source_notes") or "").strip()[:12000]
                language = str(body.get("language") or "en").lower()
                if language not in SUPPORTED_LANGUAGES:
                    language = "en"
                prof = get_age_profile(body.get("age_group") or age)
                lesson = generate_lesson_plan(
                    topic=topic,
                    age=age,
                    minutes=minutes,
                    model=model,
                    run_review=True,
                    source_notes=notes,
                )
                lesson["age_group"] = prof["id"]
                lesson["language"] = language
                if language in ("hi", "gu"):
                    lesson["language_review_status"] = "pending native speaker review"
                self._send_json(200, {"lesson": lesson})
            except MathVerificationBlockedError as exc:
                self._send_json(422, {"error": str(exc), "math_block_reasons": exc.errors})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to plan storyboard: {exc}"})
            return

        if parsed.path == "/api/jobs":
            try:
                job = _create_job(self._read_json_body())
                self._send_json(202, job)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to start job: {exc}"})
            return

        if parsed.path == "/api/characters":
            try:
                created = create_custom_character(self._read_json_body())
                self._send_json(201, created)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to create character: {exc}"})
            return

        if parsed.path == "/api/pronunciation":
            try:
                body = self._read_json_body()
                entries = body.get("entries")
                if not isinstance(entries, dict):
                    raise ValueError("Expected { entries: { term: pronunciation } }")
                saved = save_pronunciation_dict(entries)
                self._send_json(200, {"entries": saved})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if parsed.path == "/api/voice-preview":
            try:
                body = self._read_json_body()
                voice = re.sub(r"[^a-zA-Z0-9_-]", "", str(body.get("voice") or "lessac").lower())[:32] or "lessac"
                try:
                    speed = max(0.7, min(1.35, float(body.get("speed", 1.0))))
                except (TypeError, ValueError):
                    speed = 1.0
                sample_text = str(body.get("text") or "Hi! Let's explore how things work together, step by step.").strip()[:220]
                prev_dir = WORK_DIR / "voice_previews"
                prev_dir.mkdir(parents=True, exist_ok=True)
                pid = f"pv_{voice}_{int(speed * 100)}"
                txt_p = prev_dir / f"{pid}.txt"
                wav_p = prev_dir / f"{pid}.wav"
                txt_p.write_text(sample_text, encoding="utf-8")
                py = str(PYTHON_EXE) if PYTHON_EXE.exists() else "python"
                res = subprocess.run(
                    [py, str(BACKEND_DIR / "tts_worker.py"), "--text-file", str(txt_p), "--out", str(wav_p), "--voice", voice, "--speed", f"{speed:.2f}"],
                    capture_output=True, text=True, timeout=60, check=False,
                )
                if res.returncode != 0 or not wav_p.exists():
                    raise RuntimeError(res.stderr or "Voice preview failed.")
                info = json.loads(res.stdout.strip().splitlines()[-1])
                self._send_json(200, {"audio_url": f"/api/media/preview_voice/{pid}.wav", "engine": info.get("engine"), "duration": info.get("duration")})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if parsed.path == "/api/explain-another-way":
            try:
                body = self._read_json_body()
                topic = str(body.get("topic") or "").strip()
                prev_motif = str(body.get("previous_motif") or "flow_network")
                age = clamp_age(body.get("age", 13))
                model = _sanitize_model_name(body.get("model"))
                alt_motif = "cycle_loop" if prev_motif != "cycle_loop" else "equation_build"
                prompt = f"""
Explain "{topic}" in a fresh, completely different everyday analogy for a learner aged {age}.
Return ONLY valid JSON:
{{
  "analogy_title": "Short title",
  "explanation": "2-3 warm, clear sentences using a new analogy",
  "visual_motif": "{alt_motif}",
  "visual_labels": ["3 short steps of the analogy"]
}}
""".strip()
                raw = _call_ollama(
                    [
                        {"role": "system", "content": "You are a patient teacher. Return JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    model=model,
                    temperature=0.4,
                    num_predict=450,
                )
                self._send_json(200, _extract_json_object(raw))
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if parsed.path == "/api/library":
            try:
                body = self._read_json_body(max_bytes=512_000)
                lesson = body.get("lesson")
                if not isinstance(lesson, dict):
                    raise ValueError("Missing lesson object.")
                rec = save_library_lesson(
                    lesson=lesson,
                    age_group=str(body.get("age_group") or "11-15"),
                    language=str(body.get("language") or "en"),
                )
                self._send_json(201, rec)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if parsed.path == "/api/library/pin/setup":
            try:
                body = self._read_json_body()
                st = set_teacher_pin(
                    str(body.get("pin") or ""),
                    str(body.get("current_pin") or "") if body.get("current_pin") is not None else None,
                )
                self._send_json(200, st)
            except PinLockedError as exc:
                self.send_response(429)
                self._cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Retry-After", str(exc.retry_after_seconds))
                payload = json.dumps({"error": str(exc), "retry_after_seconds": exc.retry_after_seconds}).encode("utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except PinInvalidError as exc:
                self._send_json(401, {"error": str(exc)})
            except TeacherPinError as exc:
                self._send_json(400, {"error": str(exc)})
            return

        m_app = re.fullmatch(r"/api/library/([a-zA-Z0-9_-]+)/approve", parsed.path)
        if m_app:
            try:
                body = self._read_json_body()
                pin = str(body.get("pin") or self.headers.get("X-Teacher-Pin") or "")
                verify_teacher_pin(pin)
                rec = approve_library_lesson(m_app.group(1), str(body.get("reviewer") or ""))
                self._send_json(200, rec)
            except PinLockedError as exc:
                self.send_response(429)
                self._cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Retry-After", str(exc.retry_after_seconds))
                payload = json.dumps({"error": str(exc), "retry_after_seconds": exc.retry_after_seconds}).encode("utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except PinNotConfiguredError as exc:
                self._send_json(403, {"error": str(exc)})
            except PinInvalidError as exc:
                self._send_json(401, {"error": str(exc)})
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return

        m_rev = re.fullmatch(r"/api/library/([a-zA-Z0-9_-]+)/revoke", parsed.path)
        if m_rev:
            try:
                rec = revoke_library_approval(m_rev.group(1))
                self._send_json(200, rec)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            return

        m_regen = re.fullmatch(r"/api/jobs/([a-zA-Z0-9_-]+)/regenerate", parsed.path)
        if m_regen:
            with _JOBS_LOCK:
                existing = _JOBS.get(m_regen.group(1))
            if not existing:
                self._send_json(404, {"error": "Original job not found."})
                return
            try:
                overrides = self._read_json_body() if self.headers.get("Content-Length", "0") not in ("0", "") else {}
                new_job = _create_job(
                    {
                        "topic": overrides.get("topic", existing["topic"]),
                        "age": overrides.get("age", existing["age"]),
                        "duration_minutes": overrides.get("duration_minutes", existing["duration_minutes"]),
                        "enable_tts": overrides.get("enable_tts", existing["enable_tts"]),
                        "voice": overrides.get("voice", existing["voice"]),
                        "speed": overrides.get("speed", existing.get("speed", 1.0)),
                        "model": overrides.get("model", existing.get("model", DEFAULT_MODEL)),
                        "character_id": overrides.get("character_id", existing.get("character_id", "captain_spark")),
                        "calm_motion": overrides.get("calm_motion", existing.get("calm_motion")),
                        "color_blind_safe": overrides.get("color_blind_safe", existing.get("color_blind_safe", False)),
                        "source_notes": overrides.get("source_notes", existing.get("source_notes", "")),
                        "language": overrides.get("language", existing.get("language", "en")),
                        "bypass_library": True,
                    }
                )
                self._send_json(202, new_job)
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Endpoint not found."})

    def do_PUT(self) -> None:
        m_lib = re.fullmatch(r"/api/library/([a-zA-Z0-9_-]+)", urlparse(self.path).path)
        if m_lib:
            try:
                body = self._read_json_body(max_bytes=512_000)
                pin = str(body.get("pin") or self.headers.get("X-Teacher-Pin") or "")
                verify_teacher_pin(pin)
                lesson = body.get("lesson")
                if not isinstance(lesson, dict):
                    raise ValueError("Missing lesson object.")
                rec = edit_library_lesson(m_lib.group(1), lesson)
                self._send_json(200, rec)
            except PinLockedError as exc:
                self.send_response(429)
                self._cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Retry-After", str(exc.retry_after_seconds))
                payload = json.dumps({"error": str(exc), "retry_after_seconds": exc.retry_after_seconds}).encode("utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except PinNotConfiguredError as exc:
                self._send_json(403, {"error": str(exc)})
            except PinInvalidError as exc:
                self._send_json(401, {"error": str(exc)})
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        self._send_json(404, {"error": "Endpoint not found."})

    def do_DELETE(self) -> None:
        m_job = re.fullmatch(r"/api/jobs/([a-zA-Z0-9_-]+)", urlparse(self.path).path)
        if not m_job:
            self._send_json(404, {"error": "Endpoint not found."})
            return
        jid = validate_job_id(m_job.group(1))
        with _JOBS_LOCK:
            job = _JOBS.pop(jid, None)
        if not job:
            self._send_json(404, {"error": "Job not found."})
            return
        for path in (safe_child(JOBS_DIR, f"{jid}.json"), safe_child(VIDEOS_DIR, f"{jid}.mp4")):
            if path.exists():
                path.unlink()
        for folder in (safe_child(PREVIEWS_DIR, jid), safe_child(AUDIO_DIR, jid)):
            if folder.exists() and folder.is_dir():
                shutil.rmtree(folder, ignore_errors=True)
        self._send_json(200, {"deleted": jid})


def main() -> None:
    ensure_dirs()
    _load_existing_jobs()
    _ENV_CACHE["ffmpeg"] = _get_ffmpeg_info()
    _ENV_CACHE["tts"] = _get_tts_info()
    _ENV_CACHE["manim"] = manim_available()
    ollama_info = check_ollama(DEFAULT_MODEL)
    print("==================================================")
    print("  EduMotion AI v3 — Offline Educational Film Studio")
    print(f"  Listening : http://{HOST}:{PORT}")
    print(f"  Ollama    : {'ONLINE' if ollama_info['online'] else 'OFFLINE'} ({DEFAULT_MODEL})")
    print(f"  Models    : {', '.join(ollama_info['models']) or 'none'}")
    print(f"  FFmpeg    : {'OK' if _ENV_CACHE['ffmpeg']['available'] else 'MISSING'}")
    print(f"  TTS       : {_ENV_CACHE['tts']['engine']}")
    print(f"  Manim     : {'OK' if _ENV_CACHE['manim'] else 'Fallback (Pillow)'}")
    print(f"  Indic     : {'HarfBuzz OK' if shaping_status()['proper_indic_shaping'] else 'Fallback'}")
    print("  Queue     : Single-worker FIFO")
    print("  CORS      : Localhost origins only")
    print("==================================================")
    server = ThreadingHTTPServer((HOST, PORT), EduMotionHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down EduMotion AI backend.")
        server.server_close()


if __name__ == "__main__":
    main()
