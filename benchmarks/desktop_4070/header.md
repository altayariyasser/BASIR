# BASIR desktop benchmarks (RTX 4070, 12 GB)

Measured on one Windows 11 PC with an NVIDIA RTX 4070, one model at a time. These are small first-pass tests. Rank by false approvals first, and do not read close scores as a real difference.

Visual-reasoning models run in Ollama 0.40.25 with Q4_K_M weights. The other models run in PyTorch 2.8 with CUDA 12.8. Exact model revisions, precision and per-example answers are in `results/`.

**Early picks on this evidence**

| Job | Pick | Why |
|---|---|---|
| Visual reasoning | Gemma 4 12B | No false approvals on real or synthetic images, and about 0.3 s per answer. Weak at noticing blocked views: it never answered "unclear" on the synthetic set. |
| Visual features | DINOv2 Base with a linear classifier | 1 false approval in 90 against 2 for SigLIP, with less memory. Synthetic images only, so confirm on your own kit. |
| Speech input | Qwen3-ASR 1.7B for accuracy, Whisper Turbo for speed and memory | Qwen makes fewer errors on real speech in both languages. Whisper is about 5 times faster and uses about a third of the memory. |
| Manual search | No clear winner | BGE-M3 put the right passage first for 24 of 32 questions, E5 Large for 23. |
| Voice output | Not decided | Chatterbox is the only voice tested here and needs human listeners. |

**Reading notes**

- The Qwen3-VL 4B and 8B builds always reason before answering and ignore the no-thinking setting. With the 20-token limit used for the other models neither gave a single valid answer (`*_cap20_invalid.json`). The scored runs use 1024 tokens, and some answers still ran out of room. Those count as not correct, but not as approvals.
- Other downloads were running in the background during the Gemma, Qwen3.5 and Qwen3-VL 4B tests, and desktop apps were open throughout, so treat those timings as approximate.

- Chatterbox stretched one short English prompt ("Check the front wheel again.") into 20.8 s of audio. Qwen3-ASR scored 18 word errors on that clip alone. Without it, the English command error is 19.0% for Qwen3-ASR and 28.6% for Whisper. Both recognizers also stumbled on several of the same clips, so the command scores partly measure Chatterbox. Use the read-speech scores to compare recognizers.

**Reproduce** · From the repository root run `python desktop_4070.py <ollama-model>`, `python encoders_4070.py <model>` or `python speech_4070.py <model>`, one fresh process per model. Run Chatterbox before the speech-input models, because they reuse its audio. Then run `python benchmarks/desktop_4070/summarize.py`.
