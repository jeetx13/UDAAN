"""Phase 1 regression tests: whole-word topic-gated motifs, cell_micro fix, bars_comparison, recap cards."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lesson_generator import _infer_motif, validate_and_normalize_lesson
from scene_renderer import PALETTES, _motif_bars_comparison, _motif_cell_micro, _motif_recap_cards


def test_chamber_in_photosynthesis_never_picks_heart() -> None:
    scene = {
        "title": "The Reaction Chamber",
        "purpose": "Explain how the air chamber inside the leaf stores carbon dioxide.",
        "visual_description": "Inside the chamber, sunlight strikes chlorophyll.",
        "main_subject": "leaf chamber",
        "scene_type": "concept",
        "visual_motif": "heart_pump",
    }
    motif = _infer_motif(scene, "How does photosynthesis work?", "biology", 1, 5)
    assert motif != "heart_pump", f"Leaked heart_pump into photosynthesis: {motif}"
    print(f"PASS: test_chamber_in_photosynthesis_never_picks_heart -> {motif}")


def test_human_heart_still_picks_heart_pump() -> None:
    scene = {
        "title": "Four Chambers of the Heart",
        "purpose": "Show how the atrium and ventricle pump blood.",
        "visual_description": "Cutaway heart showing all four chambers.",
        "main_subject": "human heart",
        "scene_type": "concept",
    }
    motif = _infer_motif(scene, "How does the human heart work?", "biology", 1, 5)
    assert motif == "heart_pump", motif
    print("PASS: test_human_heart_still_picks_heart_pump")


def test_wave_em_generator_topic_gated() -> None:
    # 'microwave' must NOT match whole word 'wave'; 'coil' in history must NOT match em_induction
    s_bio = {"title": "Microwave Heating", "scene_type": "concept", "visual_motif": "wave_energy", "purpose": "cell effect"}
    assert _infer_motif(s_bio, "How photosynthesis works", "biology", 0, 5) != "wave_energy"

    s_grav = {"title": "Orbital Pull", "scene_type": "concept", "visual_motif": "em_induction", "purpose": "planet attraction"}
    assert _infer_motif(s_grav, "How gravity holds planets", "physics", 0, 5) != "em_induction"

    s_hist = {"title": "Generator of Ideas", "scene_type": "concept", "visual_motif": "generator_coil", "purpose": "spread of books"}
    assert _infer_motif(s_hist, "How the printing press changed Europe", "history", 0, 5) != "generator_coil"

    # Real EM induction topic DOES match
    s_em = {"title": "Moving Magnet and Coil", "scene_type": "concept", "purpose": "solenoid flux induces current"}
    assert _infer_motif(s_em, "How does electromagnetic induction work?", "physics", 1, 5) == "em_induction"
    print("PASS: test_wave_em_generator_topic_gated")


def test_fallback_pools_never_leak_specialized_apparatus() -> None:
    banned = {"heart_pump", "em_induction", "generator_coil", "wave_energy", "card_probability", "bars_comparison"}
    for subj in ("physics", "biology", "mathematics", "history", "computer_science", "chemistry", "general"):
        for idx in range(6):
            sc = {"title": "Overview", "purpose": "general idea", "scene_type": "concept"}
            m = _infer_motif(sc, "General introduction topic", subj, idx, 6)
            assert m not in banned, f"Fallback leaked {m} for {subj} idx={idx}"
    print("PASS: test_fallback_pools_never_leak_specialized_apparatus")


def test_cell_micro_renders_without_coord_error() -> None:
    img = Image.new("RGBA", (1280, 720), (13, 21, 19, 255))
    draw = ImageDraw.Draw(img)
    _motif_cell_micro(
        draw,
        (52, 72, 1228, 566),
        1.2,
        PALETTES["biology"],
        {"title": "Chloroplast", "visual_labels": ["Chloroplast", "Stomata", "Membrane"]},
        {"key_concepts": ["Light", "Glucose"]},
    )
    print("PASS: test_cell_micro_renders_without_coord_error")


def test_bars_comparison_renders_real_values_or_downgrades() -> None:
    img = Image.new("RGBA", (1280, 720), (17, 17, 22, 255))
    draw = ImageDraw.Draw(img)
    # No numeric data -> must cleanly downgrade without crashing
    _motif_bars_comparison(
        draw,
        (52, 72, 1228, 566),
        1.5,
        PALETTES["mathematics"],
        {"title": "Compare", "visual_labels": ["A", "B"]},
        {"key_concepts": ["A", "B"]},
    )
    # Real numeric data -> renders cleanly
    _motif_bars_comparison(
        draw,
        (52, 72, 1228, 566),
        1.5,
        PALETTES["mathematics"],
        {
            "title": "Deck Suits",
            "visual_data": {
                "unit": "cards",
                "bars": [
                    {"label": "Hearts", "value": 13},
                    {"label": "Clubs", "value": 13},
                    {"label": "Red total", "value": 26},
                ],
            },
        },
        {},
    )
    print("PASS: test_bars_comparison_renders_real_values_or_downgrades")


def test_recap_cards_renders_long_sentences() -> None:
    img = Image.new("RGBA", (1280, 720), (13, 21, 19, 255))
    draw = ImageDraw.Draw(img)
    lesson = {
        "recap": [
            "Plants capture sunlight energy inside chloroplasts and use water plus carbon dioxide to build glucose sugar molecules.",
            "Oxygen gas leaves the leaf through tiny stomata pores as a byproduct that animals breathe in to survive.",
            "Because photosynthesis stores light energy as chemical bonds, it powers almost every food chain on Earth.",
        ]
    }
    _motif_recap_cards(draw, (52, 72, 1228, 566), 3.0, PALETTES["biology"], {"scene_type": "recap"}, lesson)
    print("PASS: test_recap_cards_renders_long_sentences")


if __name__ == "__main__":
    test_chamber_in_photosynthesis_never_picks_heart()
    test_human_heart_still_picks_heart_pump()
    test_wave_em_generator_topic_gated()
    test_fallback_pools_never_leak_specialized_apparatus()
    test_cell_micro_renders_without_coord_error()
    test_bars_comparison_renders_real_values_or_downgrades()
    test_recap_cards_renders_long_sentences()
    print("ALL PHASE 1 ACCURACY TESTS PASSED")
