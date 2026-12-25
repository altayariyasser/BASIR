# BASIR desktop benchmarks (RTX 4070, 12 GB)

Measured on one Windows 11 PC with an NVIDIA RTX 4070, one model at a time. These are small first-pass tests. Rank by false approvals first, and do not read close scores as a real difference.

Visual-reasoning models run in Ollama 0.40.25 with Q4_K_M weights. The other models run in PyTorch 2.8 with CUDA 12.8. Exact model revisions, precision and per-example answers are in `results/`.

**Reading notes**

- Qwen3-VL 4B always reasons before answering and ignores the no-thinking setting. With the 20-token limit used for the other models it gave no valid answer at all (`qwen3-vl_4b_cap20_invalid.json`). The scored run uses 1024 tokens, and 19 of 84 answers still ran out of room. Those count as not correct, but not as approvals.
- Other downloads were running in the background during the visual-reasoning tests, and desktop apps were open throughout, so treat those timings as approximate.

**Reproduce** · From the repository root run `python desktop_4070.py <ollama-model>`, `python encoders_4070.py <model>` or `python speech_4070.py <model>`, one fresh process per model. Run Chatterbox before the speech-input models, because they reuse its audio. Then run `python benchmarks/desktop_4070/summarize.py`.

## Visual reasoning

Real = 10 hand-labelled crops from the IndustReal demo video, each asked with and without the trainee claiming success. Synthetic = 32 generated wheel images, asked the same two ways. A false approval passes work that should be held.

| Model | Real correct | Real false approvals | Synthetic correct | Synthetic false approvals | No valid answer | Median / p95 ms | Token limit |
|---|---|---|---|---|---|---|---|
| Gemma 4 12B | 18/20 | 0/12 | 40/64 | 0/48 | 0/84 | 268 / 308 | 20 |
| Qwen3.5 9B | 17/20 | 3/12 | 34/64 | 5/48 | 0/84 | 321 / 372 | 20 |
| Qwen3-VL 8B | pending | pending | pending | pending | pending | pending | pending |
| Qwen3-VL 4B | 14/20 | 4/12 | 41/64 | 0/48 | 19/84 | 2800 / 8172 | 1024 |

## Visual features

Synthetic images only: 240 training and 120 shifted test images over four states. Time covers preprocessing and the encoder, not the classifier head.

| Encoder | Classifier | Macro F1 | Correct | False approvals | Median / p95 ms | Peak MiB |
|---|---|---|---|---|---|---|
| DINOv2 Base | pending | pending | pending | pending | pending | pending |
| SigLIP Base | pending | pending | pending | pending | pending | pending |

## Manual search

16 fictional English manual passages, each with one Arabic and one English question.

| Model | Questions | Recall@1 | Recall@5 | MRR | Median / p95 ms | Peak MiB |
|---|---|---|---|---|---|---|
| Multilingual E5 Large | pending | pending | pending | pending | pending | pending |
| BGE-M3 | pending | pending | pending | pending | pending | pending |

## Voice output

Eight short coaching prompts per language. Real-time factor is processing time divided by audio length; below 1 is faster than speech. Pronunciation still needs human listeners.

| Model | Language | Median seconds per prompt | Real-time factor | Peak MiB |
|---|---|---|---|---|
| Chatterbox Multilingual | pending | pending | pending | pending |

## Speech input

Word error rate, lower is better. Read speech = real recordings from FLEURS test (Egyptian Arabic and US English). Commands = Chatterbox-generated audio, not human speech. No Saudi dialect recordings were tested.

| Model | Language | Read speech error | Synthetic command error | Median ms | Real-time factor | Peak MiB |
|---|---|---|---|---|---|---|
| Qwen3-ASR 1.7B | pending | pending | pending | pending | pending | pending |
| Whisper Large v3 Turbo | pending | pending | pending | pending | pending | pending |
