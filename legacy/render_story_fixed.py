"""Six-scene Captain Spark story renderer (corrected visuals and captions).
Keeps the existing local pyttsx3 + FFmpeg pipeline.
Run: python render_story_fixed.py

This writes a separate output and does not modify render.py.
"""
import math
import shutil
import subprocess
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from video import speak

W, H, FPS = 1280, 720, 12
ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
BUILD = ROOT / "build" / "captain_spark_story_fixed"
OUTPUT = ROOT / "videos" / "captain_spark_pizza_mission_fixed.mp4"

INK = "#26334A"
GREEN = "#23875A"
BLUE = "#2865C7"
WHITE = "#FFFFFF"
PIZZA = "#E9A83B"
CRUST = "#B96B32"
TOPPING = "#B83F35"

SCENES = [
    {
        "bg": "pizza_shop.png", "pose": "spark_idle.png",
        "title": "A PIZZA MISSION!",
        "speech": "Hello, team! I'm Captain Spark. Two friends are sharing pizza with me. One gets one half, and the other gets one third. Can you help us find how much pizza we have altogether?",
        "visual": "intro"
    },
    {
        "bg": "pizza_shop.png", "pose": "spark_think.png",
        "title": "WAIT... IS THIS RIGHT?",
        "speech": "I have an idea! One half plus one third must be two fifths... Hmm. That does not look right. A half and a third are not the same size. We need equal-sized pieces before we add.",
        "visual": "wrong"
    },
    {
        "bg": "classroom.png", "pose": "spark_point.png",
        "title": "MAKE EQUAL PIECES",
        "speech": "Let's split each pizza into six equal pieces. One half is the same as three sixths. One third is the same as two sixths. Now every piece is the same size!",
        "visual": "convert"
    },
    {
        "bg": "classroom.png", "pose": "spark_talk.png",
        "title": "NOW WE CAN ADD!",
        "speech": "Three sixths plus two sixths. We add the top numbers: three plus two equals five. We keep the denominator six. Our answer is five sixths. Great teamwork!",
        "visual": "add"
    },
    {
        "bg": "classroom.png", "pose": "spark_point.png",
        "title": "YOUR TURN, TEAM!",
        "speech": "Your turn! What is one fourth plus one half? Think about a common denominator. Pause the video and choose your answer in the quiz. I'll be waiting!",
        "visual": "quiz"
    },
    {
        "bg": "classroom.png", "pose": "spark_excited.png",
        "title": "YOU DID IT!",
        "speech": "The answer is three fourths! One half is two fourths. Two fourths plus one fourth makes three fourths. Remember: make the denominators the same, then add the numerators. See you on the next mission!",
        "visual": "celebrate"
    },
]


def font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def cover(path):
    im = Image.open(path).convert("RGB")
    scale = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.Resampling.LANCZOS)
    x = (im.width - W) // 2
    y = (im.height - H) // 2
    return im.crop((x, y, x + W, y + H)).convert("RGBA")


def rounded_panel(draw, box, fill=WHITE, outline=INK, radius=24, width=4):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_friend(draw, x, y, shirt, hair, label):
    draw.ellipse((x-48, y+142, x+58, y+165), fill=(30, 30, 30, 45))
    draw.rounded_rectangle((x-37, y+55, x+37, y+145), radius=22, fill=shirt, outline=INK, width=4)
    draw.ellipse((x-42, y-25, x+42, y+65), fill="#F2C49A", outline=INK, width=4)
    draw.pieslice((x-44, y-32, x+44, y+45), 180, 360, fill=hair, outline=INK, width=3)
    for ex in (x-17, x+17):
        draw.ellipse((ex-5, y+15, ex+5, y+27), fill=INK)
    draw.arc((x-15, y+25, x+15, y+48), 5, 175, fill="#9C3F35", width=3)
    draw.text((x, y+180), label, font=font(20), fill=INK, anchor="mm")


def draw_pizza(draw, cx, cy, radius, numerator, denominator, label):
    """Draw a mathematically exact highlighted fraction of a pizza."""
    box = (cx-radius, cy-radius, cx+radius, cy+radius)
    draw.ellipse(box, fill=CRUST, outline=INK, width=4)
    pad = max(7, int(radius * 0.09))
    inner = (cx-radius+pad, cy-radius+pad, cx+radius-pad, cy+radius-pad)
    draw.ellipse(inner, fill="#F4C96B", outline="#D89B42", width=2)

    # Highlight each selected equal sector, starting at the top.
    start = -90
    step = 360 / denominator
    for i in range(numerator):
        a0 = start + i * step
        a1 = start + (i + 1) * step
        draw.pieslice(inner, a0, a1, fill=PIZZA, outline=INK, width=2)
        # Small topping dots, positioned safely inside the sector.
        mid = math.radians((a0 + a1) / 2)
        rr = radius * 0.48
        tx, ty = cx + math.cos(mid) * rr, cy + math.sin(mid) * rr
        dot = max(3, int(radius * 0.045))
        draw.ellipse((tx-dot, ty-dot, tx+dot, ty+dot), fill=TOPPING)

    # Draw all equal division lines, including unhighlighted sectors.
    for i in range(denominator):
        angle = math.radians(start + i * step)
        ex = cx + math.cos(angle) * (radius-pad)
        ey = cy + math.sin(angle) * (radius-pad)
        draw.line((cx, cy, ex, ey), fill=INK, width=3)

    draw.ellipse(inner, outline=INK, width=3)
    draw.text((cx, cy+radius+28), label, font=font(29), fill=INK, anchor="mm")


def draw_caption(draw, speech):
    # Use a three-line subtitle area instead of truncating narration.
    draw.rounded_rectangle((20, 620, 1260, 710), radius=16, fill=(25, 39, 60, 238))
    lines = textwrap.wrap(speech, width=116)
    if len(lines) > 3:
        lines = lines[:2] + [textwrap.shorten(" ".join(lines[2:]), width=116, placeholder="…")]
    y = 633 if len(lines) == 3 else (642 if len(lines) == 2 else 654)
    for line in lines:
        draw.text((48, y), line, font=font(18), fill=WHITE)
        y += 23


def draw_scene(scene, frame_no):
    bg_path = ASSETS / "backgrounds" / scene["bg"]
    if not bg_path.exists():
        raise FileNotFoundError(f"Missing background: {bg_path}")
    base = cover(bg_path)
    draw = ImageDraw.Draw(base, "RGBA")

    # Cover the pre-existing chalkboard writing with a clean teaching panel.
    # This prevents old background equations conflicting with the current step.
    if scene["bg"] == "classroom.png":
        rounded_panel(draw, (270, 135, 1235, 605), fill=(250, 250, 244, 248), outline=INK, radius=28, width=4)

    draw.rounded_rectangle((28, 24, 790, 105), radius=22, fill=(255,255,255,240), outline=INK, width=4)
    draw.text((55, 43), scene["title"], font=font(42), fill=INK)

    kind = scene["visual"]
    bob = int(5 * math.sin(frame_no / 5))

    if kind == "intro":
        draw_friend(draw, 920, 345+bob, "#E76F51", "#5B3427", "Mia")
        draw_friend(draw, 1080, 345-bob, "#48A9A6", "#3B2A20", "Leo")
        draw_pizza(draw, 610, 365, 92, 1, 2, "1/2")
        draw_pizza(draw, 790, 365, 92, 1, 3, "1/3")
    elif kind == "wrong":
        draw_pizza(draw, 470, 350, 92, 1, 2, "1/2")
        draw.text((640, 350), "+", font=font(66), fill=INK, anchor="mm")
        draw_pizza(draw, 810, 350, 92, 1, 3, "1/3")
        rounded_panel(draw, (420, 515, 1080, 590), fill="#FFE2D8", outline="#E85B4A")
        draw.text((750, 530), "1/2 + 1/3 = 2/5 ?", font=font(38), fill="#D63A3A", anchor="ma")
        draw.text((750, 572), "Not quite! The pieces are different sizes.", font=font(22), fill=INK, anchor="ma")
    elif kind == "convert":
        draw_pizza(draw, 500, 340, 115, 3, 6, "1/2 = 3/6")
        draw.text((750, 340), "→", font=font(62), fill=GREEN, anchor="mm")
        draw_pizza(draw, 1010, 340, 115, 2, 6, "1/3 = 2/6")
        draw.text((750, 535), "Same-sized pieces: sixths!", font=font(34), fill=INK, anchor="mm")
    elif kind == "add":
        draw_pizza(draw, 500, 330, 112, 3, 6, "3/6")
        draw.text((750, 330), "+", font=font(68), fill=INK, anchor="mm")
        draw_pizza(draw, 1000, 330, 112, 2, 6, "2/6")
        rounded_panel(draw, (520, 505, 1020, 585), fill="#E2F5E9", outline=GREEN)
        draw.text((770, 520), "3/6 + 2/6 = 5/6", font=font(38), fill=GREEN, anchor="ma")
    elif kind == "quiz":
        rounded_panel(draw, (340, 190, 1160, 585), fill=(255,255,255,255), outline=BLUE, width=5)
        draw.text((750, 250), "1/4 + 1/2 = ?", font=font(62), fill=INK, anchor="mm")
        for j, answer in enumerate(("1/6", "2/6", "3/4")):
            bx = 415 + j*245
            draw.rounded_rectangle((bx, 365, bx+190, 465), radius=20, fill="#EAF1FF", outline=BLUE, width=4)
            draw.text((bx+95, 395), answer, font=font(38), fill=BLUE, anchor="ma")
        draw.text((750, 530), "Pause the video, then answer in the interactive quiz.", font=font(25), fill=INK, anchor="mm")
    elif kind == "celebrate":
        draw_pizza(draw, 750, 335, 135, 3, 4, "3/4")
        draw.text((750, 535), "1/2 = 2/4     •     2/4 + 1/4 = 3/4", font=font(31), fill=GREEN, anchor="mm")

    pose_path = ASSETS / "characters" / scene["pose"]
    if not pose_path.exists():
        raise FileNotFoundError(f"Missing character pose: {pose_path}")
    spark = Image.open(pose_path).convert("RGBA")
    target_h = 465
    target_w = int(spark.width * target_h / spark.height)
    spark = spark.resize((target_w, target_h), Image.Resampling.LANCZOS)
    base.alpha_composite(spark, (18, 160 + bob))

    draw = ImageDraw.Draw(base, "RGBA")
    draw_caption(draw, scene["speech"])
    return base.convert("RGB")


def audio_duration(path):
    with wave.open(str(path), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(BUILD, ignore_errors=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    clips = []

    for i, scene in enumerate(SCENES):
        print(f"\nScene {i+1}/{len(SCENES)}: {scene['title']}")
        wav = BUILD / f"audio_{i}.wav"
        speak(scene["speech"], str(wav))
        duration = audio_duration(wav) + 0.35
        frames = max(2, math.ceil(duration * FPS))
        pattern = BUILD / f"frame_{i}_%04d.png"

        for n in range(frames):
            frame = draw_scene(scene, n)
            frame.save(BUILD / f"frame_{i}_{n:04d}.png")

        clip = BUILD / f"scene_{i}.mp4"
        ffmpeg(
            "-framerate", str(FPS),
            "-start_number", "0",
            "-i", pattern,
            "-i", wav,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "veryfast",
            "-pix_fmt", "yuv420p", "-r", "25",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", clip
        )
        clips.append(clip)

    manifest = BUILD / "concat.txt"
    with manifest.open("w", encoding="utf-8") as f:
        for clip in clips:
            f.write(f"file '{clip.resolve().as_posix()}'\n")

    ffmpeg("-f", "concat", "-safe", "0", "-i", manifest, "-c", "copy", OUTPUT)
    print(f"\nDONE: {OUTPUT}")
    print("Quiz scene remains a video prompt; the clickable quiz will be a separate companion page.")


if __name__ == "__main__":
    main()
