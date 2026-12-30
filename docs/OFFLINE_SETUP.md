# Offline Setup Guide

EduMotion AI runs completely offline **after** completing these one-time local setup steps. No cloud APIs, online TTS, stock APIs, or remote font/CSS CDNs are used at runtime.

## 1. System Tools

1. **Python 3.12** with virtual environment `.venv`:
   ```powershell
   python -m venv D:\AI\AdaptiveLearningDemo\.venv
   D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install -r D:\AI\AdaptiveLearningDemo\requirements.txt
   D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install piper-tts numpy pydantic httpx anyio
   ```
2. **FFmpeg & FFprobe** (9.x or newer) installed and available on `PATH`.
3. **Node.js & npm** (for building/running the Vite frontend):
   ```powershell
   Set-Location D:\AI\AdaptiveLearningDemo\edumotion\frontend
   npm install
   npm run build
   ```

## 2. Local LLM (Ollama)

Install Ollama for Windows and pull the local model once while online:

```powershell
ollama pull gemma4:e2b-it-qat
```

Verify locally:
```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

## 3. Offline Neural Voice Models (Kokoro ONNX + Piper ONNX)

### Kokoro ONNX (preferred expressive neural voices)
Install `kokoro-onnx` (already uses existing `onnxruntime`, no PyTorch required):
```powershell
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install kokoro-onnx uharfbuzz
```
Place these files in `D:\AI\AdaptiveLearningDemo\edumotion\models\kokoro\` (ignored by Git):
- `kokoro-v1.0.onnx` (~310 MB)
- `voices-v1.0.bin` (~27 MB)

Source: `https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0`

### Piper ONNX (fast offline fallback)
Download both voice files into `D:\AI\AdaptiveLearningDemo\edumotion\models\voices\`:

- `en_US-lessac-medium.onnx` + `en_US-lessac-medium.onnx.json` (*Warm teacher*, ~63 MB)
- `en_US-ryan-medium.onnx` + `en_US-ryan-medium.onnx.json` (*Calm documentary narrator*, ~63 MB)

Source repository: `https://huggingface.co/rhasspy/piper-voices` (`en/en_US/lessac/medium` and `en/en_US/ryan/medium`).

Verify locally without internet:
```powershell
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe D:\AI\AdaptiveLearningDemo\edumotion\backend\tts_worker.py --list-voices
```

Windows SAPI5 voices (`pyttsx3`: David/Zira) remain available automatically as an offline fallback.

### Optional second local LLM (`qwen3.5:4b`)
```powershell
ollama pull qwen3.5:4b
```

### Indic text shaping & offline Piper voices (Hindi & Gujarati)
Uses Windows' built-in `C:\Windows\Fonts\Nirmala.ttc` with `uharfbuzz.RasterDraw` glyph shaping (verified proper Devanagari & Gujarati conjuncts). Both languages remain honestly labelled `pending native speaker review`.
- **Hindi (`hi_priyamvada`):** `hi_IN-priyamvada-medium.onnx` (~63.5 MB, **CC BY-NC-SA 4.0**, AI4Bharat IndicNLP corpus) from `rhasspy/piper-voices`.
- **Gujarati (`gu_google`):** `gu_IN-google-medium.onnx` (~76.8 MB, **CC BY-SA 4.0**, OpenSLR-78, 35 speakers) from `rhasspy/piper-voices`. (Note: Kokoro does not include Gujarati; Piper handles both Hindi and Gujarati offline.)

### Optional Manim (MIT licence)
```powershell
D:\AI\AdaptiveLearningDemo\.venv\Scripts\python.exe -m pip install manim
```
Verified working on Windows 11 with Python 3.12 (`manim 0.22.1`, MIT) for safe data-only math/physics templates (`quadratic_graph`, `sine_wave`, `vector_addition`). Falls back automatically to Pillow if uninstalled.

## 4. Verify Offline Readiness

Start EduMotion AI, open **Settings → Local diagnostics**, and confirm:
- **Ollama service:** check (`http://localhost:11434/api/chat`)
- **Model (`gemma4:e2b-it-qat`):** check
- **FFmpeg & FFprobe:** check
- **Local TTS engine:** check (`Piper Neural (offline) + SAPI5 fallback`)
- **Offline readiness:** check
