"""Tests verifying unresolved math errors block video export after exactly one rewrite."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lesson_generator as lg


def _bad_lesson_json() -> str:
    return json.dumps({
        "title": "Bad Fractions Test",
        "topic": "Fractions",
        "subject": "mathematics",
        "target_age": 13,
        "estimated_duration_seconds": 60,
        "story_arc": "Comparing slices.",
        "learning_objectives": ["Compare fractions"],
        "key_concepts": ["Common denominator"],
        "scenes": [
            {
                "scene_number": 1,
                "title": "Comparison",
                "scene_type": "concept",
                "visual_motif": "equation_build",
                "narration": "One third is actually larger than two fifths.",
                "duration_seconds": 10,
                "formula": "1/3 > 2/5",
                "visual_labels": ["1/3", "2/5"],
            },
            {
                "scene_number": 2,
                "title": "Recap",
                "scene_type": "recap",
                "visual_motif": "recap_cards",
                "narration": "Convert to a common denominator before comparing.",
                "duration_seconds": 10,
            },
            {
                "scene_number": 3,
                "title": "Quick Check",
                "scene_type": "quiz",
                "visual_motif": "quiz_card",
                "narration": "Which fraction is larger: one third or two fifths?",
                "duration_seconds": 10,
            },
        ],
        "recap": ["Two fifths is bigger than one third."],
        "quick_check": {
            "question": "Which fraction is larger: one third or two fifths?",
            "options": ["One third", "Two fifths", "They are equal"],
            "correct_answer": "One third",
            "explanation": "One third becomes five fifths, which is larger than two fifths.",
        },
    })


def test_blocks_when_math_error_persists_after_one_rewrite() -> None:
    calls = {"repair": 0}

    def fake_ollama(messages, model=None, temperature=0.3, num_predict=1500):
        prompt = messages[-1]["content"]
        if "Fix EVERY deterministic mathematical error" in prompt:
            calls["repair"] += 1
            # Return STILL-wrong math to confirm the hard block triggers after 1 rewrite!
            return json.dumps({
                "scenes": [{"scene_number": 1, "narration": "One third is actually larger than two fifths.", "formula": "1/3 > 2/5"}],
                "quick_check": {
                    "question": "Which fraction is larger: one third or two fifths?",
                    "options": ["One third", "Two fifths", "They are equal"],
                    "correct_answer": "One third",
                    "explanation": "Still wrong: one third becomes five fifths.",
                },
            })
        return _bad_lesson_json()

    with tempfile.TemporaryDirectory() as tmp:
        orig_dir = lg.LESSON_PLANS_DIR
        lg.LESSON_PLANS_DIR = Path(tmp)
        try:
            with patch.object(lg, "_call_ollama", side_effect=fake_ollama), patch.object(lg, "_stage_objectives", side_effect=RuntimeError("skip staged")):
                try:
                    lg.generate_lesson_plan("Fractions", age=13, minutes=1, run_review=False)
                    raise AssertionError("Expected MathVerificationBlockedError")
                except lg.MathVerificationBlockedError as exc:
                    assert calls["repair"] == 1, f"Expected exactly 1 rewrite, got {calls['repair']}"
                    assert exc.errors, "Must include blocking reason(s)"
                    assert any("1/3" in e and "2/5" in e for e in exc.errors), exc.errors
                    assert exc.lesson.get("math_blocked") is True
        finally:
            lg.LESSON_PLANS_DIR = orig_dir
    print("PASS: test_blocks_when_math_error_persists_after_one_rewrite")


def test_succeeds_when_one_rewrite_fixes_math() -> None:
    def fake_ollama(messages, model=None, temperature=0.3, num_predict=1500):
        prompt = messages[-1]["content"]
        if "Fix EVERY deterministic mathematical error" in prompt:
            return json.dumps({
                "scenes": [{"scene_number": 1, "narration": "Two fifths is larger than one third because 6/15 is greater than 5/15.", "formula": "2/5 > 1/3"}],
                "quick_check": {
                    "question": "Which fraction is larger: one third or two fifths?",
                    "options": ["One third", "Two fifths", "They are equal"],
                    "correct_answer": "Two fifths",
                    "explanation": "One third equals 5/15 and two fifths equals 6/15, so two fifths is larger.",
                },
            })
        return _bad_lesson_json()

    with tempfile.TemporaryDirectory() as tmp:
        orig_dir = lg.LESSON_PLANS_DIR
        lg.LESSON_PLANS_DIR = Path(tmp)
        try:
            with patch.object(lg, "_call_ollama", side_effect=fake_ollama), patch.object(lg, "_stage_objectives", side_effect=RuntimeError("skip staged")):
                lesson = lg.generate_lesson_plan("Fractions", age=13, minutes=1, run_review=False)
                assert lesson.get("math_blocked") is not True
                assert lesson["quick_check"]["correct_answer"] == "Two fifths"
        finally:
            lg.LESSON_PLANS_DIR = orig_dir
    print("PASS: test_succeeds_when_one_rewrite_fixes_math")


if __name__ == "__main__":
    test_blocks_when_math_error_persists_after_one_rewrite()
    test_succeeds_when_one_rewrite_fixes_math()
    print("ALL MATH BLOCK GATE TESTS PASSED")
