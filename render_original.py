import json, os, shutil, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
from video import hero, speak, ffmpeg, COLORS

def frame(path, scene, name, color, shown, mouth):
    img = Image.new("RGB", (1280, 720), "#fff6e0")
    d = ImageDraw.Draw(img)
    big = ImageFont.load_default(size=44)
    d.multiline_text((60, 40), textwrap.fill(scene["screen"], 28), fill="#222",
                     font=ImageFont.load_default(size=40))
    left = shown
    for row, frac in enumerate(scene["bars"]):
        n, total = map(int, frac.split("/"))
        y, w = 200 + row * 190, 620 / total
        for k in range(total):
            fill = "#f4a62a" if k < min(n, left) else "white"
            d.rectangle([60 + k * w, y, 60 + (k + 1) * w, y + 90], fill=fill, outline="#222", width=4)
        left = max(0, left - n)
        d.text((60, y + 105), frac, fill="#222", font=big)
    d.text((970, 80), name, fill="#222", font=big, anchor="ma")
    hero(d, color, name[:1].upper(), mouth)
    img.save(path)

file, name, colour = sys.argv[1], sys.argv[2], sys.argv[3].lower()
with open(file, encoding="utf-8") as f:
    lesson = json.load(f)
if not lesson["approved"]:
    sys.exit("Lesson is not approved yet.")
out = f"{lesson['id']}_{colour}_{name.replace(' ', '')}"
work = f"build/{out}"
shutil.rmtree(work, ignore_errors=True)  # never reuse old frames
os.makedirs(work)
os.makedirs("videos", exist_ok=True)
parts = []
for i, scene in enumerate(lesson["scenes"]):
    speak(scene["speech"], f"{work}/a{i}.wav")
    filled = sum(int(b.split("/")[0]) for b in scene["bars"])
    lines = []
    for t in range(600):  # up to 2 minutes of 0.2 s frames; -shortest cuts at audio end
        shown = min(filled, t // 3)
        mouth = t % 2
        png = f"s{i}_{shown}_{mouth}.png"
        if not os.path.exists(f"{work}/{png}"):
            frame(f"{work}/{png}", scene, name, COLORS[colour], shown, bool(mouth))
        lines.append(f"file '{png}'\nduration 0.2\n")
    with open(f"{work}/f{i}.txt", "w") as f:
        f.write("".join(lines))
    ffmpeg("-f", "concat", "-i", f"{work}/f{i}.txt", "-i", f"{work}/a{i}.wav", "-shortest",
           "-r", "25", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", f"{work}/s{i}.mp4")
    parts.append(f"file 's{i}.mp4'\n")
with open(f"{work}/list.txt", "w") as f:
    f.write("".join(parts))
ffmpeg("-f", "concat", "-i", f"{work}/list.txt", "-c", "copy", f"videos/{out}.mp4")
print("Done:", out)
