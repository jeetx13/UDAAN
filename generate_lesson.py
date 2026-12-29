import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "gemma4:e2b-it-qat"
OUTPUT_DIR = Path(__file__).resolve().parent / "generated" / "lesson_plans"


def slugify(value):
    return (re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")[:60]
            or "lesson")


def make_prompt(topic, age, minutes):
    return f"""
Create an accurate, engaging educational mini-lesson and cinematic 2D/2.5D
scene plan for a learner aged {age}. Topic: {topic}. Target length: {minutes} minutes.

Return ONLY valid JSON with this exact structure:
{{
  "title": "engaging title",
  "topic": "{topic}",
  "target_age": {age},
  "estimated_duration_seconds": 120,
  "learning_objectives": ["..."],
  "key_concepts": ["..."],
  "story_arc": "short narrative journey",
  "scenes": [
    {{
      "scene_number": 1,
      "title": "scene title",
      "purpose": "learning purpose",
      "duration_seconds": 15,
      "narration": "natural spoken narration",
      "on_screen_text": ["short phrase"],
      "visual_description": "specific cinematic 2D/2.5D composition",
      "motion_direction": "camera and object movement",
      "transition_to_next": "transition description"
    }}
  ],
  "recap": ["takeaway"],
  "quick_check": {{
    "question": "question",
    "options": ["A", "B", "C"],
    "correct_answer": "exact option text",
    "explanation": "short explanation"
  }}
}}

Rules:
- Create 5 to 8 scenes with durations adding up to about {minutes} minutes.
- Begin with a hook; build from intuitive foundations to deeper understanding.
- Include a concrete analogy/example and a moment for the learner to think.
- End with a recap and one useful knowledge-check question.
- Keep narration accurate, age-appropriate, and easy to speak aloud.
- Make each visual description concrete and visually distinct.
- Maintain a consistent cinematic 2D/2.5D art direction.
- Do not invent citations or claim to have checked external sources.
- Output no markdown fences or commentary outside the JSON.
""".strip()


def generate(topic, age, minutes, model):
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an accurate educational lesson designer. Return only the requested JSON."},
            {"role": "user", "content": make_prompt(topic, age, minutes)}
        ],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.35}
    }
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError("Cannot reach Ollama at localhost:11434. Start the Ollama app/service.") from exc

    content = result.get("message", {}).get("content", "")
    lesson = json.loads(content)
    required = ("title", "topic", "learning_objectives", "scenes", "recap", "quick_check")
    missing = [key for key in required if key not in lesson]
    if missing:
        raise ValueError("Model output is missing: " + ", ".join(missing))
    if not isinstance(lesson["scenes"], list) or len(lesson["scenes"]) < 3:
        raise ValueError("Model returned too few scenes.")
    for i, scene in enumerate(lesson["scenes"], 1):
        for key in ("title", "narration", "visual_description", "duration_seconds"):
            if key not in scene:
                raise ValueError(f"Scene {i} is missing {key}.")
    return lesson


def main():
    parser = argparse.ArgumentParser(description="Generate a local AI lesson and scene plan.")
    parser.add_argument("topic", help="Lesson topic (only required input).")
    parser.add_argument("--age", type=int, default=12, help="Learner age; default 12.")
    parser.add_argument("--minutes", type=int, default=2, help="Target length 1-10 minutes; default 2.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    if not 5 <= args.age <= 25:
        parser.error("--age must be between 5 and 25.")
    if not 1 <= args.minutes <= 10:
        parser.error("--minutes must be between 1 and 10.")

    print(f"Generating '{args.topic}' locally with {args.model} ...")
    try:
        lesson = generate(args.topic, args.age, args.minutes, args.model)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = OUTPUT_DIR / f"{slugify(args.topic)}_{stamp}.json"
    path.write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\nLesson: {lesson['title']}")
    print(f"Scenes: {len(lesson['scenes'])}")
    print(f"Saved: {path}")
    print("\nScene outline:")
    for scene in lesson["scenes"]:
        print(f"  {scene.get('scene_number', '?')}. {scene['title']} ({scene['duration_seconds']}s)")
    print("\nMilestone 1 complete. Existing renderers and videos were not modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
