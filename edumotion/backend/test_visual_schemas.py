"""Standalone Phase 1 regression tests: motif gating, bars_comparison, recap wrapping, and accuracy honesty."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from visual_schemas import validate_visual_data, validate_lesson_visuals


def test_bars_comparison_rejects_missing_numeric_values() -> None:
    scene = {
        "scene_number": 2,
        "title": "Compare Energy Sources",
        "visual_motif": "bars_comparison",
        "visual_labels": ["Solar", "Wind", "Coal"],
        "visual_data": {},
    }
    res = validate_visual_data("bars_comparison", scene)
    assert res["downgraded_from"] == "bars_comparison", res
    assert res["motif"] == "flow_network", res
    assert len(res["errors"]) >= 1
    print("PASS: test_bars_comparison_rejects_missing_numeric_values")


def test_bars_comparison_accepts_real_numeric_values() -> None:
    scene = {
        "scene_number": 2,
        "title": "Deck Breakdown",
        "visual_motif": "bars_comparison",
        "visual_data": {
            "unit": "cards",
            "bars": [
                {"label": "Hearts", "value": 13, "unit": "cards"},
                {"label": "Spades", "value": 13, "unit": "cards"},
                {"label": "Red total", "value": 26, "unit": "cards"},
            ],
        },
    }
    res = validate_visual_data("bars_comparison", scene)
    assert res["ok"] is True
    assert res["motif"] == "bars_comparison"
    assert res["downgraded_from"] is None
    assert [b["value"] for b in res["data"]["bars"]] == [13.0, 13.0, 26.0]
    print("PASS: test_bars_comparison_accepts_real_numeric_values")


def test_bars_comparison_rejects_all_zero_or_nan() -> None:
    scene = {
        "scene_number": 3,
        "title": "Empty Chart",
        "visual_motif": "bars_comparison",
        "visual_data": {"bars": [{"label": "A", "value": 0}, {"label": "B", "value": float("nan")}]},
    }
    res = validate_visual_data("bars_comparison", scene)
    assert res["motif"] == "flow_network"
    assert res["downgraded_from"] == "bars_comparison"
    print("PASS: test_bars_comparison_rejects_all_zero_or_nan")


def test_validate_lesson_visuals_preserves_timeline_dates() -> None:
    lesson = {
        "key_concepts": ["Woodblock", "Movable Type", "Broadsheet"],
        "scenes": [
            {
                "scene_number": 1,
                "visual_motif": "timeline_era",
                "visual_data": {
                    "events": [
                        {"year": "1440", "label": "Gutenberg press"},
                        {"year": "1455", "label": "First printed Bible"},
                    ]
                },
            }
        ],
    }
    out = validate_lesson_visuals(lesson)
    assert out["downgrades"] == []
    assert lesson["scenes"][0]["visual_data"]["events"][0]["year"] == "1440"
    print("PASS: test_validate_lesson_visuals_preserves_timeline_dates")


def test_recap_cards_does_not_truncate_long_points() -> None:
    long_pt = "Plants absorb sunlight in chloroplasts, split water molecules to release oxygen, and store chemical energy inside glucose molecules that feed both the plant and animals."
    lesson = {"recap": [long_pt]}
    res = validate_visual_data("recap_cards", {"visual_motif": "recap_cards"}, lesson)
    assert res["ok"] is True
    assert res["data"]["points"][0] == long_pt
    print("PASS: test_recap_cards_does_not_truncate_long_points")


if __name__ == "__main__":
    test_bars_comparison_rejects_missing_numeric_values()
    test_bars_comparison_accepts_real_numeric_values()
    test_bars_comparison_rejects_all_zero_or_nan()
    test_validate_lesson_visuals_preserves_timeline_dates()
    test_recap_cards_does_not_truncate_long_points()
    print("ALL PHASE 1 VISUAL SCHEMA TESTS PASSED")
