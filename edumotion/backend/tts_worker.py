"""Offline TTS worker supporting Piper neural voices + Windows SAPI5 fallback.

Runs as a standalone subprocess per scene so neither ONNX nor Windows COM
ever stalls the HTTP server threads. ZERO cloud calls.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path

from config import VOICES_DIR

PIPER_VOICE_META = {
    "lessac": {
        "file": "en_US-lessac-medium.onnx",
        "name": "Lessac (US English)",
        "role": "Warm teacher",
        "length_scale": 1.04,
    },
    "ryan": {
        "file": "en_US-ryan-medium.onnx",
        "name": "Ryan (US English)",
        "role": "Calm documentary narrator",
        "length_scale": 1.06,
    },
}


def list_voices() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    # Check local Piper neural ONNX voices first
    try:
        import piper_tts  # noqa: F401
        for key, meta in PIPER_VOICE_META.items():
            onnx = VOICES_DIR / meta["file"]
            cfg = VOICES_DIR / (meta["file"] + ".json")
            if onnx.exists() and onnx.stat().st_size > 1_000_000 and cfg.exists():
                out.append(
                    {
                        "id": str(onnx),
                        "name": meta["name"],
                        "key": key,
                        "engine": "piper",
                        "quality": "Neural (Offline ONNX)",
                        "role": meta["role"],
                    }
                )
    except Exception:
        pass

    # Always enumerate SAPI5 fallback voices
    try:
        import pyttsx3

        engine = pyttsx3.init()
        for v in engine.getProperty("voices") or []:
            name = getattr(v, "name", "")
            vid = getattr(v, "id", "")
            if "zira" in name.lower():
                key, role = "zira", "Fallback voice (Zira)"
            elif "david" in name.lower():
                key, role = "david", "Fallback voice (David)"
            else:
                key, role = name[:16].lower().replace(" ", "_"), "Fallback voice"
            out.append(
                {
                    "id": vid,
                    "name": name,
                    "key": key,
                    "engine": "sapi5",
                    "quality": "System SAPI5",
                    "role": role,
                }
            )
    except Exception:
        pass

    return out


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate() or 22050
        return round(frames / float(rate), 3)


def _synth_piper(text: str, raw_wav: Path, voice_key: str) -> tuple[float, str]:
    from piper_tts.voice import PiperVoice
    from piper_tts.config import SynthesisConfig

    meta = PIPER_VOICE_META.get(voice_key)
    if not meta:
        # Pick first available Piper voice
        for k, m in PIPER_VOICE_META.items():
            if (VOICES_DIR / m["file"]).exists():
                voice_key, meta = k, m
                break
    if not meta:
        raise FileNotFoundError("No local Piper voice model found.")

    onnx_path = VOICES_DIR / meta["file"]
    cfg_path = VOICES_DIR / (meta["file"] + ".json")
    if not onnx_path.exists() or not cfg_path.exists():
        raise FileNotFoundError(f"Missing Piper voice files for {voice_key}.")

    voice = PiperVoice.load(str(onnx_path), config_path=str(cfg_path))
    syn_cfg = SynthesisConfig(
        length_scale=float(meta.get("length_scale", 1.04)),
        noise_scale=0.667,
        noise_w_scale=0.8,
    )
    with wave.open(str(raw_wav), "wb") as wf:
        voice.synthesize_wav(text, wf, syn_config=syn_cfg)

    return _wav_duration(raw_wav), f"piper:{voice_key}"


def _synth_sapi5(text: str, raw_wav: Path, voice_key: str, rate: int = 160) -> tuple[float, str]:
    import pyttsx3

    engine = pyttsx3.init()
    engine.setProperty("rate", rate)
    engine.setProperty("volume", 1.0)
    voices = engine.getProperty("voices") or []
    vk = (voice_key or "").lower()
    chosen_key = "sapi5"
    for v in voices:
        name = getattr(v, "name", "").lower()
        vid = getattr(v, "id", "").lower()
        if vk and (vk in name or vk in vid):
            engine.setProperty("voice", v.id)
            chosen_key = f"sapi5:{vk}"
            break
    engine.save_to_file(text, str(raw_wav))
    engine.runAndWait()
    engine.stop()
    return _wav_duration(raw_wav), chosen_key


def _finish_audio(raw_wav: Path, out_wav: Path) -> float:
    """Gentle offline audio finishing: trim silence, high-pass, light warmth EQ, EBU R128 loudnorm."""
    af_chain = (
        "highpass=f=75,"
        "lowpass=f=11000,"
        "equalizer=f=220:t=q:w=1.2:g=1.4,"
        "equalizer=f=3600:t=q:w=1.4:g=1.2,"
        "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.08,"
        "loudnorm=I=-16:TP=-1.5:LRA=11"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(raw_wav),
        "-af", af_chain,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
    if res.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size < 1000:
        # Fallback: copy raw wav safely
        out_wav.write_bytes(raw_wav.read_bytes())
    return _wav_duration(out_wav)


def synthesize(text: str, out_wav: Path, voice_key: str = "lessac") -> dict[str, object]:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    raw_wav = out_wav.with_suffix(".raw.wav")
    try:
        used_engine = ""
        vk = (voice_key or "lessac").lower().strip()
        if vk in PIPER_VOICE_META:
            try:
                _dur, used_engine = _synth_piper(text, raw_wav, vk)
            except Exception as piper_err:
                sys.stderr.write(f"Piper fallback to SAPI5: {piper_err}\n")
                _dur, used_engine = _synth_sapi5(text, raw_wav, "zira")
        else:
            _dur, used_engine = _synth_sapi5(text, raw_wav, vk)

        if not raw_wav.exists() or raw_wav.stat().st_size < 200:
            raise RuntimeError("TTS produced an empty audio file.")

        final_dur = _finish_audio(raw_wav, out_wav)
        return {"ok": True, "duration": final_dur, "engine": used_engine}
    finally:
        if raw_wav.exists():
            try:
                raw_wav.unlink()
            except OSError:
                pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list-voices", action="store_true")
    parser.add_argument("--text-file", type=str)
    parser.add_argument("--out", type=str)
    parser.add_argument("--voice", default="lessac")
    args = parser.parse_args()

    try:
        if args.list_voices:
            print(json.dumps(list_voices()))
            return 0
        if not args.text_file or not args.out:
            print(json.dumps({"ok": False, "error": "Missing --text-file or --out"}), file=sys.stderr)
            return 2
        text = Path(args.text_file).read_text(encoding="utf-8").strip()
        result = synthesize(text, Path(args.out), voice_key=args.voice)
        print(json.dumps(result))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
