"""Regression tests for deterministic math & probability quiz validation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from math_validator import validate_and_repair_lesson_math, check_simple_equations, strip_option_prefix


def test_probability_of_cards_regression() -> None:
    root_dir = Path(__file__).resolve().parents[2]
    job_path = root_dir / "generated" / "jobs" / "probability-of-cards_181327_26346e.json"
    if job_path.exists():
        data = json.loads(job_path.read_text(encoding="utf-8"))
        lesson = json.loads(json.dumps(data["lesson"]))  # clone; never mutate saved file
    else:
        # Portable fallback fixture matching the original bug report when local job archive is absent
        lesson = {
            "topic": "Probability of Cards",
            "story_arc": "Drawing cards from a standard 52-card deck without replacement.",
            "scenes": [],
            "quick_check": {
                "question": "If you draw one red card and do not replace it, what is the probability that the next card drawn is also red?",
                "options": ["Option A: One out of fifty-two", "Option B: Three out of fifty-one", "Option C: One out of fifty-one"],
                "correct_answer": "Option A: One out of fifty-two",
                "explanation": "Fifty-three out of fifty-one remain.",
            },
        }

    report = validate_and_repair_lesson_math(lesson)
    assert report["deterministically_verified"], f"Expected deterministic verification: {report}"
    assert report["deterministic_status"] == "deterministically_verified"
    assert any("25/51" in opt for opt in lesson["quick_check"]["options"]), lesson["quick_check"]["options"]
    assert lesson["quick_check"]["correct_answer"] == "25/51"
    assert "fifty-three" not in lesson["quick_check"]["explanation"].lower()
    assert any("Impossible probability" in i for i in report["issues_found"]), report["issues_found"]
    print("PASS: test_probability_of_cards_regression")


def test_generic_marble_jar_without_replacement() -> None:
    lesson = {
        "topic": "conditional probability with marbles",
        "story_arc": "Drawing marbles from a jar.",
        "scenes": [],
        "quick_check": {
            "question": "A bag has 4 red marbles and 6 blue marbles. If you draw one red marble without replacement, what is the probability the next marble is also red?",
            "options": ["Option A: 4/10", "Option B: 1/3", "Option C: 6/9"],
            "correct_answer": "Option B: 1/3",
            "explanation": "3 red left out of 9 total gives 3/9 = 1/3.",
        },
    }
    report = validate_and_repair_lesson_math(lesson)
    assert report["deterministic_status"] == "deterministically_verified"
    assert lesson["quick_check"]["correct_answer"] == "1/3"
    assert lesson["quick_check"]["options"] == ["4/10", "1/3", "6/9"]
    print("PASS: test_generic_marble_jar_without_replacement")


def test_fraction_arithmetic_catch() -> None:
    bad = check_simple_equations("People wrongly write 1/2 + 1/3 = 2/5.")
    good = check_simple_equations("Correctly we write 1/2 + 1/3 = 5/6.")
    assert len(bad) == 1, bad
    assert len(good) == 0, good
    assert strip_option_prefix("Option B: 25/51") == "25/51"
    print("PASS: test_fraction_arithmetic_catch")


def test_deck_aces_with_and_without_replacement() -> None:
    lesson = {
        "topic": "card probability",
        "story_arc": "Aces in a deck.",
        "scenes": [],
        "quick_check": {
            "question": "If you draw one ace from a deck without replacement, what is the probability the second card is also an ace?",
            "options": ["4/52", "1/51", "3/52"],
            "correct_answer": "1/51",
            "explanation": "One ace left out of 51.",
        },
    }
    report = validate_and_repair_lesson_math(lesson)
    assert report["deterministic_status"] == "deterministically_verified"
    assert "3/51" in lesson["quick_check"]["correct_answer"]
    print("PASS: test_deck_aces_with_and_without_replacement")


if __name__ == "__main__":
    test_probability_of_cards_regression()
    test_generic_marble_jar_without_replacement()
    test_fraction_arithmetic_catch()
    test_deck_aces_with_and_without_replacement()
    print("ALL 4 MATH VALIDATOR TESTS PASSED")
