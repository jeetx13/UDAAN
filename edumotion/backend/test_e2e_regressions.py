"""Regression tests for real defects caught during the 11-video E2E audit."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lesson_generator import _infer_motif, _is_real_review_issue, _parse_scene_review_payload
from narration_prep import clean_display_math
from scene_renderer import (
    PALETTES,
    _motif_cycle_loop,
    _motif_quiz_card,
    _motif_timeline_era,
    _split_myth_and_reality,
    _wrap_caption_balanced,
)


def test_snake_case_labels_not_subscript_mangled() -> None:
    out = clean_display_math("tricuspid_valve, mitral_valve, one_way_direction")
    assert out == "tricuspid valve, mitral valve, one way direction", repr(out)
    # Real math & chemical subscripts MUST still convert cleanly
    assert "xₙ" in clean_display_math("x_n = 1")
    assert "H₂O" in clean_display_math("H_2O")
    assert "CO₂" in clean_display_math("CO_2")
    print("PASS: test_snake_case_labels_not_subscript_mangled")


def test_latex_text_and_arrows_cleaned() -> None:
    out = clean_display_math(r"\text{Cost} \downarrow \text{ as } \text{Quantity} \uparrow")
    assert "text" not in out.lower(), repr(out)
    assert "↓" in out and "↑" in out, repr(out)
    print("PASS: test_latex_text_and_arrows_cleaned")


def test_reviewer_ignores_non_issues() -> None:
    for non_issue in (
        "",
        "None",
        "None.",
        "None. The analogy is accurate.",
        "No factual or scientific errors found.",
        "No visual mismatch.",
        "N/A",
        "All labels are accurate and aligned.",
    ):
        assert not _is_real_review_issue(non_issue), f"False positive on {non_issue!r}"
    for real_issue in (
        "The compressor compresses a low-pressure gas, not a liquid.",
        "Heat flows from warmer outside to cooler inside, not cold to warm.",
        "Incorrect fraction: 1/2 equals 10/20, not 25/20.",
        "No factual errors found, but the narration says heat flows from cold to hot.",
        "No factual errors found however the diagram labels are swapped.",
        "No visual mismatch, yet the narration skips the condenser step.",
        "No errors found except the date should be 1440.",
    ):
        assert _is_real_review_issue(real_issue), f"Missed real issue {real_issue!r}"

    # Structured reviewer payload prefers explicit boolean flags over text heuristics
    p_true = _parse_scene_review_payload({
        "ok": False,
        "has_factual_issue": True,
        "factual_issue": "No factual errors found, but the narration says heat flows from cold to hot.",
        "has_visual_mismatch": False,
        "visual_mismatch": "",
    })
    assert p_true["ok"] is False and p_true["has_factual_issue"] is True
    assert "cold to hot" in p_true["factual_issue"]

    p_clean = _parse_scene_review_payload({
        "ok": True,
        "has_factual_issue": False,
        "factual_issue": "None",
        "has_visual_mismatch": False,
        "visual_mismatch": "No visual mismatch.",
    })
    assert p_clean["ok"] is True and p_clean["factual_issue"] == "" and p_clean["visual_mismatch"] == ""
    print("PASS: test_reviewer_ignores_non_issues")


def test_misconception_split_and_no_duplication() -> None:
    lesson = {
        "misconception": "Misconception: Refrigerators create cold. Correction: They move heat outside.",
        "scenes": [
            {"scene_number": 1, "visual_motif": "misconception_compare", "narration": "Scene 1."},
            {"scene_number": 2, "visual_motif": "misconception_compare", "narration": "Censorship still existed, but printing spread ideas faster."},
        ],
    }
    m1, r1 = _split_myth_and_reality(lesson["scenes"][0], lesson)
    assert "Correction" not in m1 and "create cold" in m1.lower(), (m1, r1)
    assert "move heat" in r1.lower(), (m1, r1)

    m2, r2 = _split_myth_and_reality(lesson["scenes"][1], lesson)
    assert "refrigerators" not in m2.lower(), (m2, r2)
    assert "printing spread" in r2.lower(), (m2, r2)

    lesson_semi = {"misconception": "The belief that bigger top means bigger fraction; correction: denominator matters too.", "scenes": [{"scene_number": 1, "visual_motif": "misconception_compare"}]}
    m3, r3 = _split_myth_and_reality(lesson_semi["scenes"][0], lesson_semi)
    assert "correction" not in m3.lower() and "denominator" in r3.lower(), (m3, r3)

    lesson_rb = {"misconception": "Rainbows are made by magic, corrected by explaining that white sunlight splits inside raindrops.", "scenes": [{"scene_number": 1, "visual_motif": "misconception_compare"}]}
    m4, r4 = _split_myth_and_reality(lesson_rb["scenes"][0], lesson_rb)
    assert "corrected" not in m4.lower() and "white sunlight splits" in r4.lower(), (m4, r4)

    lesson_rt = {"misconception": "Many children think rainbows are painted on the sky, rather than being formed by light passing through water droplets.", "scenes": [{"scene_number": 1, "visual_motif": "misconception_compare"}]}
    m5, r5 = _split_myth_and_reality(lesson_rt["scenes"][0], lesson_rt)
    assert "rather than" not in m5.lower() and "water droplets" in r5.lower(), (m5, r5)

    lesson_cbe = {"misconception": "The belief that rainbows are painted by angels, corrected by explaining they are formed by sunlight passing through water droplets.", "scenes": [{"scene_number": 1, "visual_motif": "misconception_compare"}]}
    m6, r6 = _split_myth_and_reality(lesson_cbe["scenes"][0], lesson_cbe)
    assert "corrected by explaining" not in m6.lower() and "sunlight passing" in r6.lower(), (m6, r6)

    lesson_wh = {"misconception": "Students often believe that larger denominators always represent larger fractions, whereas the actual size depends on both the numerator and denominator.", "scenes": [{"scene_number": 1, "visual_motif": "misconception_compare"}]}
    m7, r7 = _split_myth_and_reality(lesson_wh["scenes"][0], lesson_wh)
    assert "whereas" not in m7.lower() and "numerator and denominator" in r7.lower(), (m7, r7)
    print("PASS: test_misconception_split_and_no_duplication")


def test_orbit_gravity_gated_to_astronomy_topics() -> None:
    sc = {"title": "Three Friends Needed", "purpose": "You need sun, raindrops, and your eye", "scene_type": "example", "visual_motif": "orbit_gravity"}
    m = _infer_motif(sc, "Why do rainbows appear after rain?", "physics", 2, 6)
    assert m != "orbit_gravity", f"Leaked orbit_gravity into rainbow lesson: {m}"
    sc_orb = {"title": "Planetary Orbit", "purpose": "Gravity pulls the planet", "scene_type": "concept"}
    assert _infer_motif(sc_orb, "How does gravity keep planets in orbit?", "physics", 1, 5) == "orbit_gravity"
    print("PASS: test_orbit_gravity_gated_to_astronomy_topics")


def test_timeline_never_adds_placeholder_labels() -> None:
    img = Image.new("RGBA", (1280, 720), (22, 17, 14, 255))
    draw = ImageDraw.Draw(img)
    texts: list[str] = []
    orig_text = draw.text
    orig_ml = draw.multiline_text
    draw.text = lambda pos, txt, *a, **k: (texts.append(str(txt)), orig_text(pos, txt, *a, **k))  # type: ignore[method-assign]
    draw.multiline_text = lambda pos, txt, *a, **k: (texts.append(str(txt)), orig_ml(pos, txt, *a, **k))  # type: ignore[method-assign]
    _motif_timeline_era(draw, (52, 72, 1228, 566), 3.0, PALETTES["history"], {"visual_labels": ["1450s", "1600s", "1700s"]}, {})
    joined = " ".join(texts)
    for banned in ("Origin", "Shift", "Spread", "Legacy"):
        assert banned not in joined, f"Fake placeholder {banned!r} leaked into timeline: {texts}"
    print("PASS: test_timeline_never_adds_placeholder_labels")


def test_balanced_captions_and_long_quiz_options() -> None:
    lines = _wrap_caption_balanced("Inside, a special fluid called refrigerant turns from liquid to gas while sucking up heat.", 84)
    assert len(lines) == 2 and len(lines[1].split()) >= 4, lines

    img = Image.new("RGBA", (1280, 720), (13, 21, 19, 255))
    draw = ImageDraw.Draw(img)
    _motif_quiz_card(
        draw,
        (240, 72, 1228, 566),
        3.0,
        PALETTES["biology"],
        {},
        {
            "quick_check": {
                "question": "Which statement describes the left side of the heart?",
                "options": [
                    "It pumps deoxygenated blood to the lungs.",
                    "It receives oxygen-rich blood from the lungs and pumps it to the body.",
                    "It mixes oxygenated and deoxygenated blood together.",
                ],
            }
        },
    )
    _motif_cycle_loop(
        draw,
        (240, 72, 1228, 566),
        2.0,
        PALETTES["physics"],
        {"visual_labels": ["Evaporator Coil", "Phase Change (Liquid to Gas)", "Compressor", "Condenser Coil"]},
        {},
    )
    print("PASS: test_balanced_captions_and_long_quiz_options")


if __name__ == "__main__":
    test_snake_case_labels_not_subscript_mangled()
    test_latex_text_and_arrows_cleaned()
    test_reviewer_ignores_non_issues()
    test_misconception_split_and_no_duplication()
    test_timeline_never_adds_placeholder_labels()
    test_balanced_captions_and_long_quiz_options()
    test_orbit_gravity_gated_to_astronomy_topics()
    print("ALL E2E REGRESSION TESTS PASSED")
