"""Offline TTS worker supporting Kokoro ONNX, Piper neural voices, and Windows SAPI5 fallback.

Phase 3 features:
- Kokoro ONNX support (`af_heart`, `af_bella`, `am_michael`) when local model files exist in
  `edumotion/models/kokoro/`, falling back gracefully to Piper and then Windows SAPI5.
- Sentence-by-sentence synthesis with prosody tagging (`hook`, `explain`, `key_point`,
  `question`, `encouragement`, `recap`) varying speed & trailing pause per sentence.
- Returns exact per-sentence timing array (`sentences: [{index, text, tag, start, end, duration}]`)
  so captions and visual reveals lock to REAL spoken durations.
- Supports editable pronunciation dictionary (`pronunciation_dict.py`), speed override,
  and voice preview generation. ZERO cloud calls.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

from config import MODELS_DIR, VOICES_DIR
from pronunciation_dict import (
    apply_pronunciation_dict,
    load_pronunciation_dict,
    tag_scene_sentences,
)

KOKORO_DIR = MODELS_DIR / "kokoro"
KOKORO_ONNX_FILE = KOKORO_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES_FILE = KOKORO_DIR / "voices-v1.0.bin"

KOKORO_VOICE_META = {
    "kokoro_heart": {"voice_id": "af_heart", "name": "Heart (Kokoro US)", "role": "Warm expressive teacher"},
    "kokoro_bella": {"voice_id": "af_bella", "name": "Bella (Kokoro US)", "role": "Friendly explainer"},
    "kokoro_michael": {"voice_id": "am_michael", "name": "Michael (Kokoro US)", "role": "Calm documentary voice"},
}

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
    # Optional Hindi Piper model when downloaded offline into edumotion/models/voices/
    "hi_priyamvada": {
        "file": "hi_IN-priyamvada-medium.onnx",
        "name": "Priyamvada (Hindi, Piper)",
        "role": "Hindi voice (CC BY-NC-SA 4.0, pending native review)",
        "length_scale": 1.06,
        "language": "hi",
    },
    "gu_google": {
        "file": "gu_IN-google-medium.onnx",
        "name": "Google OpenSLR-78 (Gujarati, Piper)",
        "role": "Gujarati voice (CC BY-SA 4.0, pending native review)",
        "length_scale": 1.06,
        "language": "gu",
    },
}


def kokoro_ready() -> bool:
    try:
        import kokoro_onnx  # noqa: F401
        return (
            KOKORO_ONNX_FILE.exists()
            and KOKORO_ONNX_FILE.stat().st_size > 10_000_000
            and KOKORO_VOICES_FILE.exists()
            and KOKORO_VOICES_FILE.stat().st_size > 1_000_000
        )
    except Exception:
        return False


def list_voices() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []

    # 1. Kokoro ONNX neural voices (preferred when model files present)
    if kokoro_ready():
        for key, meta in KOKORO_VOICE_META.items():
            out.append(
                {
                    "id": str(KOKORO_ONNX_FILE),
                    "name": meta["name"],
                    "key": key,
                    "engine": "kokoro",
                    "quality": "Neural (Kokoro ONNX, offline)",
                    "role": meta["role"],
                }
            )

    # 2. Local Piper neural ONNX voices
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
                        "quality": "Neural (Piper ONNX, offline)",
                        "role": meta["role"],
                        "language": meta.get("language", "en"),
                    }
                )
    except Exception:
        pass

    # 3. Windows SAPI5 fallback voices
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


def _read_wav_mono_f32(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        rate = wf.getframerate()
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        data = np.frombuffer(raw, dtype=np.uint8).astype(np.float32) / 128.0 - 1.0
    if nch > 1:
        data = data.reshape(-1, nch).mean(axis=1)
    return data, rate


def _write_wav_mono(path: Path, samples: np.ndarray, sample_rate: int) -> float:
    clipped = np.clip(samples, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return round(len(pcm) / float(sample_rate), 3)


def _synth_kokoro_single(text: str, voice_key: str, speed: float, model_cache: dict[str, Any]) -> tuple[np.ndarray, int, str]:
    from kokoro_onnx import Kokoro

    if "kokoro" not in model_cache:
        model_cache["kokoro"] = Kokoro(str(KOKORO_ONNX_FILE), str(KOKORO_VOICES_FILE))
    kokoro = model_cache["kokoro"]
    meta = KOKORO_VOICE_META.get(voice_key, KOKORO_VOICE_META["kokoro_heart"])
    vid = meta["voice_id"]
    samples, sr = kokoro.create(text, voice=vid, speed=max(0.65, min(1.45, float(speed))), lang="en-us")
    return np.asarray(samples, dtype=np.float32), int(sr), f"kokoro:{vid}"


def _synth_piper_single(text: str, tmp_wav: Path, voice_key: str, speed: float, model_cache: dict[str, Any]) -> tuple[np.ndarray, int, str]:
    from piper_tts.voice import PiperVoice
    from piper_tts.config import SynthesisConfig

    meta = PIPER_VOICE_META.get(voice_key)
    if not meta:
        for k, m in PIPER_VOICE_META.items():
            if (VOICES_DIR / m["file"]).exists():
                voice_key, meta = k, m
                break
    if not meta:
        raise FileNotFoundError("No local Piper voice model found.")

    cache_key = f"piper:{voice_key}"
    if cache_key not in model_cache:
        onnx_path = VOICES_DIR / meta["file"]
        cfg_path = VOICES_DIR / (meta["file"] + ".json")
        if not onnx_path.exists() or not cfg_path.exists():
            raise FileNotFoundError(f"Missing Piper voice files for {voice_key}.")
        model_cache[cache_key] = PiperVoice.load(str(onnx_path), config_path=str(cfg_path))

    voice = model_cache[cache_key]
    base_scale = float(meta.get("length_scale", 1.04))
    # Piper length_scale is inverse of speed (smaller = faster)
    eff_scale = max(0.68, min(1.55, base_scale / max(0.65, float(speed))))
    syn_cfg = SynthesisConfig(length_scale=eff_scale, noise_scale=0.667, noise_w_scale=0.8)
    with wave.open(str(tmp_wav), "wb") as wf:
        voice.synthesize_wav(text, wf, syn_config=syn_cfg)
    samples, sr = _read_wav_mono_f32(tmp_wav)
    return samples, sr, f"piper:{voice_key}"


def _synth_sapi5_single(text: str, tmp_wav: Path, voice_key: str, speed: float) -> tuple[np.ndarray, int, str]:
    import pyttsx3

    engine = pyttsx3.init()
    rate = int(max(105, min(230, 160 * float(speed))))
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
    engine.save_to_file(text, str(tmp_wav))
    engine.runAndWait()
    engine.stop()
    samples, sr = _read_wav_mono_f32(tmp_wav)
    return samples, sr, chosen_key


def _finish_audio(raw_wav: Path, out_wav: Path) -> float:
    """Gentle offline audio finishing: high/low pass, light warmth EQ, EBU R128 loudnorm."""
    af_chain = (
        "highpass=f=75,"
        "lowpass=f=11000,"
        "equalizer=f=220:t=q:w=1.2:g=1.4,"
        "equalizer=f=3600:t=q:w=1.4:g=1.2,"
        "loudnorm=I=-16:TP=-1.5:LRA=11"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(raw_wav),
        "-af", af_chain,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    if res.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size < 1000:
        out_wav.write_bytes(raw_wav.read_bytes())
    return _wav_duration(out_wav)


def synthesize(
    text: str,
    out_wav: Path,
    voice_key: str = "kokoro_heart",
    speed: float = 1.0,
    scene_type: str = "concept",
    pause_scale: float = 1.0,
) -> dict[str, Any]:
    """Synthesize text sentence-by-sentence with prosody tags & exact sentence timings."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    raw_wav = out_wav.with_suffix(".raw.wav")
    tmp_wav = out_wav.with_suffix(".sent.wav")
    pron_dict = load_pronunciation_dict()
    vk = (voice_key or "lessac").lower().strip()
    model_cache: dict[str, Any] = {}

    tagged_sentences = tag_scene_sentences(text, scene_type=scene_type, base_speed=speed)
    if not tagged_sentences:
        tagged_sentences = [{"index": 0, "text": text.strip(), "tag": "explain", "speed": speed, "pause_after": 0.2}]

    chunks: list[np.ndarray] = []
    timings: list[dict[str, Any]] = []
    sample_rate = 24000
    cursor = 0.0
    used_engine = ""

    try:
        for item in tagged_sentences:
            spoken_txt = apply_pronunciation_dict(item["text"], pron_dict)
            s_speed = float(item["speed"])
            pause_after = float(item["pause_after"]) * max(0.6, min(1.8, float(pause_scale)))

            samples: np.ndarray | None = None
            sr = 22050
            eng = ""

            # Engine cascade: Kokoro -> Piper -> SAPI5
            if vk in KOKORO_VOICE_META and kokoro_ready():
                try:
                    samples, sr, eng = _synth_kokoro_single(spoken_txt, vk, s_speed, model_cache)
                except Exception as k_err:
                    sys.stderr.write(f"Kokoro fallback to Piper: {k_err}\n")

            if samples is None and (vk in PIPER_VOICE_META or vk in KOKORO_VOICE_META):
                piper_key = vk if vk in PIPER_VOICE_META else ("ryan" if "michael" in vk else "lessac")
                try:
                    samples, sr, eng = _synth_piper_single(spoken_txt, tmp_wav, piper_key, s_speed, model_cache)
                except Exception as p_err:
                    sys.stderr.write(f"Piper fallback to SAPI5: {p_err}\n")

            if samples is None:
                sapi_key = vk if vk not in KOKORO_VOICE_META and vk not in PIPER_VOICE_META else "zira"
                samples, sr, eng = _synth_sapi5_single(spoken_txt, tmp_wav, sapi_key, s_speed)

            if not chunks:
                sample_rate = sr
            elif sr != sample_rate and len(samples) > 0:
                # Simple linear resample to keep all sentences aligned cleanly
                new_len = max(1, int(round(len(samples) * (sample_rate / float(sr)))))
                samples = np.interp(np.linspace(0, len(samples) - 1, new_len), np.arange(len(samples)), samples).astype(np.float32)

            dur_s = len(samples) / float(sample_rate)
            start_t = cursor
            end_t = cursor + dur_s
            chunks.append(samples)
            if pause_after > 0.02:
                pad_n = int(round(pause_after * sample_rate))
                chunks.append(np.zeros(pad_n, dtype=np.float32))
                cursor = end_t + pause_after
            else:
                cursor = end_t

            timings.append(
                {
                    "index": item["index"],
                    "text": item["text"],
                    "tag": item["tag"],
                    "speed": s_speed,
                    "start": round(start_t, 3),
                    "end": round(end_t, 3),
                    "duration": round(dur_s, 3),
                    "pause_after": round(pause_after, 3),
                }
            )
            used_engine = eng

        combined = np.concatenate(chunks) if chunks else np.zeros(sample_rate, dtype=np.float32)
        raw_dur = _write_wav_mono(raw_wav, combined, sample_rate)
        if not raw_wav.exists() or raw_wav.stat().st_size < 200:
            raise RuntimeError("TTS produced an empty audio file.")

        final_dur = _finish_audio(raw_wav, out_wav)
        # Keep sentence timing metadata side-by-side for caption/animation sync
        meta_path = out_wav.with_suffix(".timings.json")
        meta_path.write_text(json.dumps(timings, ensure_ascii=False, indent=2), encoding="utf-8")

        return {
            "ok": True,
            "duration": final_dur or raw_dur,
            "engine": used_engine,
            "sentences": timings,
            "kokoro_available": kokoro_ready(),
        }
    finally:
        for p in (raw_wav, tmp_wav):
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list-voices", action="store_true")
    parser.add_argument("--text-file", type=str)
    parser.add_argument("--out", type=str)
    parser.add_argument("--voice", default="lessac")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--scene-type", default="concept")
    parser.add_argument("--pause-scale", type=float, default=1.0)
    args = parser.parse_args()

    try:
        if args.list_voices:
            print(json.dumps(list_voices()))
            return 0
        if not args.text_file or not args.out:
            print(json.dumps({"ok": False, "error": "Missing --text-file or --out"}), file=sys.stderr)
            return 2
        text = Path(args.text_file).read_text(encoding="utf-8").strip()
        result = synthesize(
            text,
            Path(args.out),
            voice_key=args.voice,
            speed=args.speed,
            scene_type=args.scene_type,
            pause_scale=args.pause_scale,
        )
        print(json.dumps(result))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
