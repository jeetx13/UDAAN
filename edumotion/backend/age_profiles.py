"""Age-band learning profiles driving script depth, pacing, captions, and visuals (Phase 4)."""

from __future__ import annotations

from typing import Any

AGE_PROFILES: dict[str, dict[str, Any]] = {
    "4-7": {
        "id": "4-7",
        "label": "Early Learners (4–7)",
        "min_age": 4,
        "max_age": 7,
        "default_age": 6,
        "target_words_per_scene": (14, 24),
        "max_on_screen_words": 6,
        "caption_font_size": 28,
        "title_font_size": 26,
        "speech_speed": 0.86,
        "pause_scale": 1.35,
        "character_height": 290,
        "default_calm_motion": True,
        "repetition_hint": "Repeat the one core idea gently using a toy, animal, or everyday home example. Use very short words and friendly sentences.",
        "vocabulary_hint": "Avoid jargon and formulas. Use picture words only (push, pull, light, water, heart pump).",
        "visual_hint": "Big clear pictures, very little text on screen, slow steady pacing, warm encouraging tone.",
    },
    "8-10": {
        "id": "8-10",
        "label": "Primary (8–10)",
        "min_age": 8,
        "max_age": 10,
        "default_age": 9,
        "target_words_per_scene": (20, 34),
        "max_on_screen_words": 10,
        "caption_font_size": 25,
        "title_font_size": 24,
        "speech_speed": 0.93,
        "pause_scale": 1.15,
        "character_height": 262,
        "default_calm_motion": False,
        "repetition_hint": "Restate the main idea once during the example and again in the recap.",
        "vocabulary_hint": "Introduce 1 or 2 real science/math words per scene and explain each immediately.",
        "visual_hint": "Clear labelled diagrams with simple arrows and one big takeaway per frame.",
    },
    "11-15": {
        "id": "11-15",
        "label": "Middle School (11–15)",
        "min_age": 11,
        "max_age": 15,
        "default_age": 13,
        "target_words_per_scene": (26, 46),
        "max_on_screen_words": 16,
        "caption_font_size": 22,
        "title_font_size": 22,
        "speech_speed": 1.0,
        "pause_scale": 1.0,
        "character_height": 240,
        "default_calm_motion": False,
        "repetition_hint": "Connect cause and effect across the running example and include one misconception fix.",
        "vocabulary_hint": "Use accurate textbook terminology and simple clean Unicode formulas where useful.",
        "visual_hint": "Balanced diagrams, progressive reveals, and concise labels.",
    },
    "16+": {
        "id": "16+",
        "label": "High School & Adult (16+)",
        "min_age": 16,
        "max_age": 99,
        "default_age": 18,
        "target_words_per_scene": (30, 56),
        "max_on_screen_words": 22,
        "caption_font_size": 21,
        "title_font_size": 22,
        "speech_speed": 1.04,
        "pause_scale": 0.92,
        "character_height": 212,
        "default_calm_motion": False,
        "repetition_hint": "Focus on mechanism, mathematical intuition, edge cases, and explicit caveats.",
        "vocabulary_hint": "Use precise technical language, equations, units, and honest limitations.",
        "visual_hint": "Detailed technical diagrams, clean notation, minimal mascot intrusion.",
    },
}

MIN_AGE = 4
MAX_AGE = 99


def clamp_age(age: int | float | str | None, fallback: int = 13) -> int:
    try:
        val = int(round(float(age)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        val = fallback
    return max(MIN_AGE, min(MAX_AGE, val))


def get_age_profile(age: int | str) -> dict[str, Any]:
    if isinstance(age, str) and age in AGE_PROFILES:
        return dict(AGE_PROFILES[age])
    a = clamp_age(age)
    if a <= 7:
        return dict(AGE_PROFILES["4-7"])
    if a <= 10:
        return dict(AGE_PROFILES["8-10"])
    if a <= 15:
        return dict(AGE_PROFILES["11-15"])
    return dict(AGE_PROFILES["16+"])


def list_age_profiles() -> list[dict[str, Any]]:
    return [dict(AGE_PROFILES[k]) for k in ("4-7", "8-10", "11-15", "16+")]
