"""Universal educational AI lesson designer & accuracy reviewer (local Ollama).

Applies charles-scripting-voice & charles-explainers-assets principles:
- Whole, connected, natural teacher narration (no robotic openers).
- Exact technical terms introduced in context, preserving cause and effect.
- Concrete running example and explicit misconception handling.
- Second-pass internal accuracy review checking logic, math, and caveats.
- Strict JSON validation & raw LaTeX normalization for clean speech + display.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any

from age_profiles import get_age_profile
from config import DEFAULT_MODEL, LESSON_PLANS_DIR, OLLAMA_CHAT_URL, OLLAMA_TAGS_URL, slugify
from math_validator import strip_option_prefix, validate_and_repair_lesson_math
from narration_prep import clean_display_math
from visual_schemas import validate_lesson_visuals

VALID_SUBJECTS = (
    "physics",
    "biology",
    "mathematics",
    "history",
    "computer_science",
    "chemistry",
    "general",
)

VALID_MOTIFS = (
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

VALID_SCENE_TYPES = (
    "hook",
    "concept",
    "analogy",
    "example",
    "misconception",
    "think",
    "recap",
    "quiz",
)


def check_ollama(model: str = DEFAULT_MODEL, timeout: float = 4.0) -> dict[str, Any]:
    """Return reachability and available models from local Ollama."""
    try:
        req = urllib.request.Request(OLLAMA_TAGS_URL, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
        return {
            "online": True,
            "url": OLLAMA_CHAT_URL,
            "models": models,
            "selected_model": model,
            "model_available": any(m == model or m.startswith(model.split(":")[0]) for m in models),
            "error": None,
        }
    except Exception as exc:
        return {
            "online": False,
            "url": OLLAMA_CHAT_URL,
            "models": [],
            "selected_model": model,
            "model_available": False,
            "error": f"Cannot reach Ollama at localhost:11434 ({exc}). Ensure Ollama is running.",
        }


def _scene_count_for_minutes(minutes: int) -> tuple[int, int]:
    if minutes <= 1:
        return (5, 6)
    if minutes == 2:
        return (6, 7)
    return (7, 8)


def _infer_subject(topic: str, raw_subject: str | None) -> str:
    if raw_subject and raw_subject.lower().strip() in VALID_SUBJECTS:
        return raw_subject.lower().strip()
    t = topic.lower()
    if any(k in t for k in ("heart", "blood", "cell", "dna", "photosyn", "evolution", "brain", "lung", "eco", "virus", "protein", "bio", "plant", "mitosis", "neuron", "organ", "enzyme")):
        return "biology"
    if any(k in t for k in ("differential", "difference", "fraction", "algebra", "calculus", "geometry", "prime", "pythag", "matrix", "probab", "stat", "equation", "derivative", "integral", "math")):
        return "mathematics"
    if any(k in t for k in ("war", "empire", "revolution", "ancient", "renaissance", "civilization", "century", "history", "treaty", "dynasty", "silk road", "rome", "egypt", "printing press", "industrial")):
        return "history"
    if any(k in t for k in ("algorithm", "binary", "neural", "internet", "http", "encrypt", "sort", "recursion", "cpu", "code", "program", "database", "compiler", "machine learning", "tcp", "cache", "fetch")):
        return "computer_science"
    if any(k in t for k in ("atom", "molecule", "bond", "acid", "periodic", "reaction", "chem", "electron", "ph ", "polymer", "catalyst")):
        return "chemistry"
    if any(k in t for k in ("electromagnet", "induction", "faraday", "magnet", "gravity", "black hole", "light", "quantum", "wave", "newton", "relativ", "electric", "energy", "thermodyn", "orbit", "force", "optic", "physics", "planet", "prism", "pendulum", "motion")):
        return "physics"
    return "general"


def _has_word(text: str, terms: tuple[str, ...]) -> bool:
    """Whole-word/phrase regex matching so 'chamber' or 'cardiac' never leak across topics."""
    if not text:
        return False
    for term in terms:
        pat = r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)"
        if re.search(pat, text):
            return True
    return False


def _infer_motif(scene: dict[str, Any], topic: str, subject: str, index: int, total: int) -> str:
    raw = str(scene.get("visual_motif", "")).lower().strip()
    stype = str(scene.get("scene_type", "")).lower().strip()
    title_l = str(scene.get("title", "")).lower()
    topic_l = (topic or "").lower()
    # Inspect the SCENE's own text first (NOT the global topic) so consecutive scenes stay visually distinct!
    scene_text = f"{title_l} {scene.get('purpose', '')} {scene.get('visual_description', '')} {scene.get('main_subject', '')}".lower()

    # Always honor structural beats accurately
    if stype == "quiz" or _has_word(scene_text, ("quick check", "quiz")):
        return "quiz_card"
    if stype == "recap" or _has_word(title_l, ("recap", "summary", "takeaway", "takeaways")):
        return "recap_cards"
    if stype == "misconception" or _has_word(title_l, ("myth", "misconception")) or _has_word(scene_text, ("common mistake", "common misconception")):
        return "misconception_compare"
    if stype == "think" or _has_word(title_l, ("pause", "think about", "predict")):
        return "thinking_pause"

    # Topic-gated whole-word domain motifs (prevents cross-topic leakage like heart in photosynthesis!)
    heart_topic = subject == "biology" and _has_word(topic_l, ("heart", "cardiac", "circulatory", "blood", "atrium", "ventricle", "cardiovascular"))
    em_topic = subject == "physics" and _has_word(topic_l, ("electromagnetic", "induction", "faraday", "magnet", "magnetic", "solenoid", "galvanometer", "flux", "dynamo", "coil"))
    gen_topic = subject == "physics" and _has_word(topic_l, ("generator", "turbine", "armature", "alternating current", "ac current", "dynamo", "induction", "electromagnetic"))
    wave_topic = subject in ("physics", "general") and _has_word(topic_l, ("wave", "waves", "wavelength", "frequency", "sound", "acoustics", "vibration", "oscillation", "radio", "light", "seismic", "electromagnetic"))
    card_topic = subject == "mathematics" and _has_word(topic_l, ("card", "cards", "deck", "probability", "odds", "sample space", "marble", "marbles", "urn", "dice"))
    orbit_topic = subject in ("physics", "general") and _has_word(topic_l, ("orbit", "orbits", "planet", "planets", "gravity", "gravitational", "black hole", "solar system", "satellite", "moon", "galaxy", "astronomy", "spacetime"))

    if heart_topic and _has_word(scene_text, ("heart", "atrium", "ventricle", "chamber", "chambers", "cardiac", "myocardium")):
        return "heart_pump"
    if heart_topic and _has_word(scene_text, ("valve", "valves", "one-way", "blood flow", "circuit", "loop", "oxygenated", "deoxygenated")):
        return "cycle_loop"
    if gen_topic and _has_word(scene_text, ("generator", "spinning coil", "rotating coil", "power plant", "turbine", "armature")):
        return "generator_coil"
    if em_topic and _has_word(scene_text, ("formula", "equation", "faraday's law", "faraday’s law")):
        return "equation_build"
    if em_topic and _has_word(scene_text, ("magnet", "magnetic", "solenoid", "galvanometer", "induction", "flux", "coil")):
        return "em_induction"
    if card_topic and _has_word(scene_text, ("card", "cards", "deck", "spade", "spades", "heart", "hearts", "ace", "aces", "probability", "sample space", "without replacement")):
        if raw == "equation_build" or _has_word(title_l, ("formula", "equation")):
            return "equation_build"
        if not _has_word(scene_text, ("vs", "versus")):
            return "card_probability"
    if subject == "mathematics" and _has_word(scene_text, ("discrete", "continuous", "versus", "vs")):
        if _has_word(scene_text, ("vs", "versus", "compare", "comparison", "continuous")):
            return "discrete_vs_continuous"
    if subject == "mathematics" and _has_word(scene_text, ("spring", "pendulum", "oscillation", "velocity", "acceleration", "position", "motion", "harmonic", "mass")):
        if raw == "equation_build" or _has_word(title_l, ("anatomy", "formula", "equation")):
            return "equation_build"
        return "motion_ode"

    # Never leak domain-specific motifs across unrelated subjects or ungated topics
    if raw == "discrete_vs_continuous" and subject not in ("mathematics", "computer_science"):
        raw = ""
    if raw == "card_probability" and not card_topic:
        raw = ""
    if raw == "heart_pump" and not heart_topic:
        raw = ""
    if raw == "em_induction" and not em_topic:
        raw = ""
    if raw == "generator_coil" and not gen_topic:
        raw = ""
    if raw == "wave_energy" and not (wave_topic or _has_word(scene_text, ("wave", "waves", "wavelength", "frequency", "sound wave", "ac current", "oscillation"))):
        raw = ""
    if raw == "orbit_gravity" and not orbit_topic:
        raw = ""
    # Only allow bars_comparison if the scene supplies real numeric visual_data
    if raw == "bars_comparison":
        vd = scene.get("visual_data")
        bars = vd.get("bars") if isinstance(vd, dict) else None
        if not (isinstance(bars, list) and len(bars) >= 2):
            raw = ""

    if raw in VALID_MOTIFS:
        return raw

    if _has_word(scene_text, ("formula", "equation", "derivation", "solve", "algebra", "derivative")):
        return "equation_build"
    if orbit_topic and _has_word(scene_text, ("orbit", "planet", "gravity", "spacetime", "black hole", "solar system", "moon", "star")):
        return "orbit_gravity"
    if wave_topic and _has_word(scene_text, ("wave", "waves", "frequency", "wavelength", "sound", "signal", "oscillation", "vibration", "ac current")):
        return "wave_energy"
    if subject in ("physics", "chemistry", "general") and _has_word(scene_text, ("spectrum", "prism", "rainbow", "refract", "refraction", "photon", "laser", "lens", "light ray")):
        return "prism_spectrum"
    if _has_word(scene_text, ("cycle", "loop", "repeat", "circular", "water cycle", "feedback")):
        return "cycle_loop"
    if _has_word(scene_text, ("timeline", "century", "year", "era", "ancient", "history", "printing press", "dynasty")):
        return "timeline_era"
    if _has_word(scene_text, ("code", "binary", "algorithm", "cpu", "register", "fetch", "decode", "execute", "recursion", "sort")):
        return "code_logic"
    if subject in ("biology", "chemistry") and _has_word(scene_text, ("cell", "cells", "dna", "membrane", "chloroplast", "chloroplasts", "organelle", "molecule", "molecules", "atom", "atoms", "neuron", "alveoli")):
        return "cell_micro"
    if _has_word(scene_text, ("network", "connect", "system", "pathway", "process", "step")):
        return "flow_network"

    # Generic fallback pools must NEVER contain ultra-specific apparatus (heart_pump, em_induction,
    # generator_coil, wave_energy, card_probability) or fake-data charts (bars_comparison).
    fallback_by_subject = {
        "physics": ("flow_network", "cycle_loop", "equation_build"),
        "biology": ("cell_micro", "cycle_loop", "flow_network"),
        "mathematics": ("equation_build", "flow_network", "cycle_loop"),
        "history": ("timeline_era", "flow_network", "cycle_loop"),
        "computer_science": ("code_logic", "flow_network", "cycle_loop"),
        "chemistry": ("cell_micro", "equation_build", "cycle_loop"),
        "general": ("flow_network", "cycle_loop", "equation_build"),
    }
    pool = fallback_by_subject.get(subject, fallback_by_subject["general"])
    return pool[index % len(pool)]


def _build_prompt(topic: str, age: int, minutes: int) -> str:
    min_s, max_s = _scene_count_for_minutes(minutes)
    target_seconds = minutes * 60
    per_scene = max(10, round(target_seconds / max_s))
    return f"""
You are a senior educational filmmaker and science teacher writing a short visual film for a learner aged {age}.
Topic: {topic}
Target runtime: {minutes} minute(s) (~{target_seconds} seconds total).

Return ONLY valid JSON with this exact schema (no markdown fences, no commentary):
{{
  "title": "Specific, engaging film title (no generic slogans)",
  "topic": "{topic}",
  "subject": "one of: physics, biology, mathematics, history, computer_science, chemistry, general",
  "target_age": {age},
  "estimated_duration_seconds": {target_seconds},
  "prior_knowledge": "1 sentence stating what the learner is assumed to know",
  "running_example": "1 concrete real-world example carried from hook to recap",
  "misconception": "1 common misconception about this topic and why it is incomplete",
  "learning_objectives": ["2 to 3 concrete measurable objectives"],
  "key_concepts": ["3 to 5 exact technical terms (short, 1-2 words each)"],
  "story_arc": "1-2 sentences explaining how the explanation builds causally",
  "scenes": [
    {{
      "scene_number": 1,
      "title": "Short punchy title (3-6 words)",
      "scene_type": "one of: hook, concept, analogy, example, misconception, think, recap, quiz",
      "visual_motif": "one of: heart_pump, em_induction, discrete_vs_continuous, motion_ode, equation_build, orbit_gravity, wave_energy, flow_network, cycle_loop, timeline_era, bars_comparison, cell_micro, prism_spectrum, code_logic, thinking_pause, recap_cards, quiz_card",
      "purpose": "what this scene helps the viewer understand",
      "duration_seconds": {per_scene},
      "narration": "Natural spoken teacher script (2-3 whole connected sentences, 26-48 words). Use plain words and connective joins (because, so, instead, that is why). Do NOT write dollar signs or LaTeX symbols; spell out math clearly for speaking aloud (for example 'x sub n plus 1 equals r times x sub n').",
      "main_subject": "the single clear visual subject in frame",
      "environment": "the setting or world (not an empty dark void)",
      "camera_angle": "e.g. eye-level cutaway, side tracking shot, overhead diagram",
      "camera_movement": "one of: push_in, pull_back, pan_right, pan_left, static_hold",
      "subject_movement": "what visibly moves or changes during the narration",
      "lighting": "key light direction and mood",
      "formula": "optional clean Unicode equation like 'F = m · a' or 'xₙ₊₁ = r · xₙ' (NO $ signs or LaTeX)",
      "visual_labels": ["2 to 4 short labels (1-3 words) pointing to parts of the visual"],
      "on_screen_text": ["1 to 2 concise phrases that ADD meaning, never copy narration verbatim"],
      "visual_description": "concrete description of how the visual proves the narration",
      "transition_to_next": "story-motivated transition (match cut, scale zoom, cut on action, gentle fade)",
      "key_fact": "one short memorable insight (under 9 words)"
    }}
  ],
  "recap": ["3 concise takeaways referencing the running example"],
  "quick_check": {{
    "question": "One genuine conceptual check question",
    "options": ["Option A", "Option B", "Option C"],
    "correct_answer": "Exact text matching one option",
    "explanation": "1-2 clear sentences explaining why"
  }}
}}

Writing & accuracy rules (STRICT):
- Generate {min_s} to {max_s} scenes whose durations sum close to {target_seconds} seconds.
- NEVER start narration with "Today we are going to learn about", "Welcome to", or "In this video". Open with a concrete phenomenon, puzzle, or real-world observation.
- Write whole connected sentences. Keep subjects, causes, and connective words (because, so, but, instead, when, which means). Never drop the reason just to sound short.
- Use exact technical terms naturally (say "left ventricle", "magnetic flux", "derivative") and show what each part does.
- Include ONE misconception scene or clear note addressing the common mistake.
- Include ONE predict-then-reveal scene (scene_type "think", visual_motif "thinking_pause") BEFORE the main answer/mechanism is revealed, inviting the learner to guess what happens next.
- End with a recap and one useful quick check question.
- Never write raw LaTeX ($...$, \\frac, _{{...}}) in narration, on_screen_text, or formula. Write readable Unicode math in formula and spoken English in narration.
- Never invent citations or claim to have checked external sources.
- Return ONLY the JSON object.
""".strip()


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("Model did not return valid JSON.")
        parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("Model JSON root must be an object.")
    return parsed


def _call_ollama(messages: list[dict[str, str]], model: str, temperature: float = 0.3, num_predict: int = 2800) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "format": "json",
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
        },
    }
    for attempt in range(2):
        req = urllib.request.Request(
            OLLAMA_CHAT_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=260) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return str(body.get("message", {}).get("content", ""))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:300]
            if attempt == 0 and "think" in detail.lower():
                payload.pop("think", None)
                continue
            raise RuntimeError(f"Ollama returned HTTP {exc.code}: {detail or exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                "Cannot reach local Ollama at http://localhost:11434. "
                "Start Ollama and verify gemma4:e2b-it-qat is installed."
            ) from exc
        except TimeoutError as exc:
            raise RuntimeError(
                "Local Ollama timed out while generating the lesson. Try a shorter duration or retry."
            ) from exc
    return ""


def _review_lesson_accuracy(lesson: dict[str, Any], model: str) -> dict[str, Any]:
    """Second-pass local accuracy & analogy caveat audit using Ollama."""
    summary_lines = []
    for sc in lesson["scenes"]:
        f_txt = f" [Formula: {sc['formula']}]" if sc.get("formula") else ""
        summary_lines.append(f"Scene {sc['scene_number']} ({sc['title']}): {sc['narration']}{f_txt}")
    draft_text = "\n".join(summary_lines)
    prompt = f"""
Review this educational video script for a learner aged {lesson['target_age']} on "{lesson['topic']}".
Check for:
1. Scientific or mathematical errors.
2. Misleading analogies without a caveat.
3. Confusing wording or robotic filler openers.
4. Contradictions with the quiz answer: Q="{lesson['quick_check']['question']}" Answer="{lesson['quick_check']['correct_answer']}".

Script:
{draft_text}

Return ONLY valid JSON:
{{
  "status": "passed or adjusted or needs_manual_review",
  "issues_found": ["short specific issue strings, empty list if clean"],
  "caveats": ["1 short analogy limitation or uncertainty note if relevant"],
  "notes": "1 brief summary sentence"
}}
""".strip()
    try:
        raw_str = _call_ollama(
            [
                {"role": "system", "content": "You are a careful scientific and educational fact-reviewer. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.15,
            num_predict=600,
        )
        review = _extract_json_object(raw_str)
        status = str(review.get("status", "passed")).lower()
        if status not in ("passed", "adjusted", "needs_manual_review"):
            status = "needs_manual_review"
        return {
            "checked": True,
            "status": status,
            "issues_found": [str(x).strip() for x in (review.get("issues_found") or []) if str(x).strip()][:5],
            "caveats": [str(x).strip() for x in (review.get("caveats") or []) if str(x).strip()][:3],
            "notes": str(review.get("notes") or "Automated local review completed; human review is still recommended.").strip(),
        }
    except Exception as exc:
        return {
            "checked": False,
            "status": "needs_manual_review",
            "issues_found": [],
            "caveats": [],
            "notes": f"Automated accuracy review skipped ({exc}). Review facts manually.",
        }


def validate_and_normalize_lesson(
    raw: dict[str, Any],
    topic: str,
    age: int,
    minutes: int,
) -> dict[str, Any]:
    """Validate required fields, clean LaTeX/display text, and enforce universal structure."""
    if not isinstance(raw, dict):
        raise ValueError("Lesson payload is not a JSON object.")

    scenes_raw = raw.get("scenes")
    if not isinstance(scenes_raw, list) or len(scenes_raw) < 3:
        raise ValueError("AI returned too few scenes (need at least 3).")

    title = clean_display_math(str(raw.get("title") or f"Understanding {topic.strip().title()}").strip())
    subject = _infer_subject(topic, raw.get("subject"))
    objectives = [
        clean_display_math(str(o).strip()) for o in (raw.get("learning_objectives") or []) if str(o).strip()
    ][:5]
    if not objectives:
        objectives = [
            f"Explain the core mechanism behind {topic}.",
            f"Apply {topic} to a concrete real-world example.",
        ]

    key_concepts = [
        clean_display_math(str(c).strip()) for c in (raw.get("key_concepts") or []) if str(c).strip()
    ][:6]
    if not key_concepts:
        key_concepts = [topic.strip().title()]

    story_arc = clean_display_math(
        str(
            raw.get("story_arc")
            or f"We open with a concrete puzzle on {topic}, build the core mechanism step by step, address a common misconception, and finish with a quick check."
        ).strip()
    )

    scenes: list[dict[str, Any]] = []
    total = min(len(scenes_raw), 8)
    for idx, s in enumerate(scenes_raw[:total]):
        if not isinstance(s, dict):
            continue
        s_title = clean_display_math(str(s.get("title") or f"Scene {idx + 1}").strip())
        narration = str(s.get("narration") or "").strip()
        if not narration:
            raise ValueError(f"Scene {idx + 1} is missing narration.")
        visual_desc = clean_display_math(
            str(s.get("visual_description") or f"Detailed animated visual explaining {s_title}.").strip()
        )
        try:
            duration = int(round(float(s.get("duration_seconds", 14))))
        except (TypeError, ValueError):
            duration = 14
        duration = max(7, min(32, duration))

        on_screen = s.get("on_screen_text")
        if isinstance(on_screen, str):
            on_screen = [clean_display_math(on_screen)] if on_screen.strip() else []
        elif isinstance(on_screen, list):
            on_screen = [clean_display_math(str(x)) for x in on_screen if str(x).strip()][:3]
        else:
            on_screen = []
        if not on_screen:
            on_screen = [s_title]

        scene_type = str(s.get("scene_type") or "").lower().strip()
        if scene_type not in VALID_SCENE_TYPES:
            if idx == 0:
                scene_type = "hook"
            elif idx == total - 1:
                scene_type = "quiz"
            elif idx == total - 2:
                scene_type = "recap"
            else:
                scene_type = "concept"

        motif = _infer_motif({**s, "scene_type": scene_type}, topic, subject, idx, total)
        key_fact = clean_display_math(str(s.get("key_fact") or s.get("key_formula_or_fact") or "").strip())
        formula = clean_display_math(str(s.get("formula") or "").strip())
        cam_move = str(s.get("camera_movement") or s.get("motion_direction") or "push_in").lower().strip()
        if cam_move not in ("push_in", "pull_back", "pan_right", "pan_left", "static_hold"):
            if "pull" in cam_move or "zoom out" in cam_move:
                cam_move = "pull_back"
            elif "pan left" in cam_move:
                cam_move = "pan_left"
            elif "pan" in cam_move:
                cam_move = "pan_right"
            elif "static" in cam_move or "hold" in cam_move:
                cam_move = "static_hold"
            else:
                cam_move = "push_in"

        visual_labels = [
            clean_display_math(str(lb).strip()) for lb in (s.get("visual_labels") or []) if str(lb).strip()
        ][:4]

        # Assign Captain Spark host pose purposefully (renderer automatically hides him on dense full-frame diagrams)
        spark_pose_map = {
            "hook": "talk",
            "concept": "idle",
            "analogy": "talk",
            "example": "point",
            "misconception": "none",
            "think": "think",
            "recap": "excited",
            "quiz": "point",
        }
        spark_pose = str(s.get("spark_pose") or spark_pose_map.get(scene_type, "idle")).lower().strip()
        if spark_pose not in ("idle", "talk", "point", "think", "excited", "none"):
            spark_pose = spark_pose_map.get(scene_type, "idle")
        if motif in ("heart_pump", "em_induction", "generator_coil", "motion_ode", "discrete_vs_continuous", "misconception_compare", "code_logic", "card_probability"):
            spark_pose = "none"

        scenes.append(
            {
                "scene_number": idx + 1,
                "title": s_title,
                "scene_type": scene_type,
                "visual_motif": motif,
                "spark_pose": spark_pose,
                "purpose": clean_display_math(str(s.get("purpose") or f"Build understanding of {s_title}").strip()),
                "duration_seconds": duration,
                "narration": narration,
                "main_subject": clean_display_math(str(s.get("main_subject") or s_title).strip()),
                "environment": clean_display_math(str(s.get("environment") or f"{subject.replace('_', ' ')} study scene").strip()),
                "camera_angle": str(s.get("camera_angle") or "eye-level medium shot").strip(),
                "camera_movement": cam_move,
                "subject_movement": clean_display_math(str(s.get("subject_movement") or "progressive visual reveal").strip()),
                "lighting": str(s.get("lighting") or "warm directional key light with cool fill").strip(),
                "formula": formula,
                "visual_labels": visual_labels,
                "visual_data": s.get("visual_data") if isinstance(s.get("visual_data"), dict) else {},
                "on_screen_text": on_screen,
                "visual_description": visual_desc,
                "motion_direction": str(s.get("motion_direction") or cam_move.replace("_", " ")).strip(),
                "transition_to_next": str(s.get("transition_to_next") or "gentle fade").strip(),
                "key_fact": key_fact,
            }
        )

    if len(scenes) < 3:
        raise ValueError("Validated lesson has fewer than 3 valid scenes.")

    # De-duplicate consecutive identical motifs using safe domain-neutral diagrams ONLY
    # (never inject heart_pump, em_induction, generator_coil, wave_energy, or fake bars_comparison!)
    alt_pool_by_subject = {
        "physics": ("flow_network", "cycle_loop", "equation_build"),
        "biology": ("cycle_loop", "flow_network", "cell_micro"),
        "mathematics": ("equation_build", "flow_network", "cycle_loop"),
        "history": ("timeline_era", "flow_network", "cycle_loop"),
        "computer_science": ("code_logic", "flow_network", "cycle_loop"),
        "chemistry": ("cell_micro", "equation_build", "flow_network"),
        "general": ("flow_network", "cycle_loop", "equation_build"),
    }
    alt_pool = alt_pool_by_subject.get(subject, alt_pool_by_subject["general"])
    for idx in range(1, len(scenes)):
        prev_m = scenes[idx - 1]["visual_motif"]
        cur_m = scenes[idx]["visual_motif"]
        if cur_m == prev_m and cur_m not in ("recap_cards", "quiz_card"):
            # Pick first alternative in pool that differs from prev_m (and next scene if present)
            next_m = scenes[idx + 1]["visual_motif"] if idx + 1 < len(scenes) else None
            chosen = next((m for m in alt_pool if m != prev_m and m != next_m), None) or next((m for m in alt_pool if m != prev_m), cur_m)
            scenes[idx]["visual_motif"] = chosen

    recap = [clean_display_math(str(r).strip()) for r in (raw.get("recap") or []) if str(r).strip()][:5]
    if not recap:
        recap = objectives[:3]

    qc_raw = raw.get("quick_check")
    if isinstance(qc_raw, dict):
        options = [strip_option_prefix(clean_display_math(str(o).strip())) for o in (qc_raw.get("options") or []) if str(o).strip()][:4]
        if len(options) < 2:
            options = [f"Core mechanism of {topic}", "Unrelated effect", "No cause-and-effect link"]
        correct = strip_option_prefix(clean_display_math(str(qc_raw.get("correct_answer") or options[0]).strip()))
        if correct not in options:
            match = next((o for o in options if correct.lower() in o.lower() or o.lower() in correct.lower()), None)
            correct = match or options[0]
        quick_check = {
            "question": clean_display_math(str(qc_raw.get("question") or f"What best explains {topic}?").strip()),
            "options": options,
            "correct_answer": correct,
            "explanation": clean_display_math(
                str(qc_raw.get("explanation") or f"This directly captures the main mechanism of {topic}.").strip()
            ),
        }
    else:
        quick_check = {
            "question": f"Which takeaway best summarizes {topic}?",
            "options": [recap[0], "It happens without any mechanism", "It cannot be observed or modeled"],
            "correct_answer": recap[0],
            "explanation": "That reflects the central learning objective from this lesson.",
        }

    # Ensure every film ends with a Quick Check scene so on-screen learning matches the quiz
    if not any(sc["scene_type"] == "quiz" or sc["visual_motif"] == "quiz_card" for sc in scenes) and len(scenes) < 8:
        scenes.append(
            {
                "scene_number": len(scenes) + 1,
                "title": "Quick Check",
                "scene_type": "quiz",
                "visual_motif": "quiz_card",
                "spark_pose": "point",
                "purpose": "Confirm understanding of the core mechanism.",
                "duration_seconds": 10,
                "narration": f"Before we wrap up, try this quick check. {quick_check['question']} Pause for a second, pick your answer, and check the explanation below.",
                "main_subject": "Knowledge check question",
                "environment": "Screening room end card",
                "camera_angle": "straight-on flat",
                "camera_movement": "static_hold",
                "subject_movement": "options appear sequentially",
                "lighting": "even editorial lighting",
                "formula": "",
                "visual_labels": quick_check["options"][:3],
                "on_screen_text": ["Pause and answer"],
                "visual_description": "Clean knowledge-check frame showing the question and options.",
                "motion_direction": "static hold",
                "transition_to_next": "end",
                "key_fact": "Test what stuck.",
            }
        )

    # Validate every scene's structured visual_data (downgrades bars_comparison without real numbers -> flow_network)
    lesson_draft = {
        "title": title,
        "topic": topic.strip(),
        "subject": subject,
        "target_age": age,
        "target_minutes": minutes,
        "estimated_duration_seconds": sum(s["duration_seconds"] for s in scenes),
        "prior_knowledge": clean_display_math(str(raw.get("prior_knowledge") or "").strip()),
        "running_example": clean_display_math(str(raw.get("running_example") or "").strip()),
        "misconception": clean_display_math(str(raw.get("misconception") or "").strip()),
        "learning_objectives": objectives,
        "key_concepts": key_concepts,
        "story_arc": story_arc,
        "scenes": scenes,
        "recap": recap,
        "quick_check": quick_check,
        "generated_by": DEFAULT_MODEL,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    # Ensure every new lesson has a predict-then-reveal scene BEFORE the main answer/recap/quiz
    ensure_predict_then_reveal_scene(lesson_draft)
    sync_quiz_narration_and_card(lesson_draft)
    visual_report = validate_lesson_visuals(lesson_draft)
    if visual_report["downgrades"] or visual_report["warnings"]:
        lesson_draft["visual_validation"] = visual_report
    return lesson_draft


def _stage_objectives(topic: str, age: int, model: str, source_notes: str = "") -> dict[str, Any]:
    notes_block = f"\nUse these attached notes/textbook facts as your primary source:\n\"\"\"{source_notes[:6000]}\"\"\"\n" if source_notes.strip() else ""
    prompt = f"""
Stage 1 of 4 — Objectives & scope for an educational video.
Topic: {topic}
Learner age: {age}
{notes_block}
Return ONLY valid JSON:
{{
  "subject": "one of: physics, biology, mathematics, history, computer_science, chemistry, general",
  "prior_knowledge": "1 sentence on what a learner aged {age} already knows",
  "running_example": "1 concrete real-world example to keep across the lesson",
  "misconception": "1 common misconception and the accurate correction",
  "learning_objectives": ["2 to 3 measurable objectives"],
  "key_concepts": ["3 to 5 exact short terms"]
}}
""".strip()
    return _extract_json_object(
        _call_ollama(
            [
                {"role": "system", "content": "You are a curriculum designer. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.25,
            num_predict=650,
        )
    )


def _stage_facts(topic: str, age: int, objectives: dict[str, Any], model: str, source_notes: str = "") -> list[str]:
    notes_block = (
        f"\nGROUND TRUTH SOURCE NOTES (extract facts strictly from here first; do not contradict them):\n\"\"\"{source_notes[:8000]}\"\"\"\n"
        if source_notes.strip()
        else ""
    )
    prompt = f"""
Stage 2 of 4 — Verified core facts for "{topic}" (learner age {age}).
Objectives: {json.dumps(objectives.get('learning_objectives', []))}
Running example: {objectives.get('running_example', '')}
{notes_block}
List 5 to 7 concise, accurate factual statements needed to teach this topic. Do not invent numbers, dates, or citations.
Return ONLY valid JSON:
{{ "facts": ["fact 1", "fact 2", "..."] }}
""".strip()
    data = _extract_json_object(
        _call_ollama(
            [
                {"role": "system", "content": "You are a careful science and subject-matter editor. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.15,
            num_predict=750,
        )
    )
    return [clean_display_math(str(x).strip()) for x in (data.get("facts") or []) if str(x).strip()][:8]


def _stage_script_and_storyboard(
    topic: str,
    age: int,
    minutes: int,
    objectives: dict[str, Any],
    facts: list[str],
    model: str,
    source_notes: str = "",
) -> dict[str, Any]:
    min_s, max_s = _scene_count_for_minutes(minutes)
    target_seconds = minutes * 60
    per_scene = max(10, round(target_seconds / max_s))
    age_prof = get_age_profile(age)
    w_lo, w_hi = age_prof["target_words_per_scene"]
    max_screen_w = int(age_prof["max_on_screen_words"])
    sent_guide = "1-2 very short, friendly spoken sentences" if age_prof["id"] == "4-7" else "2-3 whole connected spoken sentences"
    notes_line = "\nStay strictly faithful to the attached source notes." if source_notes.strip() else ""
    prompt = f"""
Stage 3 & 4 of 4 — Write the connected teacher script and structured storyboard JSON.
Topic: {topic} (age {age} [{age_prof['label']}], target {target_seconds}s, {min_s}-{max_s} scenes, ~{per_scene}s each)
Subject: {objectives.get('subject', 'general')}
Running example: {objectives.get('running_example', '')}
Misconception: {objectives.get('misconception', '')}
Key concepts: {json.dumps(objectives.get('key_concepts', []))}
Approved facts: {json.dumps(facts)}
Age-band style: {age_prof['vocabulary_hint']} {age_prof['repetition_hint']}
On-screen label limit: at most {max_screen_w} words per scene visual.
{notes_line}
Rules:
- Ground every scene in the approved facts above. Never invent unrelated objects or fake numbers.
- For bars_comparison, ONLY choose it when you have >=2 real numeric values in visual_data.bars = [{{"label":"...", "value": 13, "unit":"..."}}]. Otherwise use flow_network, cycle_loop, equation_build, timeline_era, cell_micro, or code_logic.
- Never write "heart_pump" unless this is a human heart/circulatory biology topic. Never write "em_induction" or "generator_coil" unless this is an electromagnetism/generator physics topic.
- No raw $...$ LaTeX in narration or formula. Write whole connected teacher sentences (no "Today we will learn about").
- Include ONE predict-then-reveal scene (scene_type "think", visual_motif "thinking_pause") early in the lesson — BEFORE the main mechanism/answer is explained — asking the learner what they think happens next.
- End with a recap and one quick_check quiz whose options match the explanation.

Return ONLY valid JSON matching:
{{
  "title": "Specific engaging title",
  "topic": "{topic}",
  "subject": "{objectives.get('subject', 'general')}",
  "target_age": {age},
  "estimated_duration_seconds": {target_seconds},
  "prior_knowledge": "{str(objectives.get('prior_knowledge', '')).replace('\"', '')}",
  "running_example": "{str(objectives.get('running_example', '')).replace('\"', '')}",
  "misconception": "{str(objectives.get('misconception', '')).replace('\"', '')}",
  "learning_objectives": {json.dumps(objectives.get('learning_objectives', []))},
  "key_concepts": {json.dumps(objectives.get('key_concepts', []))},
  "story_arc": "1-2 sentences explaining how the explanation builds causally",
  "scenes": [
    {{
      "scene_number": 1,
      "title": "Short title (3-6 words)",
      "scene_type": "hook|concept|analogy|example|misconception|think|recap|quiz",
      "visual_motif": "flow_network|cycle_loop|equation_build|timeline_era|cell_micro|prism_spectrum|code_logic|orbit_gravity|wave_energy|heart_pump|em_induction|generator_coil|card_probability|discrete_vs_continuous|motion_ode|bars_comparison|misconception_compare|thinking_pause|recap_cards|quiz_card",
      "visual_data": {{}},
      "purpose": "what this scene teaches",
      "duration_seconds": {per_scene},
      "narration": "{sent_guide} ({w_lo}-{w_hi} words), plain spoken math",
      "main_subject": "single clear subject",
      "environment": "setting",
      "camera_angle": "eye-level medium shot",
      "camera_movement": "push_in|pull_back|pan_right|pan_left|static_hold",
      "subject_movement": "what visibly changes",
      "lighting": "warm key light",
      "formula": "optional clean Unicode formula",
      "visual_labels": ["2 to 4 short labels"],
      "on_screen_text": ["1 to 2 concise phrases"],
      "visual_description": "how the visual demonstrates the narration",
      "transition_to_next": "story-motivated transition",
      "key_fact": "short memorable insight (under 9 words)"
    }}
  ],
  "recap": ["3 concise complete sentences referencing the running example"],
  "quick_check": {{
    "question": "One genuine conceptual check question",
    "options": ["Option 1", "Option 2", "Option 3"],
    "correct_answer": "Exact text matching one option",
    "explanation": "1-2 clear sentences explaining why"
  }}
}}
""".strip()
    return _extract_json_object(
        _call_ollama(
            [
                {"role": "system", "content": "You are a knowledgeable teacher and storyboard director. Return strictly valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.28,
            num_predict=2900,
        )
    )


_NON_ISSUE_RE = re.compile(
    r"^\s*(?:none\b|n/?a\b|nil\b|"
    r"no\s+(?:(?:factual|scientific|visual|math|mathematical|historical|significant|major|obvious|clear)\s+(?:(?:or|and)\s+)?)?"
    r"(?:(?:factual|scientific|visual|math|mathematical|historical|significant|major|obvious|clear)\s+)?"
    r"(?:errors?|issues?|mismatch(?:es)?|problems?|inaccuracies?|concerns?|discrepancies?)\b|"
    r"all\s+(?:facts|claims|labels|visuals)\s+(?:are|appear|look)\s+(?:accurate|correct|appropriate|aligned)\b)",
    re.IGNORECASE,
)

# Never discard text that introduces a caveat or problem after a "No errors..." opener
_CONTRAST_OR_PROBLEM_RE = re.compile(
    r"\b(?:but|however|yet|although|though|except|instead|rather|incorrect|inaccurate|wrong|"
    r"misleading|mistake|contradict\w*|oversimplif\w*|missing|inprecise|imprecise|"
    r"fails?\s+to|should\s+be|actually)\b|(?:error|issue|mismatch)\s*:",
    re.IGNORECASE,
)


def _is_real_review_issue(text: str) -> bool:
    """Ignore purely affirmative strings ('None', 'No factual errors found'),
    but NEVER discard text that states a problem after 'but', 'however', 'yet', etc.
    """
    s = (text or "").strip()
    if not s:
        return False
    low = s.lower()
    if low in ("none", "none.", "n/a", "no", "ok", "okay", "pass", "passed", "good"):
        return False
    # Always preserve text containing contrastive qualifiers or explicit problem terms
    if _CONTRAST_OR_PROBLEM_RE.search(s):
        return True
    if _NON_ISSUE_RE.match(s):
        return False
    if re.search(
        r"\bno\s+(?:factual|scientific|visual|math|historical)(?:\s+(?:or|and)\s+(?:factual|scientific|visual|math|historical))?\s+"
        r"(?:errors?|issues?|mismatch(?:es)?)\s+(?:found|present|detected)\b",
        low,
    ):
        return False
    return True


def _parse_scene_review_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """Parse structured reviewer JSON, preferring explicit booleans over text heuristics."""
    fi_raw = str(raw.get("factual_issue") or "").strip()
    vm_raw = str(raw.get("visual_mismatch") or "").strip()
    explicit_ok = raw.get("ok")

    has_fi_flag = raw.get("has_factual_issue") if isinstance(raw.get("has_factual_issue"), bool) else None
    has_vm_flag = raw.get("has_visual_mismatch") if isinstance(raw.get("has_visual_mismatch"), bool) else None

    if has_fi_flag is True:
        fi = fi_raw or "Reviewer flagged a factual issue."
    elif has_fi_flag is False:
        fi = fi_raw if _is_real_review_issue(fi_raw) else ""
    else:
        fi = fi_raw if (explicit_ok is False and fi_raw) or _is_real_review_issue(fi_raw) else ""

    if has_vm_flag is True:
        vm = vm_raw or "Reviewer flagged a visual mismatch."
    elif has_vm_flag is False:
        vm = vm_raw if _is_real_review_issue(vm_raw) else ""
    else:
        vm = vm_raw if (explicit_ok is False and vm_raw) or _is_real_review_issue(vm_raw) else ""

    ok = bool(raw.get("ok", True)) and not fi and not vm
    return {
        "ok": ok,
        "has_factual_issue": bool(fi),
        "factual_issue": fi,
        "has_visual_mismatch": bool(vm),
        "visual_mismatch": vm,
        "suggested_motif": str(raw.get("suggested_motif") or "").strip(),
    }


def _review_single_scene(scene: dict[str, Any], lesson: dict[str, Any], model: str, source_notes: str = "") -> dict[str, Any]:
    notes_hint = f"\nSource notes: {source_notes[:2500]}" if source_notes.strip() else ""
    prompt = f"""
Inspect ONE educational video scene for accuracy and narration/visual match.
Topic: {lesson['topic']} (subject: {lesson['subject']}, age: {lesson['target_age']})
Scene {scene['scene_number']}: "{scene['title']}"
Type: {scene['scene_type']} | Visual motif: {scene['visual_motif']}
Visual labels: {scene.get('visual_labels', [])}
Narration: {scene['narration']}
Formula: {scene.get('formula', '')}{notes_hint}

Check:
1. Are there factual or scientific errors? (For quiz_card scenes, do NOT flag intentionally wrong multiple-choice distractor options as errors.)
2. Does the visual_motif clearly match the narration (no unrelated organ, magnet, or fake chart)?

Use the boolean flags strictly. If there is NO issue, set has_factual_issue/has_visual_mismatch to false and leave text fields "".
Return ONLY valid JSON:
{{ "ok": true, "has_factual_issue": false, "factual_issue": "", "has_visual_mismatch": false, "visual_mismatch": "", "suggested_motif": "" }}
""".strip()
    raw = _extract_json_object(
        _call_ollama(
            [
                {"role": "system", "content": "You are a strict fact-checker and visual continuity editor. Return structured JSON only. Set boolean flags accurately and leave issue strings empty when no error exists."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.1,
            num_predict=300,
        )
    )
    return _parse_scene_review_payload(raw)


def _regenerate_single_scene(scene: dict[str, Any], review: dict[str, Any], lesson: dict[str, Any], model: str, source_notes: str = "") -> dict[str, Any]:
    notes_hint = f"\nSource notes: {source_notes[:2500]}" if source_notes.strip() else ""
    prompt = f"""
Fix ONE failed scene in an educational video about "{lesson['topic']}" (subject: {lesson['subject']}, age: {lesson['target_age']}).
Previous scene: {json.dumps({k: scene.get(k) for k in ('scene_number', 'title', 'scene_type', 'visual_motif', 'narration', 'visual_labels', 'formula', 'key_fact')})}
Reviewer found:
- Factual issue: {review.get('factual_issue') or 'none'}
- Visual mismatch: {review.get('visual_mismatch') or 'none'}
- Suggested motif: {review.get('suggested_motif') or 'flow_network'}{notes_hint}

Return ONLY valid JSON for the corrected scene:
{{
  "title": "...",
  "visual_motif": "flow_network|cycle_loop|equation_build|timeline_era|cell_micro|prism_spectrum|code_logic|orbit_gravity|wave_energy|heart_pump|em_induction|generator_coil|card_probability|discrete_vs_continuous|motion_ode|bars_comparison|misconception_compare|thinking_pause|recap_cards|quiz_card",
  "narration": "2-3 corrected whole spoken sentences (no raw $ LaTeX)",
  "visual_labels": ["2 to 4 accurate short labels"],
  "formula": "",
  "key_fact": "short accurate insight"
}}
""".strip()
    fixed = _extract_json_object(
        _call_ollama(
            [
                {"role": "system", "content": "You fix factual or visual-mismatch issues in educational video scenes. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.2,
            num_predict=600,
        )
    )
    updated = dict(scene)
    for k in ("title", "narration", "formula", "key_fact"):
        if fixed.get(k) is not None and str(fixed.get(k)).strip():
            updated[k] = clean_display_math(str(fixed[k]).strip()) if k != "narration" else str(fixed[k]).strip()
    if isinstance(fixed.get("visual_labels"), list) and fixed["visual_labels"]:
        updated["visual_labels"] = [clean_display_math(str(x).strip()) for x in fixed["visual_labels"] if str(x).strip()][:4]
    if fixed.get("visual_motif"):
        updated["visual_motif"] = _infer_motif(
            {**updated, "visual_motif": fixed["visual_motif"]},
            lesson["topic"],
            lesson["subject"],
            int(scene.get("scene_number", 1)) - 1,
            len(lesson["scenes"]),
        )
    return updated


def _review_scenes_and_repair(lesson: dict[str, Any], model: str, source_notes: str = "") -> dict[str, Any]:
    """Review each scene for factual errors & narration/visual mismatch; regenerate failures once."""
    issues: list[str] = []
    regenerated: list[int] = []
    still_failing: list[int] = []

    for idx, sc in enumerate(lesson.get("scenes") or []):
        try:
            rev = _review_single_scene(sc, lesson, model, source_notes)
        except Exception:
            sc["review_status"] = "skipped"
            continue
        if rev["ok"]:
            sc["review_status"] = "passed"
            continue

        reason = "; ".join(x for x in (rev["factual_issue"], rev["visual_mismatch"]) if x) or "Potential mismatch"
        try:
            repaired = _regenerate_single_scene(sc, rev, lesson, model, source_notes)
            regenerated.append(sc["scene_number"])
            recheck = _review_single_scene(repaired, lesson, model, source_notes)
            repaired["regenerated_once"] = True
            if recheck["ok"]:
                repaired["review_status"] = "repaired"
                repaired.pop("review_warning", None)
                lesson["scenes"][idx] = repaired
            else:
                reason2 = "; ".join(x for x in (recheck["factual_issue"], recheck["visual_mismatch"]) if x) or reason
                repaired["review_status"] = "warning"
                repaired["review_warning"] = reason2
                lesson["scenes"][idx] = repaired
                still_failing.append(sc["scene_number"])
                issues.append(f"Scene {sc['scene_number']} ({repaired['title']}): {reason2}")
        except Exception:
            sc["review_status"] = "warning"
            sc["review_warning"] = reason
            still_failing.append(sc["scene_number"])
            issues.append(f"Scene {sc['scene_number']} ({sc['title']}): {reason}")

    if still_failing:
        lesson["playback_warning"] = (
            f"Automated review flagged possible factual or visual issues in scene(s) "
            f"{', '.join(str(n) for n in still_failing)} even after one rewrite. Please double-check before sharing."
        )
    else:
        lesson["playback_warning"] = None

    return {
        "checked": True,
        "regenerated_scenes": regenerated,
        "flagged_scenes": still_failing,
        "issues_found": issues,
    }


class MathVerificationBlockedError(ValueError):
    """Raised when deterministic math errors remain even after one targeted rewrite."""

    def __init__(self, errors: list[str], lesson: dict[str, Any]) -> None:
        self.errors = list(errors)
        self.lesson = lesson
        summary = "; ".join(self.errors[:4])
        super().__init__(f"Video blocked due to unresolved math error(s): {summary}")


def ensure_predict_then_reveal_scene(lesson: dict[str, Any]) -> bool:
    """Guarantee every lesson has one predict-then-reveal ('think') scene before recap/quiz and
    before the main answer is revealed. Returns True if a scene was inserted or moved.
    """
    scenes = lesson.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return False

    first_end_idx = next(
        (i for i, s in enumerate(scenes) if s.get("scene_type") in ("recap", "quiz") or s.get("visual_motif") in ("recap_cards", "quiz_card")),
        len(scenes),
    )

    think_idx = next(
        (i for i, s in enumerate(scenes) if s.get("scene_type") == "think" or s.get("visual_motif") == "thinking_pause"),
        None,
    )
    changed = False

    if think_idx is not None:
        # Ensure it sits before recap/quiz (and not as the very last scene)
        if think_idx >= first_end_idx and first_end_idx > 0:
            sc = scenes.pop(think_idx)
            insert_at = min(1, first_end_idx)
            scenes.insert(insert_at, sc)
            changed = True
        else:
            # Ensure spark_pose & motif are consistent for the interactive UI card
            scenes[think_idx]["scene_type"] = "think"
            scenes[think_idx]["visual_motif"] = "thinking_pause"
            if not scenes[think_idx].get("spark_pose") or scenes[think_idx].get("spark_pose") == "none":
                scenes[think_idx]["spark_pose"] = "think"
            return False
    else:
        topic = str(lesson.get("topic") or "this idea").strip().rstrip("?.!")
        age = int(lesson.get("target_age") or 13)
        if age <= 7:
            narration = (
                f"Hold on and make a guess! Before we see the answer, what do you think happens next "
                f"with {topic}? Take a quick moment to think."
            )
            labels = ["Pause", "Guess what happens", "Watch the reveal"]
        else:
            narration = (
                f"Pause for a moment and make a prediction: before we reveal how {topic} works, "
                f"what do you think happens next? Hold your guess in mind as we uncover the answer."
            )
            labels = ["Pause", "Predict what happens next", "Then reveal the answer"]

        think_scene = {
            "scene_number": 2,
            "title": "Pause and Predict",
            "scene_type": "think",
            "visual_motif": "thinking_pause",
            "spark_pose": "think",
            "purpose": "Invite the learner to predict what happens before the explanation reveals it.",
            "duration_seconds": 10,
            "narration": narration,
            "main_subject": "Prediction pause",
            "environment": f"{str(lesson.get('subject') or 'general').replace('_', ' ')} study scene",
            "camera_angle": "straight-on medium shot",
            "camera_movement": "static_hold",
            "subject_movement": "pause timer and prompt reveal",
            "lighting": "warm directional key light",
            "formula": "",
            "visual_labels": labels,
            "visual_data": {},
            "on_screen_text": ["Pause & predict", "What happens next?"],
            "visual_description": "Timed prediction pause asking the learner to guess before the next scene reveals the answer.",
            "motion_direction": "static hold",
            "transition_to_next": "gentle fade",
            "key_fact": "Predict first, then check.",
        }
        insert_at = min(1, first_end_idx)
        scenes.insert(insert_at, think_scene)
        changed = True

    for i, sc in enumerate(scenes, start=1):
        sc["scene_number"] = i
    lesson["estimated_duration_seconds"] = sum(int(s.get("duration_seconds", 10)) for s in scenes)
    return changed


def sync_quiz_narration_and_card(lesson: dict[str, Any]) -> None:
    """Guarantee quiz narration, visual_data, visual_labels, and quick_check share one exact source."""
    qc = lesson.get("quick_check")
    if not isinstance(qc, dict):
        return
    q = clean_display_math(str(qc.get("question") or "").strip())
    opts = [strip_option_prefix(clean_display_math(str(o).strip())) for o in (qc.get("options") or []) if str(o).strip()][:4]
    if not q:
        return
    qc["question"] = q
    if opts:
        qc["options"] = opts
    q_norm = re.sub(r"\s+", " ", q.rstrip("?.!")).lower()
    for sc in lesson.get("scenes") or []:
        if sc.get("scene_type") == "quiz" or sc.get("visual_motif") == "quiz_card":
            sc["visual_data"] = {"question": q, "options": list(opts)}
            sc["visual_labels"] = list(opts[:4])
            narr = str(sc.get("narration") or "").strip()
            narr_norm = re.sub(r"\s+", " ", narr).lower()
            if q_norm and q_norm not in narr_norm:
                sc["narration"] = (
                    f"Before we wrap up, try this quick check. {q} "
                    "Pause for a second, pick your answer, and check the explanation below."
                )


def _repair_lesson_math_once(
    lesson: dict[str, Any],
    math_errors: list[str],
    model: str,
    source_notes: str = "",
) -> dict[str, Any]:
    """Targeted single-pass rewrite asking Ollama to fix exact deterministic math errors."""
    err_lines = "\n".join(f"- {e}" for e in math_errors[:12])
    notes_hint = f"\nSource notes: {source_notes[:2000]}" if source_notes.strip() else ""
    compact_scenes = [
        {
            "scene_number": s.get("scene_number"),
            "title": s.get("title"),
            "narration": s.get("narration"),
            "formula": s.get("formula", ""),
            "key_fact": s.get("key_fact", ""),
            "visual_labels": s.get("visual_labels", []),
        }
        for s in (lesson.get("scenes") or [])
    ]
    prompt = f"""
Fix EVERY deterministic mathematical error listed below in this educational lesson about "{lesson.get('topic')}".
Exact math errors found by Python Fraction arithmetic:
{err_lines}{notes_hint}

Current scenes: {json.dumps(compact_scenes)}
Current quick_check: {json.dumps(lesson.get('quick_check') or {})}

Return ONLY valid JSON:
{{
  "scenes": [
    {{ "scene_number": 1, "narration": "...", "formula": "", "key_fact": "...", "visual_labels": ["..."] }}
  ],
  "quick_check": {{
    "question": "...",
    "options": ["...", "...", "..."],
    "correct_answer": "exact matching option text",
    "explanation": "mathematically exact explanation"
  }}
}}
""".strip()
    fixed = _extract_json_object(
        _call_ollama(
            [
                {"role": "system", "content": "You fix mathematical errors accurately using exact fractions. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            model=model,
            temperature=0.1,
            num_predict=1400,
        )
    )
    by_num = {int(s["scene_number"]): s for s in (fixed.get("scenes") or []) if isinstance(s, dict) and s.get("scene_number") is not None}
    for sc in lesson.get("scenes") or []:
        patch = by_num.get(int(sc.get("scene_number", -1)))
        if not patch:
            continue
        if str(patch.get("narration") or "").strip():
            sc["narration"] = str(patch["narration"]).strip()
        for k in ("formula", "key_fact"):
            if patch.get(k) is not None and str(patch.get(k)).strip():
                sc[k] = clean_display_math(str(patch[k]).strip())
        if isinstance(patch.get("visual_labels"), list) and patch["visual_labels"]:
            sc["visual_labels"] = [clean_display_math(str(x).strip()) for x in patch["visual_labels"] if str(x).strip()][:4]
        # Keep structured visual_data in sync with repaired formula/labels so stale wrong formulas can't linger
        if isinstance(sc.get("visual_data"), dict):
            if patch.get("formula") is not None and str(patch.get("formula")).strip() and "formula" in sc["visual_data"]:
                sc["visual_data"]["formula"] = sc["formula"]
            if patch.get("visual_labels") and "labels" in sc["visual_data"]:
                sc["visual_data"]["labels"] = list(sc["visual_labels"])
        sc["math_rewritten_once"] = True
    if isinstance(fixed.get("quick_check"), dict) and fixed["quick_check"].get("question"):
        qc_new = fixed["quick_check"]
        opts = [strip_option_prefix(str(o)) for o in (qc_new.get("options") or []) if str(o).strip()]
        if len(opts) >= 2:
            lesson["quick_check"] = {
                "question": clean_display_math(str(qc_new["question"]).strip()),
                "options": opts[:4],
                "correct_answer": strip_option_prefix(str(qc_new.get("correct_answer") or opts[0])),
                "explanation": clean_display_math(str(qc_new.get("explanation") or "").strip()),
            }
    sync_quiz_narration_and_card(lesson)
    return lesson


def generate_lesson_plan(
    topic: str,
    age: int = 14,
    minutes: int = 1,
    model: str = DEFAULT_MODEL,
    job_id: str | None = None,
    run_review: bool = True,
    source_notes: str = "",
) -> dict[str, Any]:
    """Generate lesson via staged pipeline (objectives -> facts -> script/storyboard), validate, and review."""
    topic_clean = topic.strip()
    if len(topic_clean) < 2:
        raise ValueError("Please enter an educational topic (at least 2 characters).")

    age = max(4, min(99, int(age)))
    minutes = max(1, min(5, int(minutes)))
    notes_clean = (source_notes or "").strip()[:12000]

    generation_mode = "staged"
    lesson: dict[str, Any] | None = None
    last_error: Exception | None = None

    # Staged generation: objectives -> facts -> script & storyboard
    try:
        objectives = _stage_objectives(topic_clean, age, model, notes_clean)
        facts = _stage_facts(topic_clean, age, objectives, model, notes_clean)
        raw_sb = _stage_script_and_storyboard(topic_clean, age, minutes, objectives, facts, model, notes_clean)
        lesson = validate_and_normalize_lesson(raw_sb, topic_clean, age, minutes)
        lesson["facts_stage"] = facts
        lesson["generated_by"] = model
    except Exception as staged_exc:
        last_error = staged_exc
        generation_mode = "single_pass_fallback"
        # Reliable fallback: single-pass prompt (still attaches source_notes if given)
        prompt_text = _build_prompt(topic_clean, age, minutes)
        if notes_clean:
            prompt_text = (
                f"GROUND TRUTH SOURCE NOTES (use these facts strictly):\n\"\"\"{notes_clean[:8000]}\"\"\"\n\n"
                + prompt_text
            )
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a knowledgeable human teacher and educational film director. "
                    "Write whole, natural spoken sentences preserving cause and effect. "
                    "Return strictly valid JSON only with zero markdown fences."
                ),
            },
            {"role": "user", "content": prompt_text},
        ]
        for attempt in range(2):
            content = _call_ollama(messages, model=model, temperature=0.35 if attempt == 0 else 0.2)
            if not content:
                last_error = ValueError("Ollama returned an empty response.")
                continue
            try:
                raw = _extract_json_object(content)
                lesson = validate_and_normalize_lesson(raw, topic_clean, age, minutes)
                lesson["generated_by"] = model
                break
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                continue

    if not lesson:
        raise ValueError(f"Failed to parse valid lesson JSON from Ollama: {last_error}")

    lesson["generation_mode"] = generation_mode
    lesson["source_notes_attached"] = bool(notes_clean)
    lesson["source_notes_chars"] = len(notes_clean)

    # 1. Deterministic math / probability / quiz validation (ZERO eval/exec)
    det_report = validate_and_repair_lesson_math(lesson)

    # 1b. If ANY math error remains, run ONE targeted rewrite; if still wrong, BLOCK the video!
    if det_report.get("math_errors"):
        try:
            _repair_lesson_math_once(lesson, det_report["math_errors"], model=model, source_notes=notes_clean)
        except Exception:
            pass
        det_report = validate_and_repair_lesson_math(lesson)
        if det_report.get("math_errors"):
            errs = list(det_report["math_errors"])
            lesson["math_blocked"] = True
            lesson["math_block_reasons"] = errs
            lesson["accuracy_review"] = {
                "checked": True,
                "status": "blocked_math_error",
                "quiz_verification_status": "failed_deterministic_check",
                "deterministic_checks": det_report["checks_run"],
                "repairs_applied": det_report["repairs_applied"],
                "regenerated_scenes": [],
                "flagged_scenes": [],
                "issues_found": errs[:12],
                "caveats": [],
                "notes": "Video blocked because a deterministic math error remained after one rewrite.",
            }
            LESSON_PLANS_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            (LESSON_PLANS_DIR / f"{slugify(topic_clean)}_{job_id or stamp}_BLOCKED.json").write_text(
                json.dumps(lesson, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            raise MathVerificationBlockedError(errs, lesson)

    # 2. Per-scene factual & visual-match review + regenerate failed scenes once
    scene_review = {"checked": False, "regenerated_scenes": [], "flagged_scenes": [], "issues_found": []}
    if run_review:
        llm_rev = _review_lesson_accuracy(lesson, model=model)
        scene_review = _review_scenes_and_repair(lesson, model=model, source_notes=notes_clean)
        # Re-sync quiz narration/card and re-validate visuals and math after any scene regeneration!
        sync_quiz_narration_and_card(lesson)
        validate_lesson_visuals(lesson)
        det_after = validate_and_repair_lesson_math(lesson)
        if det_after.get("math_errors"):
            errs = list(det_after["math_errors"])
            lesson["math_blocked"] = True
            lesson["math_block_reasons"] = errs
            raise MathVerificationBlockedError(errs, lesson)
        det_report = det_after
    else:
        llm_rev = {
            "checked": False,
            "status": "needs_manual_review",
            "issues_found": [],
            "caveats": [],
            "notes": "Manual review recommended.",
        }

    # Combine honestly: a verified quiz MUST NOT mark the entire lesson deterministically_verified!
    combined_issues = (
        list(det_report["issues_found"])
        + list(scene_review.get("issues_found", []))
        + [x for x in llm_rev.get("issues_found", []) if x not in det_report["issues_found"]]
    )
    has_unresolved_scene_issue = bool(scene_review.get("flagged_scenes"))
    has_math_error = any("Arithmetic mismatch" in x or "Impossible probability" in x for x in det_report["issues_found"]) and not det_report["repairs_applied"]

    if has_unresolved_scene_issue or has_math_error:
        honest_status = "needs_manual_verification"
    elif llm_rev.get("checked") and llm_rev.get("status") in ("passed", "adjusted"):
        honest_status = "cross_checked_local"
    else:
        honest_status = "needs_manual_verification"

    lesson["accuracy_review"] = {
        "checked": bool(det_report["checks_run"]) or bool(llm_rev.get("checked")) or bool(scene_review.get("checked")),
        "status": honest_status,
        "quiz_verification_status": det_report["deterministic_status"] if det_report["deterministically_verified"] else "not_deterministically_checked",
        "deterministic_checks": det_report["checks_run"],
        "repairs_applied": det_report["repairs_applied"],
        "regenerated_scenes": scene_review.get("regenerated_scenes", []),
        "flagged_scenes": scene_review.get("flagged_scenes", []),
        "issues_found": combined_issues[:10],
        "caveats": list(llm_rev.get("caveats") or [])[:3],
        "notes": llm_rev.get("notes") or "Automated local checks completed; human review is still recommended.",
    }

    LESSON_PLANS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"{slugify(topic_clean)}_{job_id or stamp}.json"
    (LESSON_PLANS_DIR / fname).write_text(
        json.dumps(lesson, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return lesson
