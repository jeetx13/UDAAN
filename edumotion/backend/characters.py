"""Plug-in character registry and safe original custom-character builder (Phase 4).

Characters live as self-contained folders under `edumotion/assets/characters/<id>/`:
  - `character.json` (id, name, voice, personality, colors, poses map, built_in)
  - `<pose>.png` (transparent RGBA sprites: idle, talk, point, think, excited)

Captain Spark's existing canonical sprites inside `edumotion/assets/captain_spark/`
are referenced directly and NEVER modified or overwritten.

Custom characters are generated purely from safe original geometric Pillow parts.
Copyrighted character names, real people names, and offensive names are blocked.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from config import CAPTAIN_SPARK_DIR, EDUMOTION_DIR, slugify

CHARACTERS_DIR = EDUMOTION_DIR / "assets" / "characters"
FRONTEND_CHARS_DIR = EDUMOTION_DIR / "frontend" / "public" / "characters"
POSES = ("idle", "talk", "point", "think", "excited")

# Strict blocklist: copyrighted franchises, famous real people, and offensive terms
BLOCKED_NAME_TERMS = (
    # Copyrighted characters / franchises
    "mario", "luigi", "pikachu", "pokemon", "pokémon", "charizard", "ash ketchum",
    "spiderman", "spider-man", "ironman", "iron man", "batman", "superman", "joker",
    "hulk", "thor", "captain america", "avengers", "deadpool", "wolverine",
    "mickey", "minnie", "donald duck", "goofy", "elsa", "anna", "olaf", "moana",
    "simba", "woody", "buzz lightyear", "shrek", "spongebob", "sponge bob", "patrick star",
    "sonic", "tails", "knuckles", "kirby", "zelda", "link", "minecraft steve",
    "harry potter", "hermione", "dumbledore", "voldemort", "darth vader", "yoda", "luke skywalker",
    "goku", "naruto", "sasuke", "luffy", "doraemon", "shinchan", "chhota bheem", "motu", "patlu",
    "ben 10", "peppa pig", "dora the explorer", "barbie", "optimus prime", "bumblebee",
    "hello kitty", "snoopy", "garfield", "tom and jerry", "scooby", "bugs bunny", "minion",
    "simpson", "homer", "bart", "stewie", "bluey", "paw patrol", "elsa", "disney", "marvel", "pixar",
    # Real public figures / historical names people may try to impersonate
    "einstein", "newton", "elon", "musk", "trump", "biden", "modi", "obama", "putin",
    "taylor swift", "messi", "ronaldo", "virat", "kohli", "gandhi", "hitler", "stalin",
    # Offensive / unsafe words
    "fuck", "shit", "bitch", "asshole", "bastard", "dick", "pussy", "cunt", "nigger", "faggot",
    "retard", "slut", "whore", "nazi", "porn", "sex", "kill", "rape", "idiot", "stupid",
)

SAFE_BODY_STYLES = ("explorer", "scholar", "helper")
SAFE_ACCESSORIES = ("goggles", "glasses", "headband", "cap", "none")

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _hex_to_rgb(hx: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    s = (hx or "").strip()
    if not HEX_COLOR_RE.match(s):
        return fallback
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


def _shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(c * factor))) for c in rgb)  # type: ignore[return-value]


def check_character_name_safe(name: str) -> tuple[bool, str | None]:
    clean = re.sub(r"\s+", " ", (name or "").strip())
    if len(clean) < 2:
        return False, "Name must be at least 2 characters."
    if len(clean) > 28:
        return False, "Name must be 28 characters or fewer."
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9 _'-]*$", clean):
        return False, "Use letters, numbers, spaces, hyphens, or apostrophes only."
    low = clean.lower()
    compact = re.sub(r"[^a-z0-9]", "", low)
    for term in BLOCKED_NAME_TERMS:
        t_low = term.lower()
        t_comp = re.sub(r"[^a-z0-9]", "", t_low)
        if re.search(rf"(?<!\w){re.escape(t_low)}(?!\w)", low) or (len(t_comp) >= 5 and t_comp in compact):
            return False, f"That name cannot be used (avoid copyrighted, real-person, or offensive names)."
    return True, None


def _draw_original_pose(
    pose: str,
    body_style: str,
    skin_rgb: tuple[int, int, int],
    outfit_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
    hair_rgb: tuple[int, int, int],
    accessory: str,
) -> Image.Image:
    """Render a crisp, friendly original 360×520 RGBA character sprite from geometric parts."""
    W, H = 360, 520
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (28, 28, 32, 255)
    outfit_hi = _shade(outfit_rgb, 1.18)
    outfit_dk = _shade(outfit_rgb, 0.72)
    accent_dk = _shade(accent_rgb, 0.78)
    cx = W // 2

    # Back cape / satchel / scholar scarf
    if body_style == "explorer":
        cape_sway = 14 if pose in ("point", "excited") else 0
        d.polygon(
            [(cx - 56, 258), (cx + 56, 258), (cx + 96 + cape_sway, 434), (cx - 96, 430)],
            fill=(*accent_rgb, 255),
            outline=ink,
            width=5,
        )
    elif body_style == "scholar":
        d.rounded_rectangle((cx - 64, 252, cx + 64, 284), radius=14, fill=(*accent_rgb, 255), outline=ink, width=4)
        d.rounded_rectangle((cx + 18, 272, cx + 48, 356), radius=10, fill=(*accent_dk, 255), outline=ink, width=4)

    # Legs & boots
    for side in (-1, 1):
        lx = cx + side * 34
        d.rounded_rectangle((lx - 20, 386, lx + 20, 466), radius=14, fill=(*outfit_dk, 255), outline=ink, width=5)
        d.rounded_rectangle((lx - 28, 456, lx + 28, 496), radius=14, fill=(*accent_rgb, 255), outline=ink, width=5)

    # Torso
    torso_top, torso_bot = 252, 404
    if body_style == "helper":
        # Rounded lantern-style friendly robot body
        d.rounded_rectangle((cx - 68, torso_top, cx + 68, torso_bot), radius=34, fill=(*outfit_rgb, 255), outline=ink, width=5)
        d.rounded_rectangle((cx - 38, torso_top + 38, cx + 38, torso_top + 96), radius=14, fill=(244, 240, 230, 255), outline=ink, width=4)
        d.ellipse((cx - 16, torso_top + 52, cx + 16, torso_top + 84), fill=(*accent_rgb, 255), outline=ink, width=3)
    else:
        d.rounded_rectangle((cx - 60, torso_top, cx + 60, torso_bot), radius=26, fill=(*outfit_rgb, 255), outline=ink, width=5)
        # Chest emblem (original diamond / star spark)
        d.polygon([(cx, torso_top + 34), (cx + 18, torso_top + 60), (cx, torso_top + 86), (cx - 18, torso_top + 60)], fill=(*accent_rgb, 255), outline=ink, width=3)
        # Belt
        d.rounded_rectangle((cx - 62, 360, cx + 62, 382), radius=8, fill=(*accent_dk, 255), outline=ink, width=4)
        d.rounded_rectangle((cx - 16, 358, cx + 16, 384), radius=6, fill=(240, 198, 72, 255), outline=ink, width=3)

    # Arms per pose
    def draw_arm(p0: tuple[int, int], p1: tuple[int, int]) -> None:
        d.line([p0, p1], fill=ink, width=36)
        d.line([p0, p1], fill=(*outfit_hi, 255), width=26)
        d.ellipse((p1[0] - 18, p1[1] - 18, p1[0] + 18, p1[1] + 18), fill=(248, 246, 240, 255), outline=ink, width=4)

    if pose == "point":
        draw_arm((cx - 56, 286), (cx - 88, 352))
        draw_arm((cx + 56, 286), (cx + 142, 266))
        d.rounded_rectangle((cx + 144, 258, cx + 172, 272), radius=6, fill=(248, 246, 240, 255), outline=ink, width=3)
    elif pose == "excited":
        draw_arm((cx - 56, 286), (cx - 110, 200))
        draw_arm((cx + 56, 286), (cx + 110, 200))
    elif pose == "think":
        draw_arm((cx - 56, 286), (cx - 84, 352))
        draw_arm((cx + 56, 286), (cx + 42, 238))
    elif pose == "talk":
        draw_arm((cx - 56, 286), (cx - 90, 344))
        draw_arm((cx + 56, 286), (cx + 116, 304))
    else:  # idle
        draw_arm((cx - 56, 286), (cx - 92, 350))
        draw_arm((cx + 56, 286), (cx + 92, 350))

    # Head base
    hy = 152
    if body_style == "helper":
        # Rounded friendly screen-visor head
        d.line([(cx, 32), (cx, 66)], fill=ink, width=6)
        d.ellipse((cx - 12, 20, cx + 12, 44), fill=(*accent_rgb, 255), outline=ink, width=4)
        d.rounded_rectangle((cx - 86, 68, cx + 86, 244), radius=46, fill=(*outfit_hi, 255), outline=ink, width=5)
        d.rounded_rectangle((cx - 68, 98, cx + 68, 214), radius=28, fill=(28, 34, 42, 255), outline=ink, width=4)
        eye_col = (242, 212, 92, 255)
        for ex in (cx - 28, cx + 28):
            if pose == "excited":
                d.arc((ex - 16, 134, ex + 16, 166), 190, 350, fill=eye_col, width=7)
            else:
                d.ellipse((ex - 14, 136, ex + 14, 166), fill=eye_col)
                d.ellipse((ex - 4, 140, ex + 5, 149), fill=(255, 255, 255, 255))
        if pose == "talk":
            d.ellipse((cx - 12, 178, cx + 12, 200), fill=eye_col)
        elif pose == "think":
            d.line([(cx - 14, 188), (cx + 12, 184)], fill=eye_col, width=5)
        else:
            d.arc((cx - 20, 170, cx + 20, 198), 15, 165, fill=eye_col, width=5)
    else:
        # Original tousled hair back
        d.ellipse((cx - 94, 52, cx + 94, 212), fill=(*hair_rgb, 255), outline=ink, width=5)
        # Ears
        for side in (-1, 1):
            d.ellipse((cx + side * 80 - 16, 146, cx + side * 80 + 16, 180), fill=(*skin_rgb, 255), outline=ink, width=4)
        # Face
        d.ellipse((cx - 80, 74, cx + 80, 238), fill=(*skin_rgb, 255), outline=ink, width=5)
        # Hair bangs
        d.chord((cx - 88, 56, cx + 88, 166), 180, 360, fill=(*hair_rgb, 255), outline=ink, width=5)
        # Soft cheek blush
        d.ellipse((cx - 58, 176, cx - 34, 192), fill=(228, 136, 122, 95))
        d.ellipse((cx + 34, 176, cx + 58, 192), fill=(228, 136, 122, 95))
        # Eyes
        for ex in (cx - 28, cx + 28):
            if pose == "excited":
                d.arc((ex - 16, 142, ex + 16, 174), 190, 350, fill=ink, width=6)
            else:
                d.ellipse((ex - 16, 138, ex + 16, 174), fill=(255, 255, 255, 255), outline=ink, width=4)
                off = 3 if pose == "point" else (0 if pose != "think" else -3)
                d.ellipse((ex - 9 + off, 146, ex + 9 + off, 168), fill=(62, 42, 28, 255))
                d.ellipse((ex - 2 + off, 148, ex + 5 + off, 155), fill=(255, 255, 255, 255))
        # Mouth
        if pose == "talk":
            d.ellipse((cx - 12, 186, cx + 12, 212), fill=(176, 68, 62, 255), outline=ink, width=4)
        elif pose == "think":
            d.line([(cx - 12, 198), (cx + 12, 194)], fill=ink, width=4)
        else:
            d.arc((cx - 20, 180, cx + 20, 210), 20, 160, fill=ink, width=5)

    # Headgear accessory
    if accessory == "goggles":
        d.rounded_rectangle((cx - 88, 86, cx + 88, 108), radius=10, fill=(*accent_rgb, 255), outline=ink, width=4)
        for gx in (cx - 34, cx + 34):
            d.ellipse((gx - 28, 72, gx + 28, 120), fill=(96, 198, 232, 240), outline=(*outfit_dk, 255), width=6)
            d.arc((gx - 18, 82, gx + 14, 108), 190, 280, fill=(255, 255, 255, 190), width=4)
    elif accessory == "glasses" and body_style != "helper":
        for gx in (cx - 28, cx + 28):
            d.ellipse((gx - 23, 132, gx + 23, 178), outline=ink, width=5)
        d.line([(cx - 5, 154), (cx + 5, 154)], fill=ink, width=5)
    elif accessory == "headband":
        d.rounded_rectangle((cx - 86, 86, cx + 86, 106), radius=8, fill=(*accent_rgb, 255), outline=ink, width=4)
    elif accessory == "cap":
        d.chord((cx - 88, 42, cx + 88, 134), 180, 360, fill=(*accent_rgb, 255), outline=ink, width=5)
        d.rounded_rectangle((cx - 6, 86, cx + 106, 108), radius=9, fill=(*accent_dk, 255), outline=ink, width=4)

    return im


def _seed_builtin_plugins() -> None:
    """Ensure Captain Spark (referencing canonical folder) and an original helper bot exist."""
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    FRONTEND_CHARS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Captain Spark plug-in manifest (points straight to canonical untouched assets)
    spark_dir = CHARACTERS_DIR / "captain_spark"
    spark_dir.mkdir(parents=True, exist_ok=True)
    spark_manifest = spark_dir / "character.json"
    if not spark_manifest.exists():
        spark_manifest.write_text(
            json.dumps(
                {
                    "id": "captain_spark",
                    "name": "Captain Spark",
                    "voice": "lessac",
                    "personality": "Curious, encouraging young explorer who guides learners with predictions and clear analogies.",
                    "colors": {"primary": "#1455c4", "accent": "#b32922", "highlight": "#e5b024"},
                    "built_in": True,
                    "sprite_dir": str(CAPTAIN_SPARK_DIR),
                    "preview_url": "/captain_spark/idle.png",
                    "poses": {p: f"/captain_spark/{p}.png" for p in POSES},
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    # 2. Original built-in plug-in: Pip Lantern (warm helper robot — zero copyrighted likeness)
    pip_dir = CHARACTERS_DIR / "pip_lantern"
    pip_pub = FRONTEND_CHARS_DIR / "pip_lantern"
    pip_manifest = pip_dir / "character.json"
    if not pip_manifest.exists():
        pip_dir.mkdir(parents=True, exist_ok=True)
        pip_pub.mkdir(parents=True, exist_ok=True)
        for p in POSES:
            sprite = _draw_original_pose(
                pose=p,
                body_style="helper",
                skin_rgb=(244, 214, 186),
                outfit_rgb=(46, 118, 102),
                accent_rgb=(229, 176, 36),
                hair_rgb=(70, 50, 36),
                accessory="none",
            )
            sprite.save(pip_dir / f"{p}.png", "PNG")
            sprite.save(pip_pub / f"{p}.png", "PNG")
        pip_manifest.write_text(
            json.dumps(
                {
                    "id": "pip_lantern",
                    "name": "Pip Lantern",
                    "voice": "ryan",
                    "personality": "Calm, steady study buddy who pauses thoughtfully and celebrates small steps.",
                    "colors": {"primary": "#2e7666", "accent": "#e5b024", "highlight": "#d4e8e2"},
                    "built_in": True,
                    "preview_url": "/characters/pip_lantern/idle.png",
                    "poses": {p: f"/characters/pip_lantern/{p}.png" for p in POSES},
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


def list_characters() -> list[dict[str, Any]]:
    _seed_builtin_plugins()
    out: list[dict[str, Any]] = []
    # Always include a plain (no character) option handled cleanly by UI
    for manifest in sorted(CHARACTERS_DIR.glob("*/character.json")):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("id") and data.get("name"):
                out.append(data)
        except Exception:
            continue
    # Keep Captain Spark first for familiarity
    out.sort(key=lambda c: (0 if c["id"] == "captain_spark" else (1 if c.get("built_in") else 2), c["name"].lower()))
    return out


def get_character(character_id: str | None) -> dict[str, Any] | None:
    if not character_id or character_id in ("none", "plain"):
        return None
    for ch in list_characters():
        if ch["id"] == character_id:
            return ch
    return None


def resolve_character_pose_path(character_id: str | None, pose: str) -> Path | None:
    if not character_id or character_id in ("none", "plain"):
        return None
    if pose not in ("idle", "talk", "point", "point_left", "think", "excited"):
        return None
    ch = get_character(character_id)
    if not ch:
        return None
    if ch["id"] == "captain_spark":
        p = CAPTAIN_SPARK_DIR / f"{pose}.png"
        return p if p.exists() else None
    actual_pose = "point" if pose == "point_left" else pose
    p = CHARACTERS_DIR / ch["id"] / f"{actual_pose}.png"
    return p if p.exists() else None


def create_custom_character(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a safe original character plug-in folder from user choices."""
    _seed_builtin_plugins()
    name = re.sub(r"\s+", " ", str(payload.get("name") or "").strip())
    ok, err = check_character_name_safe(name)
    if not ok:
        raise ValueError(err or "Invalid character name.")

    body_style = str(payload.get("body_style") or "explorer").lower().strip()
    if body_style not in SAFE_BODY_STYLES:
        body_style = "explorer"

    accessory = str(payload.get("accessory") or "goggles").lower().strip()
    if accessory not in SAFE_ACCESSORIES:
        accessory = "goggles"

    voice = re.sub(r"[^a-zA-Z0-9_-]", "", str(payload.get("voice") or "lessac").lower())[:24] or "lessac"
    personality = re.sub(r"\s+", " ", str(payload.get("personality") or f"Friendly guide {name} who asks curious questions.").strip())[:160]

    colors = payload.get("colors") if isinstance(payload.get("colors"), dict) else {}
    skin_rgb = _hex_to_rgb(str(colors.get("skin") or "#f0c8a0"), (240, 200, 160))
    outfit_rgb = _hex_to_rgb(str(colors.get("primary") or "#2a5d9e"), (42, 93, 158))
    accent_rgb = _hex_to_rgb(str(colors.get("accent") or "#b32922"), (179, 41, 34))
    hair_rgb = _hex_to_rgb(str(colors.get("hair") or "#4f2f1e"), (79, 47, 30))

    base_id = slugify(name, 24).replace("-", "_")
    cid = f"custom_{base_id}"
    idx = 2
    while (CHARACTERS_DIR / cid).exists():
        cid = f"custom_{base_id}_{idx}"
        idx += 1

    cdir = CHARACTERS_DIR / cid
    pub_dir = FRONTEND_CHARS_DIR / cid
    cdir.mkdir(parents=True, exist_ok=True)
    pub_dir.mkdir(parents=True, exist_ok=True)

    for pose in POSES:
        sprite = _draw_original_pose(pose, body_style, skin_rgb, outfit_rgb, accent_rgb, hair_rgb, accessory)
        sprite.save(cdir / f"{pose}.png", "PNG")
        sprite.save(pub_dir / f"{pose}.png", "PNG")

    manifest = {
        "id": cid,
        "name": name,
        "voice": voice,
        "personality": personality,
        "body_style": body_style,
        "accessory": accessory,
        "colors": {
            "skin": f"#{skin_rgb[0]:02x}{skin_rgb[1]:02x}{skin_rgb[2]:02x}",
            "primary": f"#{outfit_rgb[0]:02x}{outfit_rgb[1]:02x}{outfit_rgb[2]:02x}",
            "accent": f"#{accent_rgb[0]:02x}{accent_rgb[1]:02x}{accent_rgb[2]:02x}",
            "hair": f"#{hair_rgb[0]:02x}{hair_rgb[1]:02x}{hair_rgb[2]:02x}",
        },
        "built_in": False,
        "preview_url": f"/characters/{cid}/idle.png",
        "poses": {p: f"/characters/{cid}/{p}.png" for p in POSES},
    }
    (cdir / "character.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
