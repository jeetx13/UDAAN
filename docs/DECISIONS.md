# Architectural & Implementation Decisions

Log of engineering decisions made autonomously during the UDAAN (EduMotion AI) Phases 0–9 overhaul on branch `feat/udaan-overhaul`.

## Phase 0 — Baseline
- **Decision:** Made `test_math_validator.py` resolve the repository root dynamically (`Path(__file__).resolve().parents[2]`) and include an inline fallback fixture reproducing the original Probability of Cards bug when the local `generated/jobs/` archive is absent.
  - **Why:** Keeps tests portable across clones while still verifying the exact historical job file when present.
- **Decision:** Rendered the 5 baseline before-set topics directly into `generated/baseline_phase0/` (ignored by Git) using the existing `lesson_generator` + `scene_renderer` pipeline before any accuracy or rendering edits.
  - **Why:** Preserves clean before/after comparison artifacts without polluting user `generated/videos/` history or Git.
