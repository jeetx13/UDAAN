"""Lightweight offline-first HTTP API server for EduMotion AI.

Uses only Python stdlib + local installed packages. Binds to 127.0.0.1 only
and enforces safe job-ID validation with zero arbitrary filesystem access.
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
    AUDIO_DIR,
    BACKEND_DIR,
    DEFAULT_MODEL,
    HOST,
    JOBS_DIR,
    PORT,
    PREVIEWS_DIR,
    PYTHON_EXE,
    VIDEOS_DIR,
    disk_free_gb,
    ensure_dirs,
    safe_child,
    slugify,
    validate_job_id,
)
from lesson_generator import check_ollama, generate_lesson_plan
from qa_checker import run_qa_checks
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
            job = _JOBS[job_id]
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
                if len(logs) > 50:
                    del logs[:-50]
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
            raise RuntimeError(f"Model '{model}' not found in Ollama. Available: {', '.join(status['models']) or 'none'}.")

        update("planning", 14, f"Designing lesson plan & visual direction for '{topic}'…")
        lesson = generate_lesson_plan(topic=topic, age=age, minutes=minutes, model=model, job_id=job_id, run_review=True)

        with _JOBS_LOCK:
            job = _JOBS[job_id]
            job["lesson"] = lesson
            job["title"] = lesson["title"]
            job["subject"] = lesson["subject"]
            job["scene_states"] = {str(s["scene_number"]): "pending" for s in lesson["scenes"]}
        _save_job(job)

        rev = (lesson.get("accuracy_review") or {}).get("status", "needs_manual_review")
        update("reviewing", 29, f"Structured {len(lesson['scenes'])} scenes (accuracy review: {rev})")

        render_info = render_lesson_video(
            job_id=job_id,
            lesson=lesson,
            enable_tts=enable_tts,
            voice=voice,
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
                    "message": f"Exported {render_info['video_filename']} ({render_info['duration_seconds']}s, QA: {qa_report['overall_status']})",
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
    if len(topic) > 240:
        raise ValueError("Topic must be 240 characters or fewer.")

    try:
        age = int(payload.get("age", 14))
    except (TypeError, ValueError):
        age = 14
    age = max(6, min(25, age))

    try:
        minutes = int(payload.get("duration_minutes", 1))
    except (TypeError, ValueError):
        minutes = 1
    minutes = max(1, min(5, minutes))

    enable_tts = bool(payload.get("enable_tts", True))
    voice = re.sub(r"[^a-zA-Z0-9_-]", "", str(payload.get("voice") or "lessac").lower())[:24] or "lessac"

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
        "message": "Queued offline film pipeline…",
        "elapsed_seconds": 0.0,
        "duration_seconds": None,
        "video_size_bytes": None,
        "audio_mode": None,
        "visual_source": "Procedural 2D/2.5D motion engine (local)",
        "has_audio": False,
        "lesson": None,
        "scene_states": {},
        "qa_report": None,
        "logs": [{"time": datetime.now().strftime("%H:%M:%S"), "stage": "queued", "message": f"Queued '{topic}'"}],
        "error": None,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    _save_job(job)
    threading.Thread(target=_run_pipeline, args=(job_id,), daemon=True).start()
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
        res = subprocess.run([py, str(worker), "--list-voices"], capture_output=True, text=True, timeout=12, check=False)
        if res.returncode == 0:
            voices = json.loads(res.stdout.strip())
            has_neural = any(v.get("engine") == "piper" for v in voices)
            label = "Piper Neural (offline) + SAPI5 fallback" if has_neural else "Windows SAPI5 (pyttsx3)"
            return {"available": len(voices) > 0, "engine": label, "neural_available": has_neural, "voices": voices}
    except Exception:
        pass
    return {"available": False, "engine": "Unavailable", "neural_available": False, "voices": []}


_ENV_CACHE: dict[str, Any] = {}


class EduMotionHandler(BaseHTTPRequestHandler):
    server_version = "EduMotionAI/2.0"

    def log_message(self, format: str, *args: Any) -> None:
        if args and str(args[0]).startswith(("POST ", "DELETE ")):
            print(f"[API] {self.address_string()} - {format % args}")

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin.startswith(("http://localhost:", "http://127.0.0.1:")):
            self.send_header("Access-Control-Allow-Origin", origin)
        else:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, POST, DELETE, OPTIONS")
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
            # Re-check TTS when requested or uncached so newly installed voices show up
            if "tts" not in _ENV_CACHE or qs.get("refresh", ["0"])[0] == "1":
                _ENV_CACHE["tts"] = _get_tts_info()
            ollama_status = check_ollama(DEFAULT_MODEL)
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
                    "visual_engine": {
                        "mode": "procedural_2d_25d",
                        "label": "Local procedural 2D/2.5D motion engine (Pillow + FFmpeg)",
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

        self._send_json(404, {"error": "Endpoint not found."})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/jobs":
            try:
                job = _create_job(self._read_json_body())
                self._send_json(202, job)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to start job: {exc}"})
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
                    }
                )
                self._send_json(202, new_job)
            except Exception as exc:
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
    ollama_info = check_ollama(DEFAULT_MODEL)
    print("==================================================")
    print("  EduMotion AI v2 — Offline Educational Film Studio")
    print(f"  Listening : http://{HOST}:{PORT}")
    print(f"  Ollama    : {'ONLINE' if ollama_info['online'] else 'OFFLINE'} ({DEFAULT_MODEL})")
    print(f"  FFmpeg    : {'OK' if _ENV_CACHE['ffmpeg']['available'] else 'MISSING'}")
    print(f"  TTS       : {_ENV_CACHE['tts']['engine']}")
    print("==================================================")
    server = ThreadingHTTPServer((HOST, PORT), EduMotionHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down EduMotion AI backend.")
        server.server_close()


if __name__ == "__main__":
    main()
