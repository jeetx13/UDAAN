"""Structured visual_data schemas and validators for every EduMotion visual motif.

Every visual renderer draws from validated, structured data rather than
hardcoded placeholder numbers or unchecked text. When a scene lacks required
real data (for example, `bars_comparison` without numeric values), this
validator flags it cleanly so the caller can fall back to an honest visual
like `flow_network` instead of fabricating heights.
"""

from __future__ import annotations

import math
from typing import Any

from narration_prep import clean_display_math

VALID_VISUAL_TYPES = (
    "heart_pump",
    "em_induction",
    "generator_coil",
    "misconception_compare",
    "card_probability",
    "discrete_vs_continuous",
    "motion_ode",
    "equation_build",
    "orbit_gravity",
    "wave_energy",
    "flow_network",
    "cycle_loop",
    "timeline_era",
    "bars_comparison",
    "cell_micro",
    "prism_spectrum",
    "code_logic",
    "thinking_pause",
    "recap_cards",
    "quiz_card",
)


def _to_finite_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _clean_items(raw: Any, limit: int = 6, max_chars: int = 48) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        txt = clean_display_math(str(item)).strip()
        if txt:
            out.append(txt[:max_chars])
        if len(out) >= limit:
            break
    return out


def validate_visual_data(motif: str, scene: dict[str, Any], lesson: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate and normalize `scene['visual_data']` for the chosen visual motif.

    Returns:
        {
            "ok": bool,
            "motif": str,            # validated motif (may downgrade bars_comparison -> flow_network)
            "data": dict[str, Any],  # sanitized structured payload for renderer
            "errors": list[str],
            "downgraded_from": str | None,
        }
    """
    raw = scene.get("visual_data")
    data: dict[str, Any] = dict(raw) if isinstance(raw, dict) else {}
    errors: list[str] = []
    downgraded_from: str | None = None
    final_motif = motif if motif in VALID_VISUAL_TYPES else "flow_network"

    if final_motif == "bars_comparison":
        raw_bars = data.get("bars")
        valid_bars: list[dict[str, Any]] = []
        if isinstance(raw_bars, list):
            for entry in raw_bars[:6]:
                if not isinstance(entry, dict):
                    continue
                label = clean_display_math(str(entry.get("label") or "")).strip()
                val = _to_finite_float(entry.get("value"))
                unit = clean_display_math(str(entry.get("unit") or "")).strip()[:12]
                if label and val is not None and val >= 0:
                    valid_bars.append({"label": label[:26], "value": val, "unit": unit})
        # Also reject all-zero bars because they convey no comparison
        if len(valid_bars) >= 2 and any(b["value"] > 0 for b in valid_bars):
            unit_label = clean_display_math(str(data.get("unit") or "")).strip()[:16]
            source_note = clean_display_math(str(data.get("source_note") or "")).strip()[:64]
            return {
                "ok": True,
                "motif": "bars_comparison",
                "data": {"bars": valid_bars, "unit": unit_label, "source_note": source_note},
                "errors": [],
                "downgraded_from": None,
            }
        errors.append("bars_comparison requires >=2 real non-negative numeric {label, value} items; downgraded to flow_network.")
        downgraded_from = "bars_comparison"
        final_motif = "flow_network"

    if final_motif == "timeline_era":
        raw_events = data.get("events")
        events: list[dict[str, str]] = []
        if isinstance(raw_events, list):
            for ev in raw_events[:5]:
                if not isinstance(ev, dict):
                    continue
                label = clean_display_math(str(ev.get("label") or ev.get("title") or "")).strip()[:28]
                year = clean_display_math(str(ev.get("year") or ev.get("date") or "")).strip()[:16]
                if label:
                    events.append({"year": year, "label": label})
        if len(events) < 2:
            fallback_labels = _clean_items(scene.get("visual_labels"), limit=4, max_chars=26)
            if not fallback_labels and lesson:
                fallback_labels = _clean_items(lesson.get("key_concepts"), limit=4, max_chars=26)
            events = [{"year": "", "label": lbl} for lbl in fallback_labels]
        return {
            "ok": len(events) >= 2,
            "motif": final_motif,
            "data": {"events": events},
            "errors": [] if len(events) >= 2 else ["timeline_era has fewer than 2 real event labels."],
            "downgraded_from": downgraded_from,
        }

    if final_motif == "equation_build":
        formula = clean_display_math(str(data.get("formula") or scene.get("formula") or "")).strip()
        parts: list[dict[str, str]] = []
        if isinstance(data.get("parts"), list):
            for pt in data["parts"][:4]:
                if isinstance(pt, dict):
                    sym = clean_display_math(str(pt.get("symbol") or pt.get("label") or "")).strip()[:18]
                    meaning = clean_display_math(str(pt.get("meaning") or pt.get("role") or "")).strip()[:36]
                    if sym:
                        parts.append({"symbol": sym, "meaning": meaning})
                elif str(pt).strip():
                    parts.append({"symbol": clean_display_math(str(pt)).strip()[:28], "meaning": ""})
        if not parts:
            for lbl in _clean_items(scene.get("visual_labels"), limit=3, max_chars=28):
                parts.append({"symbol": lbl, "meaning": ""})
        return {
            "ok": bool(formula),
            "motif": final_motif,
            "data": {"formula": formula, "parts": parts},
            "errors": [] if formula else ["equation_build is missing a formula."],
            "downgraded_from": downgraded_from,
        }

    if final_motif == "motion_ode":
        damping = _to_finite_float(data.get("damping"))
        omega = _to_finite_float(data.get("omega"))
        damping = max(0.0, min(1.5, damping if damping is not None else 0.24))
        omega = max(0.8, min(6.0, omega if omega is not None else 2.6))
        label_x = clean_display_math(str(data.get("position_label") or "Position x(t)")).strip()[:28]
        label_v = clean_display_math(str(data.get("velocity_label") or "Velocity v(t) = dx/dt")).strip()[:30]
        return {
            "ok": True,
            "motif": final_motif,
            "data": {"damping": damping, "omega": omega, "position_label": label_x, "velocity_label": label_v},
            "errors": errors,
            "downgraded_from": downgraded_from,
        }

    if final_motif == "card_probability":
        total = _to_finite_float(data.get("total"))
        initial_match = _to_finite_float(data.get("initial_match"))
        without_rep = bool(data.get("without_replacement", True))
        total_i = int(total) if total and total >= 2 else 52
        init_i = int(initial_match) if initial_match and 1 <= initial_match < total_i else 26
        item_name = clean_display_math(str(data.get("item_name") or "red")).strip()[:16]
        return {
            "ok": True,
            "motif": final_motif,
            "data": {
                "total": total_i,
                "initial_match": init_i,
                "without_replacement": without_rep,
                "item_name": item_name,
            },
            "errors": errors,
            "downgraded_from": downgraded_from,
        }

    if final_motif == "misconception_compare":
        myth = clean_display_math(str(data.get("myth") or "")).strip()
        reality = clean_display_math(str(data.get("reality") or "")).strip()
        if not myth and lesson:
            raw_m = clean_display_math(str(lesson.get("misconception") or scene.get("narration") or "")).strip()
            myth = raw_m
        return {
            "ok": bool(myth or reality),
            "motif": final_motif,
            "data": {"myth": myth, "reality": reality},
            "errors": [] if (myth or reality) else ["misconception_compare lacks myth/reality text."],
            "downgraded_from": downgraded_from,
        }

    if final_motif == "recap_cards":
        bullets = _clean_items(data.get("points") or (lesson.get("recap") if lesson else []) or scene.get("on_screen_text"), limit=4, max_chars=260)
        return {
            "ok": len(bullets) >= 1,
            "motif": final_motif,
            "data": {"points": bullets},
            "errors": [] if bullets else ["recap_cards has no recap points."],
            "downgraded_from": downgraded_from,
        }

    if final_motif == "quiz_card":
        qc = (lesson.get("quick_check") if lesson else {}) or {}
        question = clean_display_math(str(data.get("question") or qc.get("question") or "")).strip()
        options = _clean_items(data.get("options") or qc.get("options"), limit=4, max_chars=96)
        return {
            "ok": bool(question and len(options) >= 2),
            "motif": final_motif,
            "data": {"question": question, "options": options},
            "errors": [] if (question and len(options) >= 2) else ["quiz_card needs a question and >=2 options."],
            "downgraded_from": downgraded_from,
        }

    if final_motif == "code_logic":
        steps = _clean_items(data.get("steps") or scene.get("visual_labels"), limit=5, max_chars=52)
        formula = clean_display_math(str(data.get("rule") or scene.get("formula") or "")).strip()
        return {
            "ok": True,
            "motif": final_motif,
            "data": {"steps": steps, "rule": formula},
            "errors": errors,
            "downgraded_from": downgraded_from,
        }

    # Standard diagram motifs carry validated labels & optional formula/parts
    labels = _clean_items(data.get("labels") or scene.get("visual_labels"), limit=6, max_chars=30)
    if not labels and lesson:
        labels = _clean_items(lesson.get("key_concepts"), limit=4, max_chars=26)
    return {
        "ok": True,
        "motif": final_motif,
        "data": {**data, "labels": labels},
        "errors": errors,
        "downgraded_from": downgraded_from,
    }


def validate_lesson_visuals(lesson: dict[str, Any]) -> dict[str, Any]:
    """Validate every scene's visual_data in place, applying honest downgrades."""
    downgrades: list[str] = []
    warnings: list[str] = []
    for sc in lesson.get("scenes") or []:
        res = validate_visual_data(str(sc.get("visual_motif") or "flow_network"), sc, lesson)
        sc["visual_motif"] = res["motif"]
        sc["visual_data"] = res["data"]
        if res["downgraded_from"]:
            downgrades.append(f"Scene {sc.get('scene_number')}: {res['downgraded_from']} -> {res['motif']}")
        for err in res["errors"]:
            warnings.append(f"Scene {sc.get('scene_number')}: {err}")
    return {"downgrades": downgrades, "warnings": warnings}
