"""Lightweight local HTTP API server for EduMotion AI.

Uses only Python stdlib (zero extra pip packages needed).
Binds strictly to 127.0.0.1 and enforces safe job-ID path validation so no
arbitrary filesystem access is ever exposed.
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

from config import (
    BACKEND_DIR,
    DEFAULT_MODEL,
    HOST,
    JOBS_DIR,
    PORT,
    PREVIEWS_DIR,
    PYTHON_EXE,
    VIDEOS_DIR,
    ensure_dirs,
    safe_child,
    slugify,
    validate_job_id,
)
from lesson_generator import check_ollama, generate_lesson_plan
from scene_renderer import render_lesson_video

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
            # If server restarted mid-job, mark honestly as failed/interrupted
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
    # Pick first available thumbnail for library cards
    first_thumb = PREVIEWS_DIR / jid / "scene_1.png"
    view["thumbnail_url"] = f"/api/media/{jid}/scene/1.png" if first_thumb.exists() else None
    return view


def _run_pipeline(job_id: str) -> None:
    started = time.time()

    def update(stage: str, progress: int, message: str, scene_num: int | None = None, scene_state: str | None = None) -> None:
        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["stage"] = stage
            job["progress"] = max(job.get("progress", 0), min(100, progress))
            job["message"] = message
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job["updated_at"] = datetime.now().isoformat(timespec="seconds")
            if scene_num is not None and scene_state is not None:
                states = job.setdefault("scene_states", {})
                states[str(scene_num)] = scene_state
            logs = job.setdefault("logs", [])
            if not logs or logs[-1].get("message") != message:
                logs.append({"time": datetime.now().strftime("%H:%M:%S"), "stage": stage, "message": message})
                if len(logs) > 40:
                    del logs[:-40]
        _save_job(job)

    try:
        with _JOBS_LOCK:
            job = _JOBS[job_id]
            topic = job["topic"]
            age = int(job["age"])
            minutes = int(job["duration_minutes"])
            enable_tts = bool(job["enable_tts"])
            voice = str(job["voice"])
            model = str(job.get("model") or DEFAULT_MODEL)

        update("connecting_ai", 6, f"Connecting to local Ollama ({model})…")
        status = check_ollama(model=model)
        if not status["online"]:
            raise RuntimeError(status["error"] or "Ollama is unreachable.")
        if not status["model_available"]:
            raise RuntimeError(f"Model '{model}' was not found in Ollama. Available: {', '.join(status['models']) or 'none'}.")

        update("planning", 14, f"Designing lesson plan & scenes for '{topic}'…")
        lesson = generate_lesson_plan(topic=topic, age=age, minutes=minutes, model=model, job_id=job_id)

        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["lesson"] = lesson
            job["title"] = lesson["title"]
            job["subject"] = lesson["subject"]
            job["scene_states"] = {str(s["scene_number"]): "pending" for s in lesson["scenes"]}
        _save_job(job)

        update("planning", 25, f"Structured {len(lesson['scenes'])} scenes: \"{lesson['title']}\"")

        render_info = render_lesson_video(
            job_id=job_id,
            lesson=lesson,
            enable_tts=enable_tts,
            voice=voice,
            progress_cb=update,
        )

        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["status"] = "completed"
            job["stage"] = "completed"
            job["progress"] = 100
            job["message"] = "Video ready to play and download."
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job["duration_seconds"] = render_info["duration_seconds"]
            job["video_size_bytes"] = render_info["video_size_bytes"]
            job["audio_mode"] = render_info["audio_mode"]
            job["has_audio"] = render_info["has_audio"]
            job["completed_at"] = datetime.now().isoformat(timespec="seconds")
            job["error"] = None
            job.setdefault("logs", []).append(
                {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "stage": "completed",
                    "message": f"Exported {render_info['video_filename']} ({render_info['duration_seconds']}s, {render_info['video_size_bytes'] // 1024} KB)",
                }
            )
        _save_job(job)
    except Exception as exc:
        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["status"] = "failed"
            job["stage"] = "error"
            job["error"] = str(exc)
            job["message"] = f"Pipeline error: {exc}"
            job["elapsed_seconds"] = round(time.time() - started, 1)
            job.setdefault("logs", []).append(
                {"time": datetime.now().strftime("%H:%M:%S"), "stage": "error", "message": str(exc)}
            )
        _save_job(job)


def _create_job(payload: dict[str, Any]) -> dict[str, Any]:
    topic = str(payload.get("topic") or "").strip()
    if len(topic) < 2:
        raise ValueError("Please enter a topic with at least 2 characters.")
    if len(topic) > 220:
        raise ValueError("Topic must be 220 characters or fewer.")

    try:
        age = int(payload.get("age", 14))
    except (TypeError, ValueError):
        age = 14
    age = max(5, min(25, age))

    try:
        minutes = int(payload.get("duration_minutes", 1))
    except (TypeError, ValueError):
        minutes = 1
    minutes = max(1, min(5, minutes))

    enable_tts = bool(payload.get("enable_tts", True))
    voice = str(payload.get("voice") or "zira").lower().strip()
    if voice not in ("zira", "david"):
        voice = "zira"

    short_uid = uuid.uuid4().hex[:6]
    job_id = f"{slugify(topic, 26)}_{datetime.now().strftime('%H%M%S')}_{short_uid}"
    validate_job_id(job_id)

    job = {
        "id": job_id,
        "topic": topic,
        "title": topic.title(),
        "subject": "general",
        "age": age,
        "duration_minutes": minutes,
        "enable_tts": enable_tts,
        "voice": voice,
        "model": DEFAULT_MODEL,
        "status": "running",
        "stage": "queued",
        "progress": 2,
        "message": "Starting EduMotion AI pipeline…",
        "elapsed_seconds": 0.0,
        "duration_seconds": None,
        "video_size_bytes": None,
        "audio_mode": None,
        "has_audio": False,
        "lesson": None,
        "scene_states": {},
        "logs": [{"time": datetime.now().strftime("%H:%M:%S"), "stage": "queued", "message": f"Queued lesson for '{topic}'"}],
        "error": None,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _save_job(job)
    thread = threading.Thread(target=_run_pipeline, args=(job_id,), daemon=True)
    thread.start()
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
        res = subprocess.run([py, str(worker), "--list-voices"], capture_output=True, text=True, timeout=8, check=False)
        if res.returncode == 0:
            voices = json.loads(res.stdout.strip())
            return {"available": len(voices) > 0, "engine": "pyttsx3 (Windows SAPI5)", "voices": voices}
    except Exception:
        pass
    return {"available": False, "engine": "Unavailable", "voices": []}


_ENV_CACHE: dict[str, Any] = {}


class EduMotionHandler(BaseHTTPRequestHandler):
    server_version = "EduMotionAI/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Quiet normal polling noise; only print errors / mutations
        if args and str(args[0]).startswith(("POST ", "DELETE ")):
            print(f"[API] {self.address_string()} - {format % args}")

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin.startswith(("http://localhost:", "http://127.0.0.1:")):
            self.send_header("Access-Control-Allow-Origin", origin)
        else:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Range")
        self.send_header("Access-Control-Expose-Headers", "Content-Length, Content-Range, Accept-Ranges")

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > 64_000:
            raise ValueError("Invalid request body size.")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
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
            if "tts" not in _ENV_CACHE:
                _ENV_CACHE["tts"] = _get_tts_info()
            ollama_status = check_ollama(DEFAULT_MODEL)
            self._send_json(
                200,
                {
                    "status": "ok",
                    "app": "EduMotion AI",
                    "ollama": ollama_status,
                    "ffmpeg": _ENV_CACHE["ffmpeg"],
                    "tts": _ENV_CACHE["tts"],
                    "output_dir": "generated/videos",
                    "total_videos": sum(1 for j in _JOBS.values() if j.get("status") == "completed"),
                },
            )
            return

        if path == "/api/videos":
            with _JOBS_LOCK:
                jobs = sorted(_JOBS.values(), key=lambda j: j.get("created_at", ""), reverse=True)
            self._send_json(200, {"videos": [_public_job_view(j) for j in jobs]})
            return

        m_job = re.fullmatch(r"/api/jobs/([a-zA-Z0-9_-]+)", path)
        if m_job:
            jid = m_job.group(1)
            with _JOBS_LOCK:
                job = _JOBS.get(jid)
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
            dl_name = f"edumotion-{jid}.mp4" if is_dl else None
            self._serve_file(mp4, content_type="video/mp4", download_name=dl_name)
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

        self._send_json(404, {"error": "Endpoint not found."})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/jobs":
            try:
                body = self._read_json_body()
                job = _create_job(body)
                self._send_json(202, job)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to start job: {exc}"})
            return

        m_regen = re.fullmatch(r"/api/jobs/([a-zA-Z0-9_-]+)/regenerate", path)
        if m_regen:
            jid = m_regen.group(1)
            with _JOBS_LOCK:
                existing = _JOBS.get(jid)
            if not existing:
                self._send_json(404, {"error": "Original job not found."})
                return
            try:
                overrides = {}
                if self.headers.get("Content-Length", "0") not in ("0", ""):
                    overrides = self._read_json_body()
                payload = {
                    "topic": overrides.get("topic", existing["topic"]),
                    "age": overrides.get("age", existing["age"]),
                    "duration_minutes": overrides.get("duration_minutes", existing["duration_minutes"]),
                    "enable_tts": overrides.get("enable_tts", existing["enable_tts"]),
                    "voice": overrides.get("voice", existing["voice"]),
                }
                new_job = _create_job(payload)
                self._send_json(202, new_job)
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Endpoint not found."})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        m_job = re.fullmatch(r"/api/jobs/([a-zA-Z0-9_-]+)", parsed.path)
        if not m_job:
            self._send_json(404, {"error": "Endpoint not found."})
            return
        jid = validate_job_id(m_job.group(1))
        with _JOBS_LOCK:
            job = _JOBS.pop(jid, None)
        if not job:
            self._send_json(404, {"error": "Job not found."})
            return
        # Only delete files strictly inside generated/
        jf = safe_child(JOBS_DIR, f"{jid}.json")
        if jf.exists():
            jf.unlink()
        vf = safe_child(VIDEOS_DIR, f"{jid}.mp4")
        if vf.exists():
            vf.unlink()
        pf = safe_child(PREVIEWS_DIR, jid)
        if pf.exists() and pf.is_dir():
            shutil.rmtree(pf, ignore_errors=True)
        self._send_json(200, {"deleted": jid})


def main() -> None:
    ensure_dirs()
    _load_existing_jobs()
    # Pre-warm static environment cache
    _ENV_CACHE["ffmpeg"] = _get_ffmpeg_info()
    _ENV_CACHE["tts"] = _get_tts_info()
    ollama_info = check_ollama(DEFAULT_MODEL)
    print("==============================================")
    print("  EduMotion AI — Local Backend Server")
    print(f"  Listening : http://{HOST}:{PORT}")
    print(f"  Ollama    : {'ONLINE' if ollama_info['online'] else 'OFFLINE'} ({DEFAULT_MODEL})")
    print(f"  FFmpeg    : {'OK' if _ENV_CACHE['ffmpeg']['available'] else 'MISSING'}")
    print(f"  TTS       : {_ENV_CACHE['tts']['engine']}")
    print("==============================================")
    server = ThreadingHTTPServer((HOST, PORT), EduMotionHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down EduMotion AI backend.")
        server.server_close()


if __name__ == "__main__":
    main()
