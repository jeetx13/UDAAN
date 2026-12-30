# Model Benchmark Report (Phase 2)

- **Topics tested:** 30 across age groups `4–7`, `8–10`, `11–15`, `16+`
- **Hardware:** NVIDIA RTX 4050 Laptop GPU (6 GB VRAM), 15.6 GB RAM, local Ollama
- **Selected default model:** `qwen3.5:4b`

| Model | Valid JSON | Math/Prob Errors | Motif Leaks | Raw `$` Leaks | Age Fit | Avg Time | Total Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 30/30 (100.0%) | 0 | 0 | 0 | 28/30 (93.3%) | 43.64s | 1309.3s |
| `gemma4:e2b-it-qat` | 30/30 (100.0%) | 1 | 0 | 0 | 27/30 (90.0%) | 26.82s | 804.6s |

## Scoring & Selection Note
Ranking prioritises factual/mathematical accuracy and valid structured JSON over raw speed.
Automatic checks cover JSON validity, deterministic arithmetic/probability errors, raw LaTeX leaks, motif gating leaks, and words-per-scene age fit. Scientific nuance beyond deterministic math still requires human review.
