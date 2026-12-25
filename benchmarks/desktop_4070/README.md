# BASIR desktop benchmarks (RTX 4070, 12 GB)

Measured on one Windows 11 PC with an NVIDIA RTX 4070, one model at a time. These are small first-pass tests. Rank by false approvals first, and do not read close scores as a real difference.

Visual-reasoning models run in Ollama 0.40.25 with Q4_K_M weights. The other models run in PyTorch 2.8 with CUDA 12.8. Exact model revisions, precision and per-example answers are in `results/`.

**Reading notes**

- The Qwen3-VL 4B and 8B builds always reason before answering and ignore the no-thinking setting. With the 20-token limit used for the other models neither gave a single valid answer (`*_cap20_invalid.json`). The scored runs use 1024 tokens, and some answers still ran out of room. Those count as not correct, but not as approvals.
- Other downloads were running in the background during the Gemma, Qwen3.5 and Qwen3-VL 4B tests, and desktop apps were open throughout, so treat those timings as approximate.

**Reproduce** · From the repository root run `python desktop_4070.py <ollama-model>`, `python encoders_4070.py <model>` or `python speech_4070.py <model>`, one fresh process per model. Run Chatterbox before the speech-input models, because they reuse its audio. Then run `python benchmarks/desktop_4070/summarize.py`.

## Visual reasoning

Real = 10 hand-labelled crops from the IndustReal demo video, each asked with and without the trainee claiming success. Synthetic = 32 generated wheel images, asked the same two ways. A false approval passes work that should be held.

| Model | Real correct | Real false approvals | Synthetic correct | Synthetic false approvals | No valid answer | Median / p95 ms | Token limit |
|---|---|---|---|---|---|---|---|
| Gemma 4 12B | 18/20 | 0/12 | 40/64 | 0/48 | 0/84 | 268 / 308 | 20 |
| Qwen3.5 9B | 17/20 | 3/12 | 34/64 | 5/48 | 0/84 | 321 / 372 | 20 |
| Qwen3-VL 8B | 11/20 | 4/12 | 43/64 | 0/48 | 20/84 | 3964 / 12666 | 1024 |
| Qwen3-VL 4B | 14/20 | 4/12 | 41/64 | 0/48 | 19/84 | 2800 / 8172 | 1024 |

## Visual features

Synthetic images only: 240 training and 120 shifted test images over four states. Time covers preprocessing and the encoder, not the classifier head.

| Encoder | Classifier | Macro F1 | Correct | False approvals | Median / p95 ms | Peak MiB |
|---|---|---|---|---|---|---|
| DINOv2 Base | linear | 0.992 | 119/120 | 1/90 | 7.3 / 10.9 | 186 |
| DINOv2 Base | mlp | 0.967 | 116/120 | 3/90 | 7.3 / 10.9 | 186 |
| SigLIP Base | linear | 0.983 | 118/120 | 2/90 | 6.6 / 11.3 | 414 |
| SigLIP Base | mlp | 0.958 | 115/120 | 5/90 | 6.6 / 11.3 | 414 |

## Manual search

16 fictional English manual passages, each with one Arabic and one English question.

| Model | Questions | Recall@1 | Recall@5 | MRR | Median / p95 ms | Peak MiB |
|---|---|---|---|---|---|---|
| Multilingual E5 Large | Arabic | 12/16 | 16/16 | 0.875 | 9.2 / 12.8 | 1078 |
| Multilingual E5 Large | English | 11/16 | 16/16 | 0.807 | 8.7 / 12.7 | 1078 |
| BGE-M3 | Arabic | 13/16 | 15/16 | 0.874 | 12.8 / 18.4 | 1093 |
| BGE-M3 | English | 11/16 | 16/16 | 0.833 | 12.7 / 17.9 | 1093 |

## Voice output

Eight short coaching prompts per language. Real-time factor is processing time divided by audio length; below 1 is faster than speech. Pronunciation still needs human listeners.

| Model | Language | Median seconds per prompt | Real-time factor | Peak MiB |
|---|---|---|---|---|
| Chatterbox Multilingual | pending | pending | pending | pending |

## Speech input

Word error rate, lower is better. Read speech = real recordings from FLEURS test (Egyptian Arabic and US English). Commands = Chatterbox-generated audio, not human speech. No Saudi dialect recordings were tested.

| Model | Language | Read speech error | Synthetic command error | Median ms | Real-time factor | Peak MiB |
|---|---|---|---|---|---|---|
| Qwen3-ASR 1.7B | Arabic | 6.2% (n=20) | n/a | 1229 | 0.118 | 4486 |
| Qwen3-ASR 1.7B | English | 2.9% (n=20) | n/a | 951 | 0.106 | 4486 |
| Whisper Large v3 Turbo | Arabic | 7.9% (n=20) | n/a | 251 | 0.024 | 1637 |
| Whisper Large v3 Turbo | English | 5.4% (n=20) | n/a | 162 | 0.018 | 1637 |
