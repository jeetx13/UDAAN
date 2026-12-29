# EduMotion AI

**A universal, 100% offline educational film studio — guided by Captain Spark.**

Enter any educational topic and EduMotion AI plans the lesson, reviews accuracy, synthesizes natural offline neural narration, directs topic-specific 2D/2.5D animated visuals, integrates Captain Spark where appropriate, runs automated quality checks, and exports a playable `1280×720` H.264/AAC MP4 video — completely locally with no cloud APIs or runtime internet requirement.

---

## Key Features

- **Universal Topic Generation:** Works on arbitrary subjects (Physics, Biology, Mathematics, History, Computer Science, Chemistry, and general topics) with no hardcoded templates.
- **Local AI Brain (`Ollama` + `gemma4:e2b-it-qat`):** Produces structured lesson JSON (objectives, running example, misconception check, scene plan, visual direction, camera movement, narration, recap, and quiz) plus a second-pass local accuracy review.
- **Deterministic Math & Probability Validation:** Uses Python's `fractions.Fraction` safely (zero `eval`/`exec`) to verify arithmetic/fraction equalities, catch impossible probabilities (`> 1`), strip redundant option prefixes, and repair sequential card/urn probability quizzes (e.g., drawing without replacement → `25/51`).
- **Recurring Official Host — Captain Spark:** Reuses the cleaned original RGBA sprites (`idle`, `talk`, `point`, `point_left`, `think`, `excited`) documented in [`edumotion/assets/captain_spark/CHARACTER_BIBLE.md`](edumotion/assets/captain_spark/CHARACTER_BIBLE.md). Automatically steps aside on dense full-frame technical shots so the concept owns the frame.
- **Cinematic Procedural Motion Engine:** 19 topic-adaptive visual motifs (anatomical 4-chamber heart cutaway, solenoid/magnet electromagnetic induction, rotating AC generator coil, discrete vs. continuous comparison, synchronized spring-mass ODE curves, vector Ace-of-Hearts probability demonstration, progressive equations with Cambria serif math glyphs, myth-vs-reality splits, timelines, and topic-grounded code traces), subtle film grain, camera movement, and natural sentence-boundary captions.
- **Offline Neural Narration:** Local Piper ONNX neural voices (`lessac` Warm teacher & `ryan` Calm documentary narrator) with automatic Windows SAPI5 (`pyttsx3`) fallback, LaTeX-to-speech preprocessing, and FFmpeg EBU R128 loudness finishing.
- **Automated Quality Assurance:** Verifies container/codecs via `ffprobe`, loudness/clipping via `volumedetect`, blank frames via `blackdetect`, LaTeX leaks, lesson structure, accuracy status, and Captain Spark host coverage, and builds a labeled `contact_sheet.png`.
- **Editorial Screening-Room UI:** React + TypeScript + Vite interface built on a warm graphite and tungsten-amber design system with zero remote CDN links, zero Google Fonts, reload job recovery, synced chapter navigation, interactive Quick Check quizzes, and live offline diagnostics.

---

## Project Structure

```text
AdaptiveLearningDemo/
├── edumotion/
│   ├── assets/captain_spark/       # Cleaned canonical RGBA sprites + CHARACTER_BIBLE.md
│   ├── backend/
│   │   ├── config.py               # Safe path boundaries & environment constants
│   │   ├── lesson_generator.py     # Ollama lesson planner, motif router & review pass
│   │   ├── math_validator.py       # Deterministic Fraction/probability/quiz validator
│   │   ├── narration_prep.py       # LaTeX/symbol → spoken English & clean Unicode math
│   │   ├── tts_worker.py           # Isolated Piper neural + SAPI5 subprocess worker
│   │   ├── scene_renderer.py       # Procedural 2D/2.5D motion engine + Captain Spark + FFmpeg
│   │   ├── qa_checker.py           # ffprobe/volumedetect/blackdetect QA + contact sheets
│   │   ├── server.py               # Stdlib ThreadingHTTPServer REST & byte-range streaming API
│   │   └── test_math_validator.py  # Regression tests incl. Probability of Cards (25/51)
│   ├── frontend/
│   │   ├── public/captain_spark/   # Offline bundled host sprites
│   │   └── src/                    # React + TypeScript studio UI (6 views)
│   └── start_edumotion.ps1         # One-command Windows launcher
├── assets/                         # Original legacy Captain Spark & pizza-mission assets
├── library/                        # Legacy validated fraction lesson JSON
├── generated/lesson_plans/         # Archived structured lesson JSON examples
├── videos/                         # Approved legacy Captain Spark pizza mission MP4
├── docs/                           # Architecture, history, offline setup & testing guides
├── render*.py, content.py,         # Preserved original Python video scripts
│   generate*.py, video.py
└── requirements.txt                # Initial legacy Python dependencies
```

---

## Quick Start (Windows 11)

Prerequisites: **Python 3.12**, **Node.js**, **FFmpeg 9.x** (`ffmpeg` + `ffprobe` on `PATH`), and **Ollama** with `gemma4:e2b-it-qat`.

See [`docs/OFFLINE_SETUP.md`](docs/OFFLINE_SETUP.md) for full dependency and Piper voice-model preparation before going offline.

### Launch with One Command

```powershell
powershell -ExecutionPolicy Bypass -File D:\AI\AdaptiveLearningDemo\edumotion\start_edumotion.ps1
```

### Or Launch Manually (Two Terminals)

```powershell
# Terminal 1 — Backend API (http://127.0.0.1:8000)
Set-Location D:\AI\AdaptiveLearningDemo\edumotion\backend
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -u server.py

# Terminal 2 — Frontend Studio (http://127.0.0.1:5173)
Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
npm run dev
```

Open **http://127.0.0.1:5173**, enter any topic, and click **Create film**.

---

## Running Tests & Builds

```powershell
# Deterministic math & Probability of Cards regression suite
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\test_math_validator.py

# Backend syntax verification
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m py_compile D:\AI\AdaptiveLearningDemo\edumotion\backend\*.py

# Frontend TypeScript check & production bundle
Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
npm run build
```

See [`docs/TESTING.md`](docs/TESTING.md) for full verification details and the mandatory disconnected-network acceptance test.

---

## Honest Scope & Limitations

- **Visuals:** Scenes are rendered deterministically with procedural 2D/2.5D motion graphics (Pillow + FFmpeg), not heavy text-to-video diffusion models, so generation stays fast and reliable on a 6 GB VRAM laptop GPU (RTX 4050).
- **Character animation:** Captain Spark uses the 5 canonical approved poses with entrance slide, grounded shadow, and gentle breathing bob (there is no separate mouth-phoneme rig in the source assets).
- **Accuracy labels:** Mathematical/probability problems checked by `math_validator.py` are marked `Deterministically verified`. Other subjects receive `Cross-checked by local review` (same local model, not independent verification) or `Needs manual verification`. Human review is always recommended for scientific nuance and pronunciation.
- **Model weights excluded from Git:** Ollama weights (`gemma4:e2b-it-qat`, ~4.3 GB) and Piper ONNX voice models (~63 MB each) are excluded via `.gitignore` and stored locally during setup.

---

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Pipeline, API endpoints, rendering engine, and offline storage layout.
- [`docs/DEVELOPMENT_HISTORY.md`](docs/DEVELOPMENT_HISTORY.md) — Chronological evolution recovered from original scripts and backups.
- [`docs/OFFLINE_SETUP.md`](docs/OFFLINE_SETUP.md) — Reproducible installation of Ollama, Python packages, Piper voices, and frontend dependencies.
- [`docs/TESTING.md`](docs/TESTING.md) — Automated checks, regression tests, and disconnected-network acceptance test.
- [`edumotion/assets/captain_spark/CHARACTER_BIBLE.md`](edumotion/assets/captain_spark/CHARACTER_BIBLE.md) — Canonical Captain Spark visual specification.
