# Offline Setup Guide

EduMotion AI (UDAAN) runs completely offline **after** completing these one-time local setup steps. No cloud APIs, online TTS, stock APIs, or remote font/CSS CDNs are used at runtime.

## 1. System Tools

1. **Python 3.12** with a virtual environment `.venv`:
   ```powershell
   python -m venv D:\AI\AdaptiveLearningDemo\.venv
   D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install -r D:\AI\AdaptiveLearningDemo\requirements.txt
   ```
   All runtime dependencies are pinned in [`requirements.txt`](../requirements.txt) (verified in a clean temporary Python 3.12 virtual environment on Windows 11).
2. **FFmpeg & FFprobe** (9.x or newer) installed and available on `PATH`.
3. **Node.js & npm** (for building/running the Vite frontend):
   ```powershell
   Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
   npm install
   npm run build
   ```

### Runtime Python Package Licences (verify before redistribution)

| Package | Version | Licence (per package metadata) | Notes |
|---|---|---|---|
| `pillow` | `13.0.0` | MIT-CMU | Procedural scene renderer |
| `numpy` | `2.6.0` | BSD-3-Clause AND 0BSD AND MIT AND CC0-1.0 | Audio/raster array helpers |
| `uharfbuzz` | `0.57.0` | Apache-2.0 | Hindi & Gujarati HarfBuzz shaping |
| `ollama` | `0.6.5` | MIT | Optional client for local Ollama scripts |
| `httpx` | `0.29.0` | BSD-3-Clause | Transitive client for `ollama` |
| `pydantic` | `2.14.4` | MIT | Transitive schema lib for `ollama` |
| `kokoro-onnx` | `0.7.0` | *Not declared in wheel metadata* (check upstream repo) | Primary offline neural TTS wrapper |
| `onnxruntime` | `1.32.0` | MIT | CPU/ONNX inference for Kokoro & Piper |
| `espeakng-loader` | `0.2.4` | *Not declared in wheel metadata* (bundles `espeak-ng`, check upstream) | Phoneme backend for `kokoro-onnx` |
| `phonemizer` | `3.6.0` | GPL-3.0-or-later | G2P dependency for `kokoro-onnx` |
| `piper-tts` | `1.9.3` | GPL-3.0-or-later | Offline fallback TTS + Hindi/Gujarati |
| `pathvalidate` | `3.3.1` | MIT (transitive for `piper-tts`) | Filename helper |
| `pyttsx3` | `2.99` | MPL-2.0 | Offline Windows SAPI5 fallback |
| `manim` *(optional)* | `0.22.1` | MIT | Data-only math/physics templates |

> **Important:** `piper-tts` and `phonemizer` are **GPL-3.0-or-later**. If distributing EduMotion binaries outside personal/student research use, review GPL obligations carefully.

## 2. Local LLM Models (Ollama)

Install Ollama for Windows and pull models once while online:

```powershell
ollama pull qwen3.5:4b          # Default (higher accuracy in 30-topic benchmark)
ollama pull gemma4:e2b-it-qat   # Optional faster alternative
```

| Model tag | Purpose | Source & licence |
|---|---|---|
| `qwen3.5:4b` | Default local lesson planner & reviewer | Ollama library (`https://ollama.com/library/qwen3.5`) — check model card licence (Apache-2.0 / Qwen terms on upstream card) |
| `gemma4:e2b-it-qat` | Optional local alternative | Ollama library (`https://ollama.com/library/gemma4`) — subject to Google Gemma Terms of Use; review before redistribution |

Verify locally:
```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

## 3. Offline Neural Voice Models (Ignored by Git — Never Committed)

### Kokoro ONNX v1.0 (preferred English neural voices)
Place in `D:\AI\AdaptiveLearningDemo\edumotion\models\kokoro\`:

| File | Exact size (bytes) | Download source | Licence |
|---|---:|---|---|
| `kokoro-v1.0.onnx` | `325,532,387` | `https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0` | Check Kokoro-82M upstream model card (Apache-2.0) |
| `voices-v1.0.bin` | `28,214,398` | `https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0` | Check Kokoro-82M upstream model card |

### Piper ONNX Voices (English fallback + Hindi & Gujarati)
Place both `.onnx` and `.onnx.json` files in `D:\AI\AdaptiveLearningDemo\edumotion\models\voices\`.
All four are sourced from `https://huggingface.co/rhasspy/piper-voices`:

| Voice key | Files | Exact `.onnx` size (bytes) | Source path in `rhasspy/piper-voices` | Dataset / Licence |
|---|---|---:|---|---|
| `lessac` | `en_US-lessac-medium.onnx` + `.json` | `63,201,294` | `en/en_US/lessac/medium/` | Lessac dataset — check `MODEL_CARD` in `rhasspy/piper-voices` before commercial use |
| `ryan` | `en_US-ryan-medium.onnx` + `.json` | `63,221,984` | `en/en_US/ryan/medium/` | Ryan dataset — check `MODEL_CARD` in `rhasspy/piper-voices` before commercial use |
| `hi_priyamvada` | `hi_IN-priyamvada-medium.onnx` + `.json` | `63,516,050` | `hi/hi_IN/priyamvada/medium/` | AI4Bharat IndicNLP corpus — **CC BY-NC-SA 4.0 (non-commercial only)** |
| `gu_google` | `gu_IN-google-medium.onnx` + `.json` | `76,821,427` | `gu/gu_IN/google/medium/` | OpenSLR-78 (35 speakers) — **CC BY-SA 4.0** |

> Note: Kokoro does **not** include Gujarati. Piper handles both Hindi and Gujarati offline, and both languages remain honestly labelled `pending native speaker review`.

Windows SAPI5 voices (`pyttsx3`: David / Zira) remain available automatically as an offline fallback.

Verify locally without internet:
```powershell
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\tts_worker.py --list-voices
```

## 4. Indic Text Shaping (Hindi & Gujarati)

Uses Windows' built-in `C:\Windows\Fonts\Nirmala.ttc` with `uharfbuzz.RasterDraw` glyph shaping (verified proper Devanagari & Gujarati conjuncts on Windows 11).

## 5. Optional Manim Animations

```powershell
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install manim==0.22.1
```
Verified on Windows 11 + Python 3.12 (`manim 0.22.1`, **MIT**). Safe data-only templates (`quadratic_graph`, `sine_wave`, `vector_addition`) never execute model-written Python; if Manim is not installed, the Pillow procedural renderer handles every scene automatically.

## 6. Teacher PIN (Local Library Approval Protection)

Approving or editing reviewed library lessons requires a locally set teacher PIN. Only a salted PBKDF2-HMAC-SHA256 hash is stored locally in `generated/teacher_pin.json` (gitignored — never committed). Five consecutive failed attempts trigger a 5-minute lockout (`HTTP 429`).

## 7. Verify Offline Readiness

Start EduMotion AI, open **Settings → Local diagnostics**, and confirm:
- **Ollama service:** online (`http://localhost:11434/api/chat`)
- **Model (`qwen3.5:4b`):** available
- **FFmpeg & FFprobe:** OK
- **Local TTS engine:** OK (`Kokoro Neural + Piper + SAPI5 fallback`)
- **Offline readiness:** OK
