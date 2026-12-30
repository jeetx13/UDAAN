# Testing & Verification Guide

## 1. Deterministic Math & Quiz Regression Suite

```powershell
# Deterministic math & Probability of Cards regression suite
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\test_math_validator.py

# Visual schema validation (bars_comparison real values, timelines, recap length)
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\test_visual_schemas.py

# Phase 1 accuracy, whole-word topic-gated motifs, cell_micro & recap tests
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\test_phase1_accuracy.py

# Phases 3-8 unit tests (pronunciation, age profiles, characters, Manim params, library, Indic, render queue)
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\test_phases_3_to_8.py
```

Covers:
- **Probability of Cards regression:** Reproduces the exact `probability-of-cards` quiz bug (missing `25/51` option & impossible `"fifty-three out of fifty-one"` explanation) and verifies deterministic detection & repair to `25/51`.
- **Generic marble jar without replacement:** Verifies non-card word problems using `Fraction` (ensuring word boundaries never falsely match `"ace"` inside `"replacement"`).
- **Fraction arithmetic check:** Flags `1/2 + 1/3 = 2/5` and accepts `1/2 + 1/3 = 5/6`.
- **Standard deck aces without replacement:** Verifies `3/51`.

## 2. Backend Syntax & Frontend Build

```powershell
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m py_compile `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\config.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\narration_prep.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\math_validator.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\tts_worker.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\qa_checker.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\lesson_generator.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\scene_renderer.py `
  D:\AI\AdaptiveLearningDemo\edumotion\backend\server.py

Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
npm run build
```

## 3. Automated Per-Video QA (`qa_checker.py`)

Every completed render runs 8 automated checks before marking `completed`:
1. `Video stream` — `1280×720`, `h264`, valid fps & duration.
2. `Audio stream` — `aac`, `44100Hz` (or silent mode when disabled).
3. `Loudness` — FFmpeg `volumedetect` mean/peak levels (checks silence & clipping).
4. `Blank frames` — FFmpeg `blackdetect`.
5. `Math formatting` — ensures no raw `$` LaTeX leaked into spoken narration.
6. `Lesson structure` — scene count, recap, and quiz presence.
7. `Accuracy status` — `deterministically_verified`, `cross_checked_local`, or `needs_manual_verification`.
8. `Captain Spark` — reports number of hosted scenes.

Also generates `generated/previews/<job_id>/contact_sheet.png` for visual inspection.

## 4. Mandatory Disconnected-Network Acceptance Test

1. Complete initial setup (`docs/OFFLINE_SETUP.md`).
2. Disconnect Wi-Fi and Ethernet completely.
3. Start EduMotion AI (`edumotion/start_edumotion.ps1`) and open `http://127.0.0.1:5173`.
4. Submit a completely new topic that has never been generated before.
5. Wait for Ollama planning, Piper neural TTS, procedural rendering, FFmpeg assembly, and QA to finish.
6. Verify playback, scrubbing/seeking, audio, and MP4 download directly from the studio.
