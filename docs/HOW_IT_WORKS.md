# How UDAAN (EduMotion AI) Works — Topic to MP4

This guide explains in plain English how a typed topic turns into a playable MP4 video completely offline on your computer.

## The short version

1. You type a topic (like *"How does the human heart work?"*) in the web app.
2. The browser sends that request to the local Python server.
3. The Python server asks your local AI model (through Ollama) to write the lesson plan, facts, script, and scene list.
4. A math checker and a review step catch errors before rendering starts.
5. A local text-to-speech worker turns each scene's script into WAV audio.
6. The renderer draws every frame of every scene, places the character where helpful, and streams frames into FFmpeg to create scene MP4s and stitch them together.
7. A quality checker inspects the final MP4 and makes a preview contact sheet.
8. You watch, answer the quiz, or download the MP4 right in the app.

Nothing leaves your computer during generation.

## File-by-file map

### Web app (`edumotion/frontend/`)
- `index.html` — Page shell and inline SVG favicon (no external fonts or CDN links).
- `src/main.tsx` — Boots the React app.
- `src/types.ts` — Shared TypeScript shapes for jobs, lessons, scenes, voices, quizzes, and health checks.
- `src/api.ts` — Calls the local backend (`/api/...`) and formats durations, sizes, and dates.
- `src/App.tsx` — Holds app state, saved preferences, active job polling, and switches between views.
- `src/components/Sidebar.tsx` — Left navigation rail (`Create`, `My Videos`, `How it works`, `Settings`).
- `src/components/CreateView.tsx` — Where you choose options, enter a topic, and start generation.
- `src/components/JobWorkspace.tsx` — Shows live progress, the video player, chapter list, lesson notes, quiz, scene previews, and quality checks.
- `src/components/VideosView.tsx` — Your saved library of rendered videos.
- `src/components/HowItWorksView.tsx` — Short in-app summary of the pipeline.
- `src/components/SettingsView.tsx` — Defaults and live local system checks (Ollama, model, FFmpeg, voice engine, disk space).
- `src/index.css` — All colours, fonts (`Cambria` + `Segoe UI`), spacing, and mobile layouts.

### Local backend (`edumotion/backend/`)
- `config.py` — Defines safe project folders (`generated/videos`, `generated/audio`, `generated/previews`, `generated/jobs`, etc.), allowed job ID format, and `PROTECTED_PATHS` that code must never overwrite.
- `server.py` — Local HTTP API on `http://127.0.0.1:8000`. Starts jobs, serves live progress, streams MP4 files with seeking (`206 Partial Content`), serves preview images, and handles deletes safely inside `generated/`.
- `lesson_generator.py` — Checks Ollama, builds the lesson prompt, validates returned JSON, picks a visual motif per scene, runs math validation and accuracy review, and saves the lesson plan JSON.
- `math_validator.py` — Safe Python checker (no `eval` or `exec`) using `fractions.Fraction`. Catches impossible probabilities (above 1), checks simple fraction/number equations, strips duplicate `"Option A:"` prefixes, and repairs sequential card/urn probability quizzes.
- `narration_prep.py` — Cleans raw LaTeX/symbols into readable Unicode for the screen (`clean_display_math`) and natural spoken English for audio (`prepare_for_tts`).
- `tts_worker.py` — Runs as a separate subprocess per scene to create WAV narration using offline neural voices (Piper) or Windows SAPI5 (`pyttsx3`), then finishes audio with FFmpeg (filtering, silence trim, loudness normalisation).
- `scene_renderer.py` — Draws every video frame with Pillow (backgrounds, diagrams, characters, captions, transitions, camera motion), pipes raw frames directly into FFmpeg, saves mid-scene preview PNGs, and stitches scene MP4s into the final MP4.
- `qa_checker.py` — Runs `ffprobe`, loudness check (`volumedetect`), black-frame check (`blackdetect`), LaTeX leak check, structure checks, and builds `contact_sheet.png`.
- `test_math_validator.py` — Automated regression tests for `math_validator.py`.

### Saved data and assets
- `edumotion/assets/captain_spark/` — Canonical character PNG poses and `CHARACTER_BIBLE.md`.
- `edumotion/models/voices/` — Local offline voice model files (ignored by Git).
- `generated/` — All runtime outputs: `lesson_plans/`, `jobs/`, `audio/`, `previews/`, `videos/`.
- Protected root files (`render.py`, `render_working.py`, `render_story_final_v3.py`, `videos/captain_spark_pizza_mission_final.mp4`) are preserved and never edited by EduMotion.

## Exact step-by-step data flow

```text
User topic
  -> POST /api/jobs (server.py)
  -> check_ollama() & generate_lesson_plan() (lesson_generator.py)
  -> validate_and_repair_lesson_math() (math_validator.py)
  -> prepare_for_tts() (narration_prep.py)
  -> tts_worker.py -> WAV per scene (Piper or SAPI5 + FFmpeg finishing)
  -> scene_renderer.py -> rawvideo pipe -> FFmpeg scene MP4s -> concat final MP4
  -> qa_checker.py -> ffprobe / volumedetect / blackdetect / contact_sheet.png
  -> saved job JSON -> GET /api/jobs/<id> & GET /api/media/<id>/video.mp4
```
