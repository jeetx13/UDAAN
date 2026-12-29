
"""Render an approved misconception-specific lesson."""

import json
import math
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path
import textwrap

from PIL import Image, ImageDraw, ImageFont

from video import hero, speak, COLORS


WIDTH = 1280
HEIGHT = 720

BACKGROUND = "#fff6e0"
INK = "#222222"
YELLOW = "#f4a62a"
WHITE = "#ffffff"

FPS = 10
ANIMATION_SECONDS = 2.0


def font(size):
    return ImageFont.load_default(size=size)


def get_audio_duration(path):
    """Read duration directly from the generated WAV file."""

    with wave.open(str(path), "rb") as audio:
        frames = audio.getnframes()
        sample_rate = audio.getframerate()

        if sample_rate <= 0:
            raise ValueError(
                f"Invalid WAV sample rate: {path}"
            )

        return frames / sample_rate


def draw_fraction_bar(
    draw,
    x,
    y,
    width,
    height,
    visible_numerator,
    denominator,
    actual_numerator,
):
    denominator = max(1, denominator)

    visible_numerator = max(
        0,
        min(visible_numerator, denominator)
    )

    actual_numerator = max(
        0,
        min(actual_numerator, denominator)
    )

    cell_width = width / denominator

    for index in range(denominator):
        x1 = x + index * cell_width
        x2 = x + (index + 1) * cell_width

        fill = (
            YELLOW
            if index < visible_numerator
            else WHITE
        )

        draw.rectangle(
            [x1, y, x2, y + height],
            fill=fill,
            outline=INK,
            width=3,
        )

    draw.text(
        (x + width / 2, y + height + 12),
        f"{actual_numerator}/{denominator}",
        fill=INK,
        font=font(30),
        anchor="ma",
    )


def draw_scene(
    output_path,
    scene,
    hero_name,
    color,
    mouth_open,
    progress,
):
    image = Image.new(
        "RGB",
        (WIDTH, HEIGHT),
        BACKGROUND,
    )

    draw = ImageDraw.Draw(image)

    # Heading
    heading = textwrap.fill(
        scene["screen"],
        width=35,
    )

    draw.multiline_text(
        (55, 35),
        heading,
        fill=INK,
        font=font(40),
        spacing=8,
    )

    # Fraction bars
    bars = scene.get("bars", [])
    y_positions = [190, 345]

    for index, fraction in enumerate(bars[:2]):
        try:
            numerator_text, denominator_text = fraction.split("/")

            numerator = int(numerator_text)
            denominator = int(denominator_text)

            if denominator <= 0:
                raise ValueError("Denominator must be positive.")

            numerator = max(
                0,
                min(numerator, denominator)
            )

            visible = round(
                numerator * progress
            )

            draw_fraction_bar(
                draw,
                65,
                y_positions[index],
                560,
                65,
                visible,
                denominator,
                numerator,
            )

        except (ValueError, ZeroDivisionError):
            raise ValueError(
                f"Invalid fraction bar in scene: {fraction}"
            )

    # Equation panel
    equations = scene.get("equations", [])

    if equations:
        draw.rounded_rectangle(
            [55, 515, 700, 675],
            radius=18,
            fill=WHITE,
            outline=INK,
            width=3,
        )

        for index, equation in enumerate(equations[:3]):
            draw.text(
                (80, 530 + index * 42),
                equation,
                fill=INK,
                font=font(27),
            )

    # Hero name
    draw.text(
        (970, 65),
        hero_name,
        fill=INK,
        font=font(32),
        anchor="ma",
    )

    # Hero
    hero(
        draw,
        color,
        hero_name[:1].upper(),
        mouth_open,
    )

    image.save(output_path)


def run_ffmpeg(*args):
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            *args,
        ],
        check=True,
    )


def main():
    if len(sys.argv) != 4:
        raise SystemExit(
            'Usage: python render.py library/add_denominators.json "Captain Spark" blue'
        )

    lesson_path = Path(sys.argv[1])
    hero_name = sys.argv[2]
    color_name = sys.argv[3].lower()

    if not lesson_path.is_file():
        raise SystemExit(
            f"Lesson file not found: {lesson_path}"
        )

    if color_name not in COLORS:
        raise SystemExit(
            f"Unsupported colour: {color_name}"
        )

    with lesson_path.open(
        "r",
        encoding="utf-8-sig",
    ) as file:
        lesson = json.load(file)

    if not lesson.get("approved"):
        raise SystemExit(
            "Lesson is not approved. Review it before rendering."
        )

    scenes = lesson.get("scenes", [])

    if len(scenes) != 4:
        raise SystemExit(
            "The lesson must contain exactly four scenes."
        )

    output_name = (
        f"{lesson['id']}_{color_name}_"
        f"{hero_name.replace(' ', '')}"
    )

    work = Path("build") / output_name
    videos_dir = Path("videos")

    # Start with a clean work directory.
    shutil.rmtree(work, ignore_errors=True)

    work.mkdir(
        parents=True,
        exist_ok=True,
    )

    videos_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    scene_videos = []

    for scene_index, scene in enumerate(scenes):
        print(
            f"\nRendering scene {scene_index + 1}/{len(scenes)}"
        )

        audio_path = work / f"audio_{scene_index}.wav"

        # Generate narration first so its actual duration is known.
        speak(
            scene["speech"],
            str(audio_path),
        )

        audio_duration = get_audio_duration(audio_path)

        # Add a small safety margin to avoid truncating the final audio sample.
        total_duration = audio_duration + 0.15

        frame_count = max(
            2,
            math.ceil(total_duration * FPS),
        )

        print(
            f"  Narration: {audio_duration:.2f} seconds"
        )
        print(
            f"  Frames: {frame_count}"
        )

        frame_pattern = work / (
            f"scene{scene_index}_frame%04d.png"
        )

        # Animate the fraction bars during the first two seconds.
        for frame_index in range(frame_count):
            elapsed = frame_index / FPS

            progress = min(
                1.0,
                elapsed / ANIMATION_SECONDS,
            )

            mouth_open = frame_index % 2 == 0

            frame_path = work / (
                f"scene{scene_index}_frame"
                f"{frame_index:04d}.png"
            )

            draw_scene(
                frame_path,
                scene,
                hero_name,
                COLORS[color_name],
                mouth_open,
                progress,
            )

        scene_video = work / f"scene_{scene_index}.mp4"

        run_ffmpeg(
            "-framerate",
            str(FPS),
            "-start_number",
            "0",
            "-i",
            str(frame_pattern),
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "25",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(scene_video),
        )

        scene_videos.append(scene_video)

    # Concatenate all scenes.
    manifest = work / "concat.txt"

    with manifest.open(
        "w",
        encoding="utf-8",
    ) as file:
        for scene_video in scene_videos:
            absolute_path = (
                scene_video.resolve()
                .as_posix()
            )

            file.write(
                f"file '{absolute_path}'\n"
            )

    final_path = (
        videos_dir / f"{output_name}.mp4"
    )

    run_ffmpeg(
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(manifest.resolve()),
        "-c",
        "copy",
        str(final_path.resolve()),
    )

    print("\nRendering completed.")
    print(f"Output: {final_path.resolve()}")


if __name__ == "__main__":
    main()
