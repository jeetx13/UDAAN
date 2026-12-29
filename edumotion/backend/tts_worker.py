"""Isolated SAPI5/pyttsx3 narration worker.

Runs as a standalone subprocess per scene so Windows COM initializes and
releases cleanly without blocking the HTTP server threads.
"""

from __future__ import annotations

import argparse
import json
import sys
import wave
from pathlib import Path


def list_voices() -> list[dict[str, str]]:
    import pyttsx3

    engine = pyttsx3.init()
    out = []
    for v in engine.getProperty("voices") or []:
        name = getattr(v, "name", "")
        vid = getattr(v, "id", "")
        short = "zira" if "zira" in name.lower() else ("david" if "david" in name.lower() else name)
        out.append({"id": vid, "name": name, "key": short})
    return out


def synthesize(text: str, out_wav: Path, voice_key: str = "zira", rate: int = 165) -> float:
    import pyttsx3

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    engine = pyttsx3.init()
    engine.setProperty("rate", rate)
    engine.setProperty("volume", 1.0)

    voices = engine.getProperty("voices") or []
    vk = (voice_key or "").lower()
    chosen = None
    for v in voices:
        name = getattr(v, "name", "").lower()
        vid = getattr(v, "id", "").lower()
        if vk and (vk in name or vk in vid):
            chosen = v.id
            break
    if chosen:
        engine.setProperty("voice", chosen)

    engine.save_to_file(text, str(out_wav))
    engine.runAndWait()
    engine.stop()

    if not out_wav.exists() or out_wav.stat().st_size < 100:
        raise RuntimeError("TTS did not produce a valid WAV file.")

    with wave.open(str(out_wav), "rb") as wf:
        frames = wf.getnframes()
        framerate = wf.getframerate() or 22050
        return round(frames / float(framerate), 3)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list-voices", action="store_true")
    parser.add_argument("--text-file", type=str)
    parser.add_argument("--out", type=str)
    parser.add_argument("--voice", default="zira")
    parser.add_argument("--rate", type=int, default=165)
    args = parser.parse_args()

    try:
        if args.list_voices:
            print(json.dumps(list_voices()))
            return 0
        if not args.text_file or not args.out:
            print(json.dumps({"error": "Missing --text-file or --out"}), file=sys.stderr)
            return 2
        text = Path(args.text_file).read_text(encoding="utf-8").strip()
        duration = synthesize(text, Path(args.out), voice_key=args.voice, rate=args.rate)
        print(json.dumps({"ok": True, "duration": duration}))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
