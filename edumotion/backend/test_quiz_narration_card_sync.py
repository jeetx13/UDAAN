"""Tests verifying quiz narration and on-screen card always use the exact same question & options."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lesson_generator import sync_quiz_narration_and_card, validate_and_normalize_lesson


def test_sync_replaces_mismatched_quiz_narration() -> None:
    lesson = {
        "quick_check": {
            "question": "Which fraction is larger: one third or two fifths?",
            "options": ["One third", "Two fifths", "They are equal"],
            "correct_answer": "Two fifths",
            "explanation": "1/3 = 5/15 and 2/5 = 6/15.",
        },
        "scenes": [
            {
                "scene_number": 5,
                "title": "Quick Check Quiz",
                "scene_type": "quiz",
                "visual_motif": "quiz_card",
                "narration": "If you have one half and one third of a pizza, what is their sum?",
                "visual_labels": ["old"],
                "visual_data": {"question": "Old mismatched question?", "options": ["A", "B"]},
            }
        ],
    }
    sync_quiz_narration_and_card(lesson)
    sc = lesson["scenes"][0]
    assert "Which fraction is larger: one third or two fifths?" in sc["narration"], sc["narration"]
    assert "one half and one third" not in sc["narration"].lower(), sc["narration"]
    assert sc["visual_data"]["question"] == lesson["quick_check"]["question"]
    assert sc["visual_data"]["options"] == lesson["quick_check"]["options"]
    assert sc["visual_labels"] == lesson["quick_check"]["options"]
    print("PASS: test_sync_replaces_mismatched_quiz_narration")


def test_normalize_enforces_single_quiz_source() -> None:
    raw = {
        "title": "Fractions",
        "subject": "mathematics",
        "scenes": [
            {"scene_number": 1, "title": "Intro", "scene_type": "concept", "narration": "Split pizza equally.", "duration_seconds": 8},
            {"scene_number": 2, "title": "Add", "scene_type": "example", "narration": "1/4 + 2/4 = 3/4.", "duration_seconds": 8},
            {"scene_number": 3, "title": "Quiz", "scene_type": "quiz", "visual_motif": "quiz_card", "narration": "Unrelated question about cake?", "duration_seconds": 8},
        ],
        "quick_check": {
            "question": "What is 1/4 + 2/4?",
            "options": ["Option A: 3/4", "Option B: 3/8", "Option C: 1/2"],
            "correct_answer": "Option A: 3/4",
            "explanation": "Add numerators when denominators match.",
        },
    }
    norm = validate_and_normalize_lesson(raw, "Fractions", 13, 1)
    qsc = norm["scenes"][-1]
    assert "What is 1/4 + 2/4?" in qsc["narration"], qsc["narration"]
    assert qsc["visual_data"]["options"] == ["3/4", "3/8", "1/2"]
    assert qsc["visual_data"]["question"] == "What is 1/4 + 2/4?"
    print("PASS: test_normalize_enforces_single_quiz_source")


if __name__ == "__main__":
    test_sync_replaces_mismatched_quiz_narration()
    test_normalize_enforces_single_quiz_source()
    print("ALL QUIZ SYNC TESTS PASSED")
