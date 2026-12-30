# Architectural & Implementation Decisions

Log of engineering decisions made autonomously during the UDAAN (EduMotion AI) Phases 0–9 overhaul on branch `feat/udaan-overhaul`.

## Phase 0 — Baseline
- **Decision:** Made `test_math_validator.py` resolve the repository root dynamically (`Path(__file__).resolve().parents[2]`) and include an inline fallback fixture reproducing the original Probability of Cards bug when the local `generated/jobs/` archive is absent.
  - **Why:** Keeps tests portable across clones while still verifying the exact historical job file when present.
- **Decision:** Rendered the 5 baseline before-set topics directly into `generated/baseline_phase0/` (ignored by Git) using the existing `lesson_generator` + `scene_renderer` pipeline before any accuracy or rendering edits.
  - **Why:** Preserves clean before/after comparison artifacts without polluting user `generated/videos/` history or Git.
- **Note:** During baseline rendering, `heart` completed (`gen=37.5s, ren=30.7s`), while `photosynthesis` hit a pre-existing bug in `_motif_cell_micro` (`ValueError: incorrect coordinate type` caused by unpacking `((lx, ly), target)` as `(lx, ly), target`). Recorded honestly and fixed in Phase 1.

## Phase 1 — Accuracy & Structured Visual Data
- **Decision:** Gated all domain-specific visual motifs (`heart_pump`, `em_induction`, `generator_coil`, `wave_energy`, `card_probability`) behind whole-word regex matching AND topic-level gating, and removed specialized apparatus + `bars_comparison` from generic fallback pools.
  - **Why:** Prevents words like `"chamber"` in a photosynthesis video from putting a human heart on screen.
- **Decision:** Enforced real numeric `visual_data.bars` for `bars_comparison`, downgrading cleanly to `flow_network` when absent.
- **Decision:** Implemented 4-stage generation (`objectives → facts → script/storyboard → per-scene review + single regeneration`). A deterministically verified quiz sets `quiz_verification_status = "deterministically_verified"` without falsely upgrading the entire lesson to `deterministically_verified`.

## Phase 2 — Model Selection & Benchmark
- **Decision:** Pulled `qwen3.5:4b` (3.3 GB total, fits inside RTX 4050 6 GB VRAM) and benchmarked 30 topics across all 4 age groups against `gemma4:e2b-it-qat`. Initial benchmark hit `num_predict=1800` truncation on `gemma4:e2b-it-qat`, so `num_predict` was raised to `2800` (matching production `lesson_generator.py`) for a fair comparison.
- **Outcome:** `qwen3.5:4b` won on accuracy (`30/30` valid JSON, `0` math/prob errors, `28/30` age fit, `43.64s` avg) vs `gemma4:e2b-it-qat` (`30/30` valid JSON, `1` math/prob error on card probability without replacement, `27/30` age fit, `26.82s` avg). Switched `DEFAULT_MODEL` to `qwen3.5:4b`; users can still switch back to `gemma4:e2b-it-qat` in Settings for faster drafts.

## Phase 3 — Voice
- **Decision:** Chose `kokoro-onnx` (0.7.0, ~353 MB total model+voices, runs on already-installed `onnxruntime`, zero PyTorch bloat) over full PyTorch `kokoro`, keeping Piper (`lessac`/`ryan`) and Windows SAPI5 (`david`/`zira`) as automatic fallbacks.
- **Decision:** Synthesized sentence-by-sentence with semantic prosody tags (`hook`, `explain`, `key_point`, `question`, `encouragement`, `recap`) saving side-by-side `.timings.json` files so rendered captions follow actual spoken sentence timings.

## Phase 4 — Animation, Manim, Age Profiles & Characters
- **Decision:** Upgraded `scene_renderer.py` to `30 FPS`, added `4–7`, `8–10`, `11–15`, `16+` age profiles (age limits `4–99`), calm-motion toggle, Okabe-Ito-inspired colour-blind-safe palette toggle, and timed pause bar on `thinking_pause` scenes.
- **Decision:** Built plug-in character folders (`edumotion/assets/characters/<id>/`), preserving Captain Spark untouched and adding original helper bot `Pip Lantern`, plus a safe original geometric custom-character builder with copyrighted/real-person/offensive name blocklist.
- **Decision:** Added strictly data-only Manim templates (`quadratic_graph`, `sine_wave`, `vector_addition`) — zero LLM-written code executed; falls back cleanly to Pillow when Manim isn't installed in `.venv`. (Dry-run showed `manim-0.22.1` pulls ~28 extra deps including `pycairo`/`av`/`scipy`/`moderngl`; keeping Manim optional keeps `.venv` lightweight and stable.)

## Phase 5 — Learning Features
- **Decision:** Built `lesson_library.py` storing teacher-reviewed lessons with explicit human approval only (refusing automated/AI reviewer names), instant reuse of approved lessons matching `(topic, age_group, language)`, and automatic approval revocation on any edit.

## Phase 7 — Hindi & Gujarati
- **Decision:** Detected native `C:\Windows\Fonts\Nirmala.ttc` (covers Devanagari & Gujarati) and installed `uharfbuzz` (`0.57.0`) for HarfBuzz glyph shaping verification because Pillow on Windows ships with `raqm: False`. Both Hindi and Gujarati are explicitly labelled `"pending native speaker review"`. Note honestly: offline Piper/Kokoro voices for Gujarati are NOT installed by default; UI/API reports engine availability transparently rather than pretending Kokoro speaks Gujarati.

## Phase 8 — Cleanup & Safety
- **Decision:** Replaced per-request background threads with a single-worker FIFO `SingleRenderQueue`, restricted CORS strictly to localhost origins (removed wildcard `*`), and moved 5 unused root render scripts (`render_original.py`, `render_story.py`, `render_story_fixed.py`, `render_story_final.py`, `render_story_final_v2.py`) into `legacy/` while preserving all `PROTECTED_PATHS` untouched.

## Phase 9 — Student Testing Kit
- **Decision:** Drafted documentation only (`docs/STUDENT_TESTING_KIT.md`). No students were contacted or tested.

