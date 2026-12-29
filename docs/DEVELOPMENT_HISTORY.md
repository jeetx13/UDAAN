# Development History

This repository preserves the genuine recoverable evolution of EduMotion AI using real original scripts, archived lesson JSON outputs, and the two timestamped backups stored locally (`backups/edumotion_20261229_131938` and `backups/edumotion_v2_20261229_182603`). All Git commits carry their real creation timestamps — no historical dates or unrecoverable intermediate edits were fabricated.

## Stages

### Stage A — Original Captain Spark & Python Video Foundation
- Minimal Pillow + `pyttsx3` + FFmpeg slide builder (`video.py`, `generate.py`, `lesson.json`, `render_original.py`).
- Misconception-specific fraction lesson validator (`content.py`, `library/add_denominators.json`).
- Iterative fraction & story renderers (`render.py`, `render_working.py`, `create_pizza_assets.py`, `render_story.py`, `render_story_fixed.py`, `render_story_final.py`, `render_story_final_v2.py`, `render_story_final_v3.py`).
- Original character sprites (`assets/characters/`), backgrounds (`assets/backgrounds/`), pizza fraction props (`assets/props/`), and the approved demo output (`videos/captain_spark_pizza_mission_final.mp4`).

### Stage B — Universal Local AI Lesson Pipeline
- Standalone universal CLI planner calling local Ollama `gemma4:e2b-it-qat` (`generate_lesson.py`).
- Initial black-hole structured JSON lesson experiment (`generated/lesson_plans/explain-black-holes_20261229_123639.json`).

### Stage C — EduMotion v1 (Recovered from `backups/edumotion_20261229_131938`)
- Isolated `edumotion/` architecture with stdlib Python backend (`config.py`, `tts_worker.py`, `lesson_generator.py`, `scene_renderer.py`, `server.py`) and React + TypeScript + Vite frontend.
- First universal 12-motif procedural renderer, SAPI5 narration, byte-range MP4 streaming, live progress, video library, chapter jumping, and diagnostics.
- Verified with Photosynthesis and Difference Equations lesson plans & MP4 exports.

### Stage D — EduMotion v2 (Recovered from `backups/edumotion_v2_20261229_182603`)
- Applied `charles-skills` methodologies (`charles-unslop`, `charles-design-principles`, `charles-polish`, `charles-scripting-voice`, `charles-explainers-assets`, `charles-3d-explainers`, `charles-cinematic-grade`).
- Complete warm graphite & tungsten-amber screening-room UI redesign; removed Google Fonts CDN for offline operation.
- Upgraded `lesson_generator.py` with natural connected scripting rules and a local second-pass accuracy review.
- Added `narration_prep.py` (LaTeX/units → spoken English & clean Unicode math) and Piper offline neural TTS (`lessac` & `ryan`) with FFmpeg EBU R128 loudness finishing.
- Overhauled `scene_renderer.py` with full-bleed compositions, 19 topic-aware motifs, `cambria.ttc` full math glyph coverage, film grain, and camera motion.
- Added `qa_checker.py` with `ffprobe`, `volumedetect`, `blackdetect`, and contact-sheet generation.
- Tested across Human Heart, Electromagnetic Induction, Differential Equations, Probability of Cards, and AVL Tree.

### Stage E — EduMotion v3: Captain Spark & Deterministic Validation (Current Source)
- Extracted and cleaned all 5 original Captain Spark poses via connected-component masking (`edumotion/assets/captain_spark/`, `edumotion/frontend/public/captain_spark/`) and documented `CHARACTER_BIBLE.md`.
- Added `math_validator.py` (safe `Fraction`-based arithmetic & probability validation) and `test_math_validator.py` (4/4 passing regression tests including the Probability of Cards `25/51` bug).
- Removed fake placeholder labels (`Factor 1`, `Input`, `Stage 1`), replaced boilerplate `code_logic` lines with scene-grounded traces, fixed `misconception_compare` text fitting, and added vector-drawn `card_probability` motif.
- Integrated Captain Spark purposefully across the website UI and non-obstructing video scenes; added accuracy status and Captain Spark host checks to automated QA.
- Verified with Probability of Cards (repaired, `deterministically_verified`), Printing Press (History, `cross_checked_local`), and Refrigerator Heat Transfer (offline test).

## Recoverability Note
Intermediate intra-stage tweaks between Backup 1, Backup 2, and current v3 were not separately snapshotted; commits within each stage reflect genuine per-file/per-module logical boundaries from the exact recoverable snapshots.
