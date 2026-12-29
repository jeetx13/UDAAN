
"""Generate a personalized four-scene lesson using local Ollama."""

import json
import ollama


MODEL = "gemma4:e2b-it-qat"


def ask(question, default):
    answer = input(f"{question} [{default}]: ").strip()
    return answer or default


def main():
    student = {
        "grade": ask("Grade", "7"),
        "topic": ask("Topic", "fractions"),
        "hero_name": ask(
            "Your superhero's name",
            "Captain Spark"
        ),
        "power": ask("Superpower", "lightning"),
        "color": ask(
            "Suit colour (red/blue/green/purple/orange)",
            "blue"
        ).lower(),
        "likes": ask("Something you love", "cricket"),
    }

    if student["color"] not in {
        "red", "blue", "green", "purple", "orange"
    }:
        raise ValueError("Unsupported suit colour.")

    scene_schema = {
        "type": "object",
        "properties": {
            "screen": {"type": "string"},
            "speech": {"type": "string"},
        },
        "required": ["screen", "speech"],
    }

    schema = {
        "type": "object",
        "properties": {
            "scenes": {
                "type": "array",
                "items": scene_schema,
                "minItems": 4,
                "maxItems": 4,
            }
        },
        "required": ["scenes"],
    }

    prompt = (
        f"You are {student['hero_name']}, an original superhero "
        f"with {student['power']} power. "
        f"Teach '{student['topic']}' to a Grade "
        f"{student['grade']} student who loves {student['likes']}. "
        "Write exactly four scenes in simple English: "
        "1. A real-life hook. "
        "2. Explain the main idea. "
        "3. Give a correct worked example. "
        "4. Ask one question and pause. "
        "Each screen title must contain at most 8 words. "
        "Each speech must contain at most 3 short sentences. "
        "All facts and mathematics must be correct."
    )

    print("\nGenerating lesson locally...")

    response = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "user", "content": prompt}
        ],
        format=schema,
        options={"temperature": 0.3},
    )

    generated = json.loads(
        response["message"]["content"]
    )

    scenes = generated.get("scenes", [])

    if len(scenes) != 4:
        raise ValueError("The model did not generate exactly four scenes.")

    for index, scene in enumerate(scenes, start=1):
        if not scene.get("screen") or not scene.get("speech"):
            raise ValueError(
                f"Scene {index} is missing its title or narration."
            )

        if len(scene["screen"].split()) > 8:
            raise ValueError(
                f"Scene {index} title exceeds 8 words."
            )

    lesson = {
        "student": student,
        "scenes": scenes,
    }

    with open(
        "lesson.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            lesson,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(
        "\nSaved lesson.json. Review the lesson, then run:"
    )
    print("python video.py")


if __name__ == "__main__":
    main()
