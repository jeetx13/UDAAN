# EduMotion AI — Architecture

## High-Level Offline Pipeline

```text
Topic Brief (React + Vite UI @ http://127.0.0.1:5173)
  │  POST /api/jobs (proxied to http://127.0.0.1:8000)
  ▼
Python ThreadingHTTPServer (edumotion/backend/server.py)
  ├─ 1. Check Ollama reachability & model availability (localhost:11434)
  ├─ 2. Lesson Planner (lesson_generator.py → gemma4:e2b-it-qat)
  │     • Objectives, running example, misconception, scenes, visual direction, recap, quiz
  ├─ 3. Accuracy Layer
  │     • Deterministic math/probability validation (math_validator.py, zero eval/exec)
  │     • Optional second-pass local Ollama accuracy review (honestly labeled)
  ├─ 4. Speech Prep & Offline TTS (narration_prep.py → tts_worker.py subprocess)
  │     • LaTeX/units/formulas → natural spoken English
  │     • Piper ONNX neural voices (lessac / ryan), fallback to Windows SAPI5 (pyttsx3)
  │     • FFmpeg finishing: highpass 75 Hz, lowpass 11 kHz, warmth EQ, silence trim, EBU R128 loudnorm
  ├─ 5. Procedural 2D/2.5D Film Renderer (scene_renderer.py → rawvideo pipe → FFmpeg)
  │     • 1280×720 @ 15 fps H.264 (yuv420p, +faststart) + AAC 44.1 kHz stereo
  │     • Subject-specific palettes, Cambria serif math glyphs, film grain, camera motion
  │     • 19 visual motifs + automatic Captain Spark staging (hidden on dense technical shots)
  └─ 6. Automated QA & Contact Sheet (qa_checker.py)
        • ffprobe codec/stream checks, volumedetect, blackdetect, LaTeX leak check
        • Generates contact_sheet.png before marking job completed
```

## REST API Surface (`127.0.0.1:8000`)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health[?refresh=1]` | Live checks for Ollama, model, FFmpeg, Piper/SAPI5 voices, disk space, offline readiness |
| `GET` | `/api/videos` | Lists persisted jobs from `generated/jobs/` |
| `POST` | `/api/jobs` | Validates brief & starts background rendering thread |
| `GET` | `/api/jobs/<id>` | Returns live stage, progress, elapsed timer, lesson JSON, QA report, media URLs |
| `POST` | `/api/jobs/<id>/regenerate` | Starts a fresh job with same or overridden settings (never overwrites original) |
| `DELETE` | `/api/jobs/<id>` | Safely deletes only files strictly inside `generated/` for that validated job ID |
| `HEAD` / `GET` | `/api/media/<id>/video.mp4[?download=1]` | Serves MP4 with HTTP `206 Partial Content` byte-range seeking and optional attachment download |
| `GET` | `/api/media/<id>/scene/<n>.png` | Serves rendered mid-scene preview PNG |
| `GET` | `/api/media/<id>/contact_sheet.png` | Serves labeled scene contact sheet PNG |

All job IDs are validated against `^[a-zA-Z0-9_-]{3,80}$` and resolved via `safe_child()` so no arbitrary filesystem paths are ever exposed.

## Local Storage Layout

| Directory | Contents | Tracked in Git? |
| --- | --- | --- |
| `edumotion/models/voices/` | Piper `.onnx` + `.onnx.json` voice models | No (`.gitignore`) |
| `edumotion/assets/captain_spark/` | Cleaned canonical Captain Spark RGBA sprites + Bible | Yes |
| `edumotion/frontend/public/captain_spark/` | Offline UI host sprites | Yes |
| `generated/lesson_plans/` | Structured lesson JSON files | Selected examples tracked |
| `generated/jobs/` | Persistent job state & QA reports | No |
| `generated/audio/` | Per-scene finished WAV narration files | No |
| `generated/previews/` | Per-scene PNG previews & `contact_sheet.png` | No |
| `generated/videos/` | Exported `1280×720` H.264/AAC MP4 films | No |

## Legacy Isolation

The original scripts (`render.py`, `render_working.py`, `render_story_final_v3.py`), source assets (`assets/`), and approved demo video (`videos/captain_spark_pizza_mission_final.mp4`) are never modified or written to by `edumotion/`.
