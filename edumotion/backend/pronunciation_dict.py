"""Offline pronunciation dictionary and sentence-level prosody tagger (Phase 3).

Supports:
- Editable JSON pronunciation dictionary saved in `edumotion/models/pronunciation.json`.
- Sentence-by-sentence splitting with automatic semantic tagging:
  `hook`, `explain`, `key_point`, `question`, `encouragement`, `recap`.
- Distinct speed multipliers and trailing pauses per tag so voiceover breathes
  naturally instead of reading every sentence at a flat metronome rate.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from config import MODELS_DIR

PRON_DICT_PATH = MODELS_DIR / "pronunciation.json"

DEFAULT_PRONUNCIATION: dict[str, str] = {
    "ATP": "A T P",
    "DNA": "D N A",
    "RNA": "R N A",
    "CPU": "C P U",
    "EMF": "E M F",
    "ODE": "O D E",
    "CO2": "carbon dioxide",
    "H2O": "water",
    "O2": "oxygen",
    "Euler": "OY-ler",
    "Faraday": "FAR-uh-day",
    "Gutenberg": "GOO-ten-berg",
    "Bernoulli": "ber-NOO-lee",
    "chloroplast": "KLOR-oh-plast",
    "chloroplasts": "KLOR-oh-plasts",
    "chlorophyll": "KLOR-oh-fil",
    "mitochondria": "my-toh-KON-dree-uh",
    "stomata": "STOH-muh-tuh",
    "atrium": "AY-tree-um",
    "ventricle": "VEN-trih-kul",
    "solenoid": "SOH-luh-noid",
    "galvanometer": "gal-vuh-NOM-uh-ter",
    "capacitor": "kuh-PASS-ih-ter",
    "logarithm": "LOG-uh-rih-thum",
    "photosynthesis": "foh-toh-SIN-thuh-sis",
}

# Prosody controls per sentence tag: (speed_multiplier, pause_after_seconds)
TAG_PROSODY: dict[str, tuple[float, float]] = {
    "hook": (1.03, 0.34),
    "explain": (1.00, 0.24),
    "key_point": (0.93, 0.42),
    "question": (0.96, 0.55),
    "encouragement": (1.02, 0.32),
    "recap": (0.95, 0.38),
}

VALID_SENTENCE_TAGS = tuple(TAG_PROSODY.keys())


def load_pronunciation_dict(path: Path | None = None) -> dict[str, str]:
    target = path or PRON_DICT_PATH
    merged = dict(DEFAULT_PRONUNCIATION)
    if target.exists():
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k, v in raw.items():
                    ks, vs = str(k).strip(), str(v).strip()
                    if ks and vs:
                        merged[ks] = vs
        except Exception:
            pass
    return merged


def save_pronunciation_dict(entries: dict[str, str], path: Path | None = None) -> dict[str, str]:
    target = path or PRON_DICT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    clean: dict[str, str] = {}
    for k, v in entries.items():
        ks, vs = str(k).strip()[:64], str(v).strip()[:96]
        if ks and vs:
            clean[ks] = vs
    target.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return load_pronunciation_dict(target)


def apply_pronunciation_dict(text: str, dictionary: dict[str, str] | None = None) -> str:
    """Replace whole-word technical terms with friendlier TTS phonetic hints."""
    if not text:
        return ""
    d = dictionary if dictionary is not None else load_pronunciation_dict()
    out = text
    # Sort longest terms first so plurals match before singulars
    for term in sorted(d.keys(), key=len, reverse=True):
        repl = d[term]
        if not term or term.lower() == repl.lower():
            continue
        pat = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", flags=re.IGNORECASE)
        out = pat.sub(repl, out)
    return out


def split_sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?।])\s+", cleaned)
    return [p.strip() for p in parts if p.strip()]


def tag_sentence(sentence: str, index: int, total: int, scene_type: str = "concept") -> str:
    """Assign a prosody tag to a single spoken sentence."""
    s = sentence.strip().lower()
    st = (scene_type or "concept").lower()

    if sentence.strip().endswith("?") or any(
        s.startswith(p) for p in ("what ", "why ", "how ", "can you ", "which ", "guess ", "predict ")
    ):
        return "question"
    if any(
        k in s for k in ("great job", "well done", "nice try", "you've got this", "keep going", "no worries", "good thinking", "awesome", "try again")
    ):
        return "encouragement"
    if st == "recap":
        return "recap"
    if st == "hook" and index == 0:
        return "hook"
    if st == "quiz" and "?" in sentence:
        return "question"
    if any(
        k in s for k in ("key idea", "remember", "most important", "in short", "never forget", "always ", "the main rule", "that is why")
    ):
        return "key_point"
    return "explain"


def tag_scene_sentences(
    narration: str,
    scene_type: str = "concept",
    base_speed: float = 1.0,
) -> list[dict[str, Any]]:
    """Return structured sentence items with tag, speed multiplier, and trailing pause."""
    sents = split_sentences(narration)
    total = len(sents)
    base = max(0.7, min(1.35, float(base_speed)))
    items: list[dict[str, Any]] = []
    for idx, text in enumerate(sents):
        tag = tag_sentence(text, idx, total, scene_type)
        mult, pause = TAG_PROSODY[tag]
        items.append(
            {
                "index": idx,
                "text": text,
                "tag": tag,
                "speed": round(max(0.65, min(1.45, base * mult)), 3),
                "pause_after": round(pause, 3),
            }
        )
    return items
