"""Six-scene Captain Spark story renderer.
Keeps the existing local pyttsx3 + FFmpeg pipeline.
Run: python render_story.py
"""
import math
import shutil
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from video import speak

W, H, FPS = 1280, 720, 12
ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
BUILD = ROOT / "build" / "captain_spark_story"
OUTPUT = ROOT / "videos" / "captain_spark_pizza_mission.mp4"

INK = "#26334A"
CREAM = "#FFF6E6"
YELLOW = "#FFD45C"
RED = "#E85B4A"
GREEN = "#2F9B70"
BLUE = "#2865C7"
WHITE = "#FFFFFF"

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
    # Simple original side characters, deliberately drawn as clean vector figures.
    draw.ellipse((x-48, y+142, x+58, y+165), fill=(30, 30, 30, 45))
    draw.rounded_rectangle((x-37, y+55, x+37, y+145), radius=22, fill=shirt, outline=INK, width=4)
    draw.ellipse((x-42, y-25, x+42, y+65), fill="#F2C49A", outline=INK, width=4)
    draw.pieslice((x-44, y-32, x+44, y+45), 180, 360, fill=hair, outline=INK, width=3)
    for ex in (x-17, x+17):
        draw.ellipse((ex-5, y+15, ex+5, y+27), fill=INK)
    draw.arc((x-15, y+25, x+15, y+48), 5, 175, fill="#9C3F35", width=3)
    draw.text((x, y+180), label, font=font(20), fill=INK, anchor="mm")

def draw_fraction_card(draw, x, y, label, filename, size=230):
    path = ASSETS / "props" / filename
    if path.exists():
        im = Image.open(path).convert("RGBA")
        im.thumbnail((size, size), Image.Resampling.LANCZOS)
        draw._image.paste(im, (int(x-im.width/2), int(y-im.height/2)), im)
    draw.text((x, y+size/2+12), label, font=font(30), fill=INK, anchor="mm")

def draw_scene(scene, index, progress, frame_no):
    bg_path = ASSETS / "backgrounds" / scene["bg"]
    if not bg_path.exists():
        raise FileNotFoundError(f"Missing background: {bg_path}")
    base = cover(bg_path)
    draw = ImageDraw.Draw(base, "RGBA")

    # Title ribbon
    draw.rounded_rectangle((28, 24, 790, 105), radius=22, fill=(255,255,255,235), outline=INK, width=4)
    draw.text((55, 43), scene["title"], font=font(42), fill=INK)

    # Story objects and simple scene-specific motion.
    kind = scene["visual"]
    bob = int(5 * math.sin(frame_no / 5))
    if kind == "intro":
        draw_friend(draw, 920, 360+bob, "#E76F51", "#5B3427", "Mia")
        draw_friend(draw, 1080, 360-bob, "#48A9A6", "#3B2A20", "Leo")
        draw_fraction_card(draw, 665, 390, "1/2", "pizza_half.png", 210)
        draw_fraction_card(draw, 850, 390, "1/3", "pizza_third.png", 210)
    elif kind == "wrong":
        draw_fraction_card(draw, 470, 390, "1/2", "pizza_half.png", 220)
        draw.text((650, 380), "+", font=font(66), fill=INK, anchor="mm")
        draw_fraction_card(draw, 820, 390, "1/3", "pizza_third.png", 220)
        rounded_panel(draw, (425, 570, 850, 660), fill="#FFE2D8", outline=RED)
        draw.text((638, 590), "1/2 + 1/3 = 2/5 ?", font=font(38), fill=RED, anchor="ma")
        draw.text((638, 635), "Not quite! Different-sized pieces.", font=font(22), fill=INK, anchor="ma")
    elif kind == "convert":
        draw_fraction_card(draw, 400, 390, "1/2 = 3/6", "pizza_sixths.png", 260)
        draw.text((650, 380), "→", font=font(62), fill=GREEN, anchor="mm")
        draw_fraction_card(draw, 900, 390, "1/3 = 2/6", "pizza_sixths.png", 260)
        draw.text((650, 620), "Same-sized pieces: sixths!", font=font(34), fill=INK, anchor="mm")
    elif kind == "add":
        draw_fraction_card(draw, 400, 385, "3/6", "pizza_sixths.png", 270)
        draw.text((650, 375), "+", font=font(68), fill=INK, anchor="mm")
        draw_fraction_card(draw, 900, 385, "2/6", "pizza_sixths.png", 270)
        rounded_panel(draw, (450, 570, 830, 660), fill="#E2F5E9", outline=GREEN)
        draw.text((640, 590), "3/6 + 2/6 = 5/6", font=font(36), fill=GREEN, anchor="ma")
    elif kind == "quiz":
        rounded_panel(draw, (280, 205, 1000, 605), fill=(255,255,255,245), outline=BLUE, width=5)
        draw.text((640, 250), "1/4 + 1/2 = ?", font=font(62), fill=INK, anchor="mm")
        for j, answer in enumerate(("1/6", "2/6", "3/4")):
            bx = 355 + j*205
            draw.rounded_rectangle((bx, 370, bx+170, 470), radius=20, fill="#EAF1FF", outline=BLUE, width=4)
            draw.text((bx+85, 400), answer, font=font(38), fill=BLUE, anchor="ma")
        draw.text((640, 535), "Pause and answer in the quiz!", font=font(30), fill=INK, anchor="mm")
    elif kind == "celebrate":
        draw_fraction_card(draw, 650, 395, "3/4", "pizza_half.png", 285)
        draw.text((650, 615), "One half = two fourths. 2/4 + 1/4 = 3/4", font=font(28), fill=GREEN, anchor="mm")

    # Composite actual Captain Spark transparent pose.
    pose_path = ASSETS / "characters" / scene["pose"]
    if not pose_path.exists():
        raise FileNotFoundError(f"Missing character pose: {pose_path}")
    spark = Image.open(pose_path).convert("RGBA")
    target_h = 520
    target_w = int(spark.width * target_h / spark.height)
    spark = spark.resize((target_w, target_h), Image.Resampling.LANCZOS)
    # Slight idle bob for life; avoid large movement that looks unstable.
    x = 28
    y = 175 + bob
    base.alpha_composite(spark, (x, y))

    # Narration caption strip
    draw = ImageDraw.Draw(base, "RGBA")
    draw.rounded_rectangle((24, 660, 1256, 706), radius=14, fill=(25, 39, 60, 220))
    caption = scene["speech"]
    if len(caption) > 110:
        caption = caption[:107].rsplit(" ", 1)[0] + "..."
    draw.text((48, 672), caption, font=font(19), fill=WHITE)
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
        duration = audio_duration(wav) + 0.25
        frames = max(2, math.ceil(duration * FPS))
        pattern = BUILD / f"frame_{i}_%04d.png"

        for n in range(frames):
            frame = draw_scene(scene, i, min(1, n / max(1, frames-1)), n)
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
    print("The quiz scene is a timed prompt; actual answer input will be added in the companion interface.")

if __name__ == "__main__":
    main()
