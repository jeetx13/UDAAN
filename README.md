# UDAAN (EduMotion AI)

**A local, offline educational video studio guided by Captain Spark.**

Enter any educational topic and UDAAN plans a staged lesson, checks mathematical claims deterministically with exact Python fractions, includes a predict-then-reveal pause before explaining the answer, synthesizes offline neural narration, renders 30 FPS 2D/2.5D animations (plus optional data-only Manim templates), runs automated QA checks, and exports a playable `1280×720` H.264/AAC MP4 video — with zero cloud APIs at runtime.

![UDAAN Create workspace](docs/screenshots/create.png)

---

## Key Features

- **Staged Local AI Planning (`Ollama`):** Defaults to **`qwen3.5:4b`** (with **`gemma4:e2b-it-qat`** selectable in Settings). Generates objectives, facts, script, storyboard, and quiz in stages, with optional attached textbook or class notes as the primary source of facts.
- **Exact Math & Probability Verification (`math_validator.py`):** Uses Python `fractions.Fraction` safely (zero `eval`/`exec`) to check digit and word fractions, comparisons, sums, equivalences, sequential card/urn probability quizzes, and quiz answer keys. Clearly labelled mistake examples (e.g., `1/2 + 1/3 = 2/5 (WRONG)`) are exempted individually, while unlabelled errors and wrong quiz answer keys trigger one targeted rewrite and **block video export** if unresolved.
- **Predict-Then-Reveal in Every Lesson:** Every new lesson includes one `thinking_pause` prediction scene before the main answer/recap/quiz so learners guess before watching the reveal (timed pause in exported MP4s, interactive input in the web player).
- **Offline Neural Narration (`tts_worker.py`):**
  - **English (primary):** Kokoro ONNX v1.0 (`kokoro_heart`, `kokoro_bella`, `kokoro_michael`)
  - **English (fallback) + Hindi + Gujarati:** Piper ONNX (`lessac`, `ryan`, `hi_priyamvada`, `gu_google`)
  - **Final fallback:** Windows SAPI5 (`pyttsx3`: David / Zira)
  - Sentence-by-sentence synthesis with prosody tags, custom pronunciation dictionary, speech speed control, voice preview, and FFmpeg EBU R128 loudness finishing.
- **30 FPS Motion Engine & Characters:**
  - Subject-aware Pillow procedural renderer with colour-blind-safe (Okabe–Ito) and calm-motion options, age profiles (`4–7`, `8–10`, `11–15`, `16+`), sentence-timed captions, and HarfBuzz Indic text shaping (`Nirmala.ttc`) for Hindi and Gujarati.
  - Optional data-only **Manim** templates (`quadratic_graph`, `sine_wave`, `vector_addition`) — never executes model-written code.
  - Plug-in character system featuring **Captain Spark** (canonical poses from [`CHARACTER_BIBLE.md`](edumotion/assets/captain_spark/CHARACTER_BIBLE.md)), **Pip Lantern**, Plain mode, and a safe custom-character builder.
- **Modern Offline UI (Navy / Teal / Amber Refresh):**
  - Local bundled **Plus Jakarta Sans** & **Inter** (`@fontsource`) with Hindi/Gujarati system fallbacks — zero remote font CDNs.
  - **Create:** Banner, 4-step indicator (`Age`, `Character`, `Topic`, `Preview`), sticky summary card (fixed bottom Generate bar on mobile), collapsible Advanced options, editable storyboard preview before rendering, and example topics.
  - **My Videos:** Eagerly loaded thumbnails, search, subject/status filters, sorting, exact status count breakdown matching the sidebar, one primary Play button, and an overflow menu for Download / Delete.
  - **Video Result:** Chapter seeking, predict-then-reveal card, lesson overview, interactive Quick Check, *"Explain it another way"*, save to library, and **Quality checks** collapsed by default. Blocked lessons hide quiz/overview/empty scene cards and display errors once inside the red box.
  - **Library:** Teacher-reviewed lesson library protected by a local salted PBKDF2-SHA256 **teacher PIN** (5-attempt / 5-minute lockout). Setup steps collapse automatically once configured; any edit removes approval.
  - **How it works:** Accurate 5-step visual pipeline timeline.
  - **Settings:** Defaults (synced with backend Ollama models), pronunciation dictionary, and live diagnostics.
- **Single-Worker Queue & Local Safety:** Localhost-only binding (`127.0.0.1`), restricted CORS origins, FIFO single-worker render queue, and protected legacy paths.

![UDAAN My Videos library](docs/screenshots/my-videos.png)

![UDAAN Video result player and quiz](docs/screenshots/video-result.png)

---

## Project Structure

```text
AdaptiveLearningDemo/
├── .github/workflows/ci.yml        # Frontend build + portable stdlib backend tests
├── edumotion/
│   ├── assets/captain_spark/       # Canonical RGBA poses + CHARACTER_BIBLE.md
│   ├── backend/
│   │   ├── config.py               # Default model (qwen3.5:4b), paths, PROTECTED_PATHS
│   │   ├── lesson_generator.py     # Staged planner, predict-then-reveal, review & math block gate
│   │   ├── math_validator.py       # Exact Fraction checker + labelled-mistake exemption
│   │   ├── visual_schemas.py       # Per-motif visual data validation
│   │   ├── narration_prep.py       # LaTeX/symbol cleanup for spoken text & display
│   │   ├── pronunciation_dict.py   # Offline pronunciation overrides + sentence tagging
│   │   ├── tts_worker.py           # Kokoro ONNX + Piper ONNX + SAPI5 worker
│   │   ├── age_profiles.py         # 4–7, 8–10, 11–15, 16+ pacing & style profiles
│   │   ├── characters.py           # Plug-in guide folders + custom character safety blocklist
│   │   ├── indic_text.py           # HarfBuzz shaping for Hindi & Gujarati (Nirmala.ttc)
│   │   ├── manim_templates.py      # Optional safe data-only Manim templates
│   │   ├── scene_renderer.py       # 30 FPS Pillow compositor + FFmpeg assembly
│   │   ├── qa_checker.py           # ffprobe, loudness, blank-frame & contact sheet QA
│   │   ├── lesson_library.py       # Teacher-reviewed reusable lesson storage
│   │   ├── teacher_auth.py         # Salted PBKDF2 teacher PIN + lockout
│   │   ├── render_queue.py         # Single-worker FIFO queue
│   │   ├── server.py               # ThreadingHTTPServer REST & byte-range streaming API
│   │   └── test_*.py               # Regression & unit test suites
│   ├── frontend/
│   │   ├── public/captain_spark/   # Bundled character sprites
│   │   └── src/                    # React + TypeScript + Vite UI
│   └── start_edumotion.ps1         # One-command Windows launcher
├── docs/                           # Architecture, benchmarks, offline setup, testing, screenshots
├── requirements.txt                # Pinned Python 3.12 runtime dependencies
├── render*.py, videos/             # Preserved legacy Captain Spark files (PROTECTED_PATHS)
└── generated/                      # Runtime videos, previews, jobs & teacher_pin.json (gitignored)
```

---

## Setup & Running Locally (Windows 11)

Prerequisites: **Python 3.12**, **Node.js 22+**, **FFmpeg 9.x** (`ffmpeg` + `ffprobe` on `PATH`), and **Ollama**.

1. **Install Python dependencies:**
   ```powershell
   python -m venv D:\AI\AdaptiveLearningDemo\.venv
   D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install -r D:\AI\AdaptiveLearningDemo\requirements.txt
   ```
   Optional Manim support:
   ```powershell
   D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install manim==0.22.1
   ```
2. **Pull local Ollama models:**
   ```powershell
   ollama pull qwen3.5:4b          # default
   ollama pull gemma4:e2b-it-qat   # optional faster alternative
   ```
3. **Download offline voice models** (excluded from Git — exact sizes, sources, and licences in [`docs/OFFLINE_SETUP.md`](docs/OFFLINE_SETUP.md)):
   - Kokoro v1.0 (`kokoro-v1.0.onnx` + `voices-v1.0.bin`) → `edumotion/models/kokoro/`
   - Piper voices (`lessac`, `ryan`, `hi_priyamvada`, `gu_google`) → `edumotion/models/voices/`
4. **Install frontend dependencies & build:**
   ```powershell
   Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
   npm ci
   npm run build
   ```
5. **Start backend & frontend:**
   ```powershell
   # One command:
   powershell -ExecutionPolicy Bypass -File D:\AI\AdaptiveLearningDemo\edumotion\start_edumotion.ps1

   # Or two terminals:
   # Terminal 1 (API at http://127.0.0.1:8000):
   Set-Location D:\AI\AdaptiveLearningDemo\edumotion\backend
   D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -u server.py

   # Terminal 2 (UI at http://127.0.0.1:5173):
   Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
   npm run dev
   ```

---

## Tests & CI

### GitHub Actions (`.github/workflows/ci.yml`)
Runs automatically on Linux (`ubuntu-latest`) with zero downloaded models or Windows fonts:
- **Frontend:** `npm ci && npm run build` (`tsc -b && vite build`)
- **Backend syntax:** `python -m py_compile edumotion/backend/*.py`
- **Portable stdlib-only tests:**
  - `test_math_validator.py`
  - `test_math_block_gate.py`
  - `test_quiz_narration_card_sync.py`
  - `test_predict_then_reveal.py`
  - `test_visual_schemas.py`
  - `test_teacher_pin.py`

**Explicitly skipped in Linux CI** (run locally on Windows instead):
- `test_e2e_regressions.py` — requires Pillow + Windows fonts via `scene_renderer.py`
- `test_phase1_accuracy.py` — requires Pillow + Windows fonts via `scene_renderer.py`
- `test_phases_3_to_8.py` — asserts `C:\Windows\Fonts\Nirmala.ttc` Indic shaping via `uharfbuzz`
- `test_requirements.py` — imports the full runtime stack (`kokoro-onnx`, `piper-tts`, `pyttsx3`, `onnxruntime`, `uharfbuzz`)

Run all tests locally on Windows:
```powershell
$py = "D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe"
Get-ChildItem edumotion\backend\test_*.py | ForEach-Object { & $py $_.FullName }
```

---

## Honest Limits & Important Notices

- **Needs human teacher review:** Local LLM fact-review catches many issues and exact Python fraction checking blocks unresolved math errors, but scientific nuance, history claims, analogies, and pedagogy still **require human teacher review** before classroom use.
- **Windows-focused:** Development, SAPI5 fallback, `start_edumotion.ps1`, and Indic font shaping (`C:\Windows\Fonts\Nirmala.ttc`) target Windows 11.
- **Hindi & Gujarati are unreviewed:** Both languages are generated offline and explicitly labelled **`pending native speaker review`**; Kokoro does not cover Gujarati (Piper is used).
- **Hindi voice licence (non-commercial):** The Piper Hindi voice (`hi_priyamvada`, AI4Bharat IndicNLP corpus) is licensed **CC BY-NC-SA 4.0 (non-commercial use only)**. The Gujarati voice (`gu_google`, OpenSLR-78) is **CC BY-SA 4.0**. Also note `piper-tts` and `phonemizer` are **GPL-3.0-or-later**. See [`docs/OFFLINE_SETUP.md`](docs/OFFLINE_SETUP.md) for the full licence table.
- **Procedural visuals & canonical sprites:** Videos use deterministic 2D/2.5D motion graphics (not generative diffusion video) and 5 canonical Captain Spark poses so rendering works smoothly on a 6 GB laptop GPU.
- **Model/voice weights & teacher PIN excluded from Git:** Ollama weights, Kokoro/Piper ONNX files, generated videos, and `generated/teacher_pin.json` stay strictly local.

---

## Documentation

- [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md) — Plain-English topic-to-MP4 walkthrough.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System design, API endpoints, and storage boundaries.
- [`docs/OFFLINE_SETUP.md`](docs/OFFLINE_SETUP.md) — Exact model downloads, sizes, and licences.
- [`docs/MODEL_BENCHMARK.md`](docs/MODEL_BENCHMARK.md) — 30-topic `qwen3.5:4b` vs `gemma4:e2b-it-qat` benchmark.
- [`docs/FACT_CHECK.md`](docs/FACT_CHECK.md) — Manual factual claim audit of generated scripts.
- [`docs/STUDENT_TESTING_KIT.md`](docs/STUDENT_TESTING_KIT.md) — Ethical pilot plan, consent & assent templates.
- [`docs/DECISIONS.md`](docs/DECISIONS.md) — Engineering decision log.
- [`docs/TESTING.md`](docs/TESTING.md) — Automated and offline acceptance testing.
- [`docs/DEVELOPMENT_HISTORY.md`](docs/DEVELOPMENT_HISTORY.md) — Evolution from original Captain Spark scripts to UDAAN.
- [`edumotion/assets/captain_spark/CHARACTER_BIBLE.md`](edumotion/assets/captain_spark/CHARACTER_BIBLE.md) — Canonical Captain Spark specification.
