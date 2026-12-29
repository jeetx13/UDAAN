"""Step 2: draw the hero, make the voice, build lesson.mp4."""
import json, os, subprocess, textwrap
import pyttsx3
from PIL import Image, ImageDraw, ImageFont

COLORS = {"red": "#d63a3a", "blue": "#2563c9", "green": "#23875a",
          "purple": "#7446b8", "orange": "#e07a1f"}

def hero(d, color, initial, mouth_open):
    d.polygon([(900, 330), (760, 700), (1180, 700), (1040, 330)], fill="#8b1e3f")   # cape
    d.rounded_rectangle([870, 340, 1070, 600], 50, fill=color)                      # body
    d.rounded_rectangle([890, 580, 955, 700], 20, fill=color)                       # legs
    d.rounded_rectangle([985, 580, 1050, 700], 20, fill=color)
    d.line([(885, 380), (810, 500)], fill=color, width=48)                          # arms
    d.line([(1055, 380), (1130, 280)], fill=color, width=48)
    d.ellipse([870, 150, 1070, 350], fill="#c98e62")                                # head
    d.rounded_rectangle([885, 210, 1055, 260], 25, fill=color)                      # mask
    for x in (930, 1010):
        d.ellipse([x - 14, 222, x + 14, 248], fill="white")
        d.ellipse([x - 6, 229, x + 6, 241], fill="black")
    if mouth_open:
        d.ellipse([945, 285, 995, 320], fill="#5a1f1f")
    else:
        d.arc([940, 270, 1000, 310], 20, 160, fill="#5a1f1f", width=6)
    d.ellipse([930, 410, 1010, 490], fill="white")                                  # badge
    d.text((970, 450), initial, fill=color, anchor="mm", font=ImageFont.load_default(size=50))

def slide(path, text, student, mouth_open):
    img = Image.new("RGB", (1280, 720), "#fff6e0")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([50, 100, 720, 480], 30, fill="white", outline="#222", width=5)
    d.multiline_text((90, 150), textwrap.fill(text, 20), fill="#222", spacing=18,
                     font=ImageFont.load_default(size=56))
    d.text((90, 520), student["hero_name"], fill="#222", font=ImageFont.load_default(size=40))
    color = COLORS.get(student["color"].lower(), COLORS["blue"])
    hero(d, color, student["hero_name"][:1].upper(), mouth_open)
    img.save(path)

def speak(text, path):
    engine = pyttsx3.init()
    engine.setProperty("rate", 150)
    engine.save_to_file(text, path)
    engine.runAndWait()

def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

def main():
    with open("lesson.json", encoding="utf-8") as f:
        lesson = json.load(f)
    os.makedirs("build", exist_ok=True)
    parts = []
    for i, scene in enumerate(lesson["scenes"]):
        for name, is_open in (("closed", False), ("open", True)):
            slide(f"build/{name}{i}.png", scene["screen"], lesson["student"], is_open)
        speak(scene["speech"], f"build/a{i}.wav")
        with open(f"build/f{i}.txt", "w") as f:
            f.write(f"file 'closed{i}.png'\nduration 0.2\nfile 'open{i}.png'\nduration 0.2\n")
        ffmpeg("-stream_loop", "-1", "-f", "concat", "-i", f"build/f{i}.txt",
               "-i", f"build/a{i}.wav", "-shortest", "-r", "25",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", f"build/s{i}.mp4")
        parts.append(f"file 's{i}.mp4'\n")
    with open("build/list.txt", "w") as f:
        f.write("".join(parts))
    ffmpeg("-f", "concat", "-i", "build/list.txt", "-c", "copy", "lesson.mp4")
    print("Done: lesson.mp4")

if __name__ == "__main__":
    main()
