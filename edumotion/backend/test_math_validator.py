"""Regression tests for deterministic math & probability quiz validation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from math_validator import (
    check_fraction_claims,
    check_simple_equations,
    parse_fraction_expr,
    strip_option_prefix,
    validate_and_repair_lesson_math,
)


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


def test_word_and_digit_fraction_claims() -> None:
    assert parse_fraction_expr("one third") == parse_fraction_expr("1/3")
    assert parse_fraction_expr("two-fifths") == parse_fraction_expr("2/5")
    assert parse_fraction_expr("three quarters") == parse_fraction_expr("3/4")
    assert parse_fraction_expr("five fifteenths") == parse_fraction_expr("1/3")
    assert parse_fraction_expr("one over two") == parse_fraction_expr("1/2")

    # Must catch the exact false claim from the regenerated fractions video!
    bad_cmp = check_fraction_claims("One third is actually larger than two fifths, even though three is bigger than five.")
    assert any("1/3" in x and "2/5" in x for x in bad_cmp), bad_cmp
    assert any("3 is not > 5" in x for x in bad_cmp), bad_cmp

    # False word sum & equivalence
    bad_sum = check_fraction_claims("One half plus one third equals two fifths.")
    assert any("5/6" in x and "2/5" in x for x in bad_sum), bad_sum
    bad_eq = check_fraction_claims("When converted to a common denominator of fifteen, one third becomes five fifths.")
    assert any("1/3" in x and "1" in x for x in bad_eq), bad_eq

    # True claims must pass cleanly
    assert check_fraction_claims("Two quarters plus one quarter gives us three quarters.") == []
    assert check_fraction_claims("Two fifths is larger than one third.") == []
    assert check_fraction_claims("1/2 + 1/4 = 3/4.") == []

    # Attributed myths must NOT false-trigger
    assert check_fraction_claims("Many students wrongly think one quarter is larger than one half.") == []

    # Quiz wrong answer key caught deterministically
    lesson = {
        "topic": "Fractions",
        "story_arc": "Comparing slices.",
        "scenes": [{"scene_number": 1, "narration": "One third is actually larger than two fifths."}],
        "quick_check": {
            "question": "Which fraction is larger: one third or two fifths?",
            "options": ["One third", "Two fifths", "They are equal"],
            "correct_answer": "One third",
            "explanation": "One third becomes five fifths, which is larger than two fifths.",
        },
    }
    rep = validate_and_repair_lesson_math(lesson)
    assert len(rep["math_errors"]) >= 3, rep["math_errors"]
    assert any("Scene 1 narration" in e for e in rep["math_errors"]), rep["math_errors"]
    assert any("Quiz answer error" in e for e in rep["math_errors"]), rep["math_errors"]
    assert any("Quiz explanation" in e for e in rep["math_errors"]), rep["math_errors"]
    print("PASS: test_word_and_digit_fraction_claims")


def test_labelled_mistake_exemption_scope() -> None:
    # 1. Clearly labelled mistake expressions MUST be exempt (must NOT block!)
    assert check_fraction_claims("1/2 + 1/3 = 2/5 (WRONG)") == []
    assert check_fraction_claims("Common mistake: 1/2 + 1/3 = 2/5.") == []
    assert check_fraction_claims("Don't write: 1/2 + 1/3 = 2/5.") == []
    assert check_fraction_claims("1/2 + 1/3 = 2/5 [incorrect]") == []
    assert check_fraction_claims("Saying 1/2 + 1/3 = 2/5 is wrong.") == []
    assert check_fraction_claims("One third is larger than two fifths (incorrect).") == []

    # 2. Only the labelled expression is exempt — a second UNLABELLED error in the SAME sentence MUST still block!
    mixed = check_fraction_claims("1/2 + 1/3 = 2/5 (WRONG), so actually 1/2 + 1/3 = 2/6.")
    assert mixed and all("2/6" in m and "2/5" not in m for m in mixed), mixed

    mixed_rev = check_fraction_claims("1/2 + 1/3 = 2/6, unlike 1/2 + 1/3 = 2/5 (WRONG).")
    assert mixed_rev and all("2/6" in m and "2/5" not in m for m in mixed_rev), mixed_rev

    # 3. Unlabelled wrong expressions MUST still block
    unlabelled = check_fraction_claims("Adding slices gives 1/2 + 1/3 = 2/5.")
    assert any("2/5" in e for e in unlabelled), unlabelled

    # 4. Wrong quiz answer key MUST STILL BLOCK even when a mistake label exists in the lesson or answer!
    lesson_bad_key = {
        "topic": "Fractions",
        "story_arc": "Adding fractions.",
        "scenes": [{"scene_number": 1, "narration": "A common mistake is 1/2 + 1/3 = 2/5 (WRONG)."}],
        "quick_check": {
            "question": "What is 1/2 + 1/3?",
            "options": ["1/2 + 1/3 = 2/5 (WRONG)", "5/6", "2/5"],
            "correct_answer": "1/2 + 1/3 = 2/5 (WRONG)",
            "explanation": "Add top and bottom.",
        },
    }
    rep = validate_and_repair_lesson_math(lesson_bad_key)
    assert any("Quiz correct_answer" in e or "Quiz answer error" in e for e in rep["math_errors"]), rep["math_errors"]
    assert not any("Scene 1 narration" in e for e in rep["math_errors"]), rep["math_errors"]
    # 5. Negated labels must NEVER exempt a wrong expression!
    negated_cases = [
        "This is not wrong: 1/2 + 1/3 = 2/5.",
        "This isn't incorrect: 1/2 + 1/3 = 2/5.",
        "This isn’t incorrect: 1/2 + 1/3 = 2/5.",
        "This is not a mistake: 1/2 + 1/3 = 2/5.",
        "This is not a common mistake: 1/2 + 1/3 = 2/5.",
        "No mistake: 1/2 + 1/3 = 2/5.",
        "Never wrong: 1/2 + 1/3 = 2/5.",
        "1/2 + 1/3 = 2/5 is not wrong.",
        "1/2 + 1/3 = 2/5 (not wrong)",
        "1/2 + 1/3 = 2/5 (not a mistake)",
        "1/2 + 1/3 = 2/5 - not incorrect",
        "This is not wrong: one third is larger than two fifths.",
    ]
    for case in negated_cases:
        errs = check_fraction_claims(case)
        assert errs, f"Negated label wrongly exempted expression: {case!r}"

    print("PASS: test_labelled_mistake_exemption_scope")


if __name__ == "__main__":
    test_probability_of_cards_regression()
    test_generic_marble_jar_without_replacement()
    test_fraction_arithmetic_catch()
    test_word_and_digit_fraction_claims()
    test_deck_aces_with_and_without_replacement()
    test_labelled_mistake_exemption_scope()
    print("ALL 6 MATH VALIDATOR TESTS PASSED")
