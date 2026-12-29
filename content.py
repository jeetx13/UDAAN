
"""Generate and validate a misconception-specific maths lesson."""

import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import ollama


MODEL = "gemma4:e2b-it-qat"

MISTAKES = {
    "add_denominators": (
        "adds numerators and denominators, "
        "for example 1/2 + 1/3 = 2/5"
    ),
    "compare_denominators": (
        "thinks a bigger denominator means a bigger fraction"
    ),
    "equiv_additive": (
        "thinks adding the same number to the numerator "
        "and denominator keeps the fraction's value"
    ),
}


SYSTEM = """
You are an experienced Grade 7 maths teacher in India.

Create a short video lesson that fixes ONE specific mathematical misconception.

Rules:
- Use simple English, short sentences and a kind tone.
- Never call the student wrong or weak.
- Exactly 4 scenes:
  1. A real-life hook.
  2. Explain why the mistaken method fails.
  3. Teach the correct method step by step.
  4. Ask one new question and pause.
- Screen titles must contain at most 8 words.
- Speech must contain at most 3 short sentences.
- Say fractions in words in the speech.
- Each scene must contain 1 or 2 fraction bars.
- Write bars as fractions such as 1/2.
- Denominators must be 12 or less.
- Bars must match the scene's explanation.
- Equations must contain only true calculations.
- Use fraction equations with +, - and =.
- Never put a false equation in the equations list.
- Do not use brand names or existing fictional characters.
- Do not mention caste, religion, money problems or marks.
"""


STRING_ARRAY = {
    "type": "array",
    "items": {"type": "string"},
}

SCENE_SCHEMA = {
    "type": "object",
    "properties": {
        "screen": {"type": "string"},
        "speech": {"type": "string"},
        "bars": {
            **STRING_ARRAY,
            "minItems": 1,
            "maxItems": 2,
        },
        "equations": STRING_ARRAY,
    },
    "required": [
        "screen",
        "speech",
        "bars",
        "equations",
    ],
}

SCHEMA = {
    "type": "object",
    "properties": {
        "scenes": {
            "type": "array",
            "items": SCENE_SCHEMA,
            "minItems": 4,
            "maxItems": 4,
        }
    },
    "required": ["scenes"],
}


TERM = r"\s*\d+\s*/\s*[1-9]\d*\s*"
SIDE = rf"{TERM}([+-]{TERM})*"


def evaluate_side(side):
    total = Fraction(0)

    matches = re.findall(
        r"([+-]?)\s*(\d+)\s*/\s*(\d+)",
        side
    )

    for sign, numerator, denominator in matches:
        fraction = Fraction(
            int(numerator),
            int(denominator)
        )

        total += -fraction if sign == "-" else fraction

    return total


def validate_lesson(lesson):
    issues = []

    scenes = lesson.get("scenes")

    if not isinstance(scenes, list) or len(scenes) != 4:
        return ["Lesson must contain exactly four scenes."]

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            issues.append(f"Scene {index}: invalid scene object.")
            continue

        for field in ("screen", "speech", "bars", "equations"):
            if field not in scene:
                issues.append(
                    f"Scene {index}: missing {field}."
                )

        if not isinstance(scene.get("screen"), str):
            issues.append(f"Scene {index}: invalid screen text.")
            continue

        if not isinstance(scene.get("speech"), str):
            issues.append(f"Scene {index}: invalid speech.")
            continue

        bars = scene.get("bars", [])
        equations = scene.get("equations", [])

        if not isinstance(bars, list) or not 1 <= len(bars) <= 2:
            issues.append(
                f"Scene {index}: requires one or two bars."
            )
            bars = []

        if not isinstance(equations, list):
            issues.append(
                f"Scene {index}: equations must be a list."
            )
            equations = []

        for bar in bars:
            if not isinstance(bar, str):
                issues.append(
                    f"Scene {index}: invalid bar value."
                )
                continue

            match = re.fullmatch(
                r"(\d+)/(\d+)",
                bar
            )

            if not match:
                issues.append(
                    f"Scene {index}: invalid bar {bar}."
                )
                continue

            numerator = int(match.group(1))
            denominator = int(match.group(2))

            if not (0 <= numerator <= denominator <= 12):
                issues.append(
                    f"Scene {index}: invalid bar {bar}."
                )

        for equation in equations:
            if not isinstance(equation, str):
                issues.append(
                    f"Scene {index}: invalid equation."
                )
                continue

            sides = equation.split("=")

            if len(sides) < 2:
                issues.append(
                    f"Scene {index}: cannot check {equation}."
                )
                continue

            if not all(
                re.fullmatch(SIDE, side)
                for side in sides
            ):
                issues.append(
                    f"Scene {index}: cannot check {equation}."
                )
                continue

            values = {
                evaluate_side(side)
                for side in sides
            }

            if len(values) != 1:
                issues.append(
                    f"Scene {index}: WRONG {equation}."
                )

        if len(scene["screen"].split()) > 8:
            issues.append(
                f"Scene {index}: screen text exceeds 8 words."
            )

    return issues


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: python content.py add_denominators"
        )
        print("Available mistakes:")
        for mistake in MISTAKES:
            print(f"  - {mistake}")
        raise SystemExit(1)

    mistake_id = sys.argv[1]

    if mistake_id not in MISTAKES:
        raise SystemExit(
            f"Unknown mistake: {mistake_id}"
        )

    user_prompt = (
        "Mistake to fix: the student "
        + MISTAKES[mistake_id]
        + "."
    )

    lesson = None
    issues = []

    for attempt in range(3):
        print(
            f"Generating lesson attempt {attempt + 1}/3..."
        )

        response = ollama.chat(
            model=MODEL,
            format=SCHEMA,
            think=False,
            options={"temperature": 0.3},
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
        )

        lesson = json.loads(
            response["message"]["content"]
        )

        issues = validate_lesson(lesson)

        if not issues:
            break

        print("Validation issues:", issues)

    lesson.update(
        id=mistake_id,
        approved=False,
        issues=issues,
    )

    library = Path("library")
    library.mkdir(exist_ok=True)

    output_path = library / f"{mistake_id}.json"

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            lesson,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(f"\nSaved: {output_path}")
    print("Open issues:", issues)

    if issues:
        print(
            "Do not approve this lesson until every issue is fixed."
        )
    else:
        print(
            "Automatic mathematical checks passed. "
            "Manual review is still required."
        )


if __name__ == "__main__":
    main()
