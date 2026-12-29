"""Local Ollama lesson planner & strict JSON validator (universal topics)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any

from config import DEFAULT_MODEL, LESSON_PLANS_DIR, OLLAMA_CHAT_URL, OLLAMA_TAGS_URL, slugify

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
    return (6, 8)


def _infer_subject(topic: str, raw_subject: str | None) -> str:
    if raw_subject and raw_subject.lower().strip() in VALID_SUBJECTS:
        return raw_subject.lower().strip()
    t = topic.lower()
    if any(k in t for k in ("cell", "dna", "photosyn", "evolution", "heart", "brain", "eco", "virus", "protein", "bio", "plant", "mitosis", "neuron")):
        return "biology"
    if any(k in t for k in ("fraction", "algebra", "calculus", "geometry", "prime", "pythag", "matrix", "probab", "stat", "equation", "derivative", "integral", "math")):
        return "mathematics"
    if any(k in t for k in ("war", "empire", "revolution", "ancient", "renaissance", "civilization", "century", "history", "treaty", "dynasty", "silk road", "rome", "egypt")):
        return "history"
    if any(k in t for k in ("algorithm", "binary", "neural", "internet", "http", "encrypt", "sort", "recursion", "cpu", "code", "program", "database", "compiler", "ai ", "machine learning", "tcp")):
        return "computer_science"
    if any(k in t for k in ("atom", "molecule", "bond", "acid", "periodic", "reaction", "chem", "electron", "ph ", "polymer", "catalyst")):
        return "chemistry"
    if any(k in t for k in ("gravity", "black hole", "light", "quantum", "wave", "newton", "relativ", "magnet", "electric", "energy", "thermodyn", "orbit", "force", "optic", "physics", "planet", "star")):
        return "physics"
    return "general"


def _infer_motif(scene: dict[str, Any], subject: str, index: int, total: int) -> str:
    raw = str(scene.get("visual_motif", "")).lower().strip()
    if raw in VALID_MOTIFS:
        return raw

    stype = str(scene.get("scene_type", "")).lower()
    text = f"{scene.get('title', '')} {scene.get('purpose', '')} {scene.get('visual_description', '')}".lower()

    if stype == "quiz" or "quiz" in text or "quick check" in text:
        return "quiz_card"
    if stype == "recap" or "recap" in text or "summary" in text or "takeaway" in text:
        return "recap_cards"
    if stype == "think" or "think about" in text or "imagine what" in text or "pause" in text:
        return "thinking_pause"

    if any(k in text for k in ("orbit", "planet", "gravity", "spacetime", "black hole", "solar", "moon", "star")):
        return "orbit_gravity"
    if any(k in text for k in ("wave", "frequency", "sound", "signal", "electromagnetic", "oscillat", "vibration")):
        return "wave_energy"
    if any(k in text for k in ("spectrum", "prism", "rainbow", "light ray", "refract", "photon", "laser", "lens")):
        return "prism_spectrum"
    if any(k in text for k in ("cycle", "loop", "repeat", "circular", "water cycle", "krebs", "feedback")):
        return "cycle_loop"
    if any(k in text for k in ("timeline", "century", "year", "era", "ancient", "history", "chronolog", "period", "dynasty")):
        return "timeline_era"
    if any(k in text for k in ("code", "binary", "algorithm", "cpu", "function", "recursion", "sort", "bit", "byte", "program")):
        return "code_logic"
    if any(k in text for k in ("cell", "dna", "membrane", "chloroplast", "organelle", "molecule", "atom", "blood", "neuron")):
        return "cell_micro"
    if any(k in text for k in ("ratio", "fraction", "percent", "compare", "bar", "chart", "growth", "probability", "statistic", "graph")):
        return "bars_comparison"
    if any(k in text for k in ("network", "connect", "system", "node", "internet", "pathway", "process", "step")):
        return "flow_network"

    fallback_by_subject = {
        "physics": ("orbit_gravity", "prism_spectrum", "wave_energy", "flow_network"),
        "biology": ("cell_micro", "cycle_loop", "flow_network", "bars_comparison"),
        "mathematics": ("bars_comparison", "wave_energy", "cycle_loop", "flow_network"),
        "history": ("timeline_era", "flow_network", "bars_comparison", "cycle_loop"),
        "computer_science": ("code_logic", "flow_network", "bars_comparison", "cycle_loop"),
        "chemistry": ("cell_micro", "prism_spectrum", "cycle_loop", "bars_comparison"),
        "general": ("flow_network", "wave_energy", "bars_comparison", "cycle_loop"),
    }
    pool = fallback_by_subject.get(subject, fallback_by_subject["general"])
    if index == total - 1:
        return "quiz_card"
    return pool[index % len(pool)]


def _build_prompt(topic: str, age: int, minutes: int) -> str:
    min_s, max_s = _scene_count_for_minutes(minutes)
    target_seconds = minutes * 60
    per_scene = max(8, round(target_seconds / max_s))
    return f"""
You are creating a concise, accurate, visually vivid educational video lesson for a learner aged {age}.
Topic: {topic}
Target video length: {minutes} minute(s) (~{target_seconds} seconds total).

Return ONLY valid JSON matching this exact schema (no markdown fences, no commentary):
{{
  "title": "Engaging, concise video title",
  "topic": "{topic}",
  "subject": "one of: physics, biology, mathematics, history, computer_science, chemistry, general",
  "target_age": {age},
  "estimated_duration_seconds": {target_seconds},
  "learning_objectives": ["2 to 3 concrete objectives"],
  "key_concepts": ["3 to 5 key terms"],
  "story_arc": "1-2 sentence narrative flow",
  "scenes": [
    {{
      "scene_number": 1,
      "title": "Short punchy scene title (3-6 words)",
      "scene_type": "one of: hook, concept, analogy, example, think, recap, quiz",
      "visual_motif": "one of: orbit_gravity, wave_energy, flow_network, cycle_loop, timeline_era, bars_comparison, cell_micro, prism_spectrum, code_logic, thinking_pause, recap_cards, quiz_card",
      "purpose": "brief learning purpose",
      "duration_seconds": {per_scene},
      "narration": "Clear, natural spoken narration (2 short engaging sentences, 20-35 words max for crisp pacing).",
      "on_screen_text": ["short punchy phrase 1", "short punchy phrase 2"],
      "visual_description": "concrete cinematic 2D/2.5D visual composition",
      "motion_direction": "camera pan/zoom and animated motion",
      "transition_to_next": "smooth transition description",
      "key_fact": "one short memorable takeaway or formula (optional, under 8 words)"
    }}
  ],
  "recap": ["3 short takeaway bullets"],
  "quick_check": {{
    "question": "One clear knowledge-check question",
    "options": ["Option A text", "Option B text", "Option C text"],
    "correct_answer": "Exact text matching one of the options",
    "explanation": "1-2 sentence explanation of why it is correct"
  }}
}}

Rules:
- Generate between {min_s} and {max_s} scenes.
- Scene durations should add up close to {target_seconds} seconds (each 8 to 20 seconds).
- Start with a hook scene, build logically through concept/analogy/example, include one thinking pause, one recap scene, and end with a quiz scene.
- Use varied visual_motif values across consecutive scenes so every scene looks visually distinct.
- Make narration strictly accurate, age-appropriate for age {age}, and pleasant to speak aloud.
- Do NOT invent citations or external sources.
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


def validate_and_normalize_lesson(
    raw: dict[str, Any],
    topic: str,
    age: int,
    minutes: int,
) -> dict[str, Any]:
    """Validate required fields and safely normalize optional fields."""
    if not isinstance(raw, dict):
        raise ValueError("Lesson payload is not a JSON object.")

    scenes_raw = raw.get("scenes")
    if not isinstance(scenes_raw, list) or len(scenes_raw) < 3:
        raise ValueError("AI returned too few scenes (need at least 3).")

    title = str(raw.get("title") or f"Understanding {topic.strip().title()}").strip()
    subject = _infer_subject(topic, raw.get("subject"))
    objectives = [
        str(o).strip() for o in (raw.get("learning_objectives") or []) if str(o).strip()
    ][:5]
    if not objectives:
        objectives = [
            f"Explain the core idea behind {topic}.",
            f"Connect {topic} to a concrete real-world example.",
        ]

    key_concepts = [
        str(c).strip() for c in (raw.get("key_concepts") or []) if str(c).strip()
    ][:6]
    if not key_concepts:
        key_concepts = [topic.strip().title()]

    story_arc = str(
        raw.get("story_arc")
        or f"We open with an intuitive hook on {topic}, explore the core mechanism step by step, pause to think, and finish with a quick check."
    ).strip()

    scenes: list[dict[str, Any]] = []
    total = min(len(scenes_raw), 8)
    for idx, s in enumerate(scenes_raw[:total]):
        if not isinstance(s, dict):
            continue
        s_title = str(s.get("title") or f"Scene {idx + 1}").strip()
        narration = str(s.get("narration") or "").strip()
        if not narration:
            raise ValueError(f"Scene {idx + 1} is missing narration.")
        visual_desc = str(
            s.get("visual_description")
            or f"Stylized cinematic 2D/2.5D diagram illustrating {s_title}."
        ).strip()
        try:
            duration = int(round(float(s.get("duration_seconds", 12))))
        except (TypeError, ValueError):
            duration = 12
        duration = max(6, min(30, duration))

        on_screen = s.get("on_screen_text")
        if isinstance(on_screen, str):
            on_screen = [on_screen.strip()] if on_screen.strip() else []
        elif isinstance(on_screen, list):
            on_screen = [str(x).strip() for x in on_screen if str(x).strip()][:3]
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

        motif = _infer_motif({**s, "scene_type": scene_type}, subject, idx, total)
        key_fact = str(s.get("key_fact") or s.get("key_formula_or_fact") or "").strip()

        scenes.append(
            {
                "scene_number": idx + 1,
                "title": s_title,
                "scene_type": scene_type,
                "visual_motif": motif,
                "purpose": str(s.get("purpose") or f"Build understanding of {s_title}").strip(),
                "duration_seconds": duration,
                "narration": narration,
                "on_screen_text": on_screen,
                "visual_description": visual_desc,
                "motion_direction": str(
                    s.get("motion_direction") or "Smooth zoom-in with layered ambient motion."
                ).strip(),
                "transition_to_next": str(
                    s.get("transition_to_next") or "Soft atmospheric crossfade."
                ).strip(),
                "key_fact": key_fact,
            }
        )

    if len(scenes) < 3:
        raise ValueError("Validated lesson has fewer than 3 valid scenes.")

    recap = [str(r).strip() for r in (raw.get("recap") or []) if str(r).strip()][:5]
    if not recap:
        recap = objectives[:3]

    qc_raw = raw.get("quick_check")
    if isinstance(qc_raw, dict):
        options = [str(o).strip() for o in (qc_raw.get("options") or []) if str(o).strip()][:4]
        if len(options) < 2:
            options = [f"Core concept of {topic}", "Unrelated guess", "None of the above"]
        correct = str(qc_raw.get("correct_answer") or options[0]).strip()
        if correct not in options:
            # Fuzzy fallback: match substring or default to first option
            match = next((o for o in options if correct.lower() in o.lower() or o.lower() in correct.lower()), None)
            correct = match or options[0]
        quick_check = {
            "question": str(qc_raw.get("question") or f"What is the key idea behind {topic}?").strip(),
            "options": options,
            "correct_answer": correct,
            "explanation": str(
                qc_raw.get("explanation") or f"This directly captures the main mechanism of {topic}."
            ).strip(),
        }
    else:
        quick_check = {
            "question": f"Which takeaway best summarizes {topic}?",
            "options": [recap[0], "It has no underlying pattern", "It cannot be modeled visually"],
            "correct_answer": recap[0],
            "explanation": "That reflects the central learning objective from this lesson.",
        }

    estimated_total = sum(s["duration_seconds"] for s in scenes)
    return {
        "title": title,
        "topic": topic.strip(),
        "subject": subject,
        "target_age": age,
        "target_minutes": minutes,
        "estimated_duration_seconds": estimated_total,
        "learning_objectives": objectives,
        "key_concepts": key_concepts,
        "story_arc": story_arc,
        "scenes": scenes,
        "recap": recap,
        "quick_check": quick_check,
        "generated_by": DEFAULT_MODEL,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def generate_lesson_plan(
    topic: str,
    age: int = 14,
    minutes: int = 1,
    model: str = DEFAULT_MODEL,
    job_id: str | None = None,
) -> dict[str, Any]:
    """Call local Ollama /api/chat and return a validated, normalized lesson dict."""
    topic_clean = topic.strip()
    if len(topic_clean) < 2:
        raise ValueError("Please enter an educational topic (at least 2 characters).")

    age = max(5, min(25, int(age)))
    minutes = max(1, min(5, int(minutes)))

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert educational video director and curriculum designer. "
                    "You teach ANY subject accurately for the requested learner age. "
                    "Respond strictly with valid JSON only."
                ),
            },
            {
                "role": "user",
                "content": _build_prompt(topic_clean, age, minutes),
            },
        ],
        "format": "json",
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.35,
            "num_predict": 2400,
        },
    }

    req = urllib.request.Request(
        OLLAMA_CHAT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    last_error: Exception | None = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=240) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:300]
            # Retry without think=False if older Ollama rejects that key
            if attempt == 0 and "think" in detail.lower():
                payload.pop("think", None)
                req = urllib.request.Request(
                    OLLAMA_CHAT_URL,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                last_error = exc
                continue
            raise RuntimeError(f"Ollama returned HTTP {exc.code}: {detail or exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                "Cannot reach local Ollama at http://localhost:11434. "
                "Please start Ollama and verify gemma4:e2b-it-qat is available."
            ) from exc
        except TimeoutError as exc:
            raise RuntimeError(
                "Local Ollama timed out while generating the lesson plan. Try a shorter duration or retry."
            ) from exc

        content = body.get("message", {}).get("content", "")
        if not content:
            last_error = ValueError("Ollama returned an empty message.")
            continue

        try:
            raw = _extract_json_object(content)
            lesson = validate_and_normalize_lesson(raw, topic_clean, age, minutes)
            lesson["generated_by"] = model
            LESSON_PLANS_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            fname = f"{slugify(topic_clean)}_{job_id or stamp}.json"
            (LESSON_PLANS_DIR / fname).write_text(
                json.dumps(lesson, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            return lesson
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = exc
            continue

    raise ValueError(f"Failed to parse valid lesson JSON from Ollama: {last_error}")
