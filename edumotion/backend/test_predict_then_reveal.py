"""Unit tests verifying every lesson gets one predict-then-reveal scene before recap/quiz."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lesson_generator import ensure_predict_then_reveal_scene, validate_and_normalize_lesson


def test_inserts_predict_scene_when_missing() -> None:
    raw = {
        "title": "How Magnets Pull",
        "subject": "physics",
        "scenes": [
            {"scene_number": 1, "title": "Paperclip Puzzle", "scene_type": "hook", "narration": "Why does a magnet pull iron clips without touching them?"},
            {"scene_number": 2, "title": "Magnetic Domains", "scene_type": "concept", "narration": "Tiny domains inside iron line up when near a magnet."},
            {"scene_number": 3, "title": "Recap", "scene_type": "recap", "narration": "Domains align and create a pull."},
        ],
        "quick_check": {
            "question": "What lines up inside iron near a magnet?",
            "options": ["Domains", "Batteries", "Water drops"],
            "correct_answer": "Domains",
            "explanation": "Tiny magnetic domains align together.",
        },
    }
    lesson = validate_and_normalize_lesson(raw, "How magnets pull", age=12, minutes=1)
    scenes = lesson["scenes"]
    think_positions = [i for i, s in enumerate(scenes) if s["scene_type"] == "think" and s["visual_motif"] == "thinking_pause"]
    assert len(think_positions) == 1, think_positions
    think_i = think_positions[0]
    concept_i = next(i for i, s in enumerate(scenes) if s["title"] == "Magnetic Domains")
    recap_i = next(i for i, s in enumerate(scenes) if s["scene_type"] == "recap")
    quiz_i = next(i for i, s in enumerate(scenes) if s["scene_type"] == "quiz")
    assert think_i < concept_i < recap_i < quiz_i, [s["scene_type"] for s in scenes]
    assert [s["scene_number"] for s in scenes] == list(range(1, len(scenes) + 1))
    print("PASS: test_inserts_predict_scene_when_missing")


def test_moves_misplaced_predict_scene_before_recap() -> None:
    lesson = {
        "topic": "Water cycle",
        "subject": "biology",
        "target_age": 6,
        "scenes": [
            {"scene_number": 1, "title": "Hook", "scene_type": "hook", "visual_motif": "cycle_loop", "narration": "Where does rain come from?"},
            {"scene_number": 2, "title": "Recap", "scene_type": "recap", "visual_motif": "recap_cards", "narration": "Water goes round and round."},
            {"scene_number": 3, "title": "Think", "scene_type": "think", "visual_motif": "thinking_pause", "narration": "Guess where puddles go."},
        ],
    }
    changed = ensure_predict_then_reveal_scene(lesson)
    assert changed is True
    assert lesson["scenes"][1]["scene_type"] == "think"
    assert lesson["scenes"][2]["scene_type"] == "recap"
    assert [s["scene_number"] for s in lesson["scenes"]] == [1, 2, 3]
    print("PASS: test_moves_misplaced_predict_scene_before_recap")


def test_keeps_existing_well_placed_predict_scene() -> None:
    lesson = {
        "topic": "Fractions",
        "subject": "mathematics",
        "target_age": 13,
        "scenes": [
            {"scene_number": 1, "title": "Hook", "scene_type": "hook", "visual_motif": "flow_network", "narration": "Two pizza slices."},
            {"scene_number": 2, "title": "Predict", "scene_type": "think", "visual_motif": "thinking_pause", "narration": "Which slice is bigger?"},
            {"scene_number": 3, "title": "Reveal", "scene_type": "concept", "visual_motif": "equation_build", "narration": "Find the common denominator."},
            {"scene_number": 4, "title": "Recap", "scene_type": "recap", "visual_motif": "recap_cards", "narration": "Summary."},
        ],
    }
    changed = ensure_predict_then_reveal_scene(lesson)
    assert changed is False
    assert len(lesson["scenes"]) == 4
    print("PASS: test_keeps_existing_well_placed_predict_scene")


if __name__ == "__main__":
    test_inserts_predict_scene_when_missing()
    test_moves_misplaced_predict_scene_before_recap()
    test_keeps_existing_well_placed_predict_scene()
    print("ALL PREDICT-THEN-REVEAL TESTS PASSED")
