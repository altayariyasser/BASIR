# BASIR desktop benchmarks (RTX 4070, 12 GB)

Measured on one Windows 11 PC with an NVIDIA RTX 4070, one model at a time. These are small first-pass tests. Rank by false approvals first, and do not read close scores as a real difference.

Visual-reasoning models run in Ollama 0.40.25 with Q4_K_M weights. The other models run in PyTorch 2.8 with CUDA 12.8. Exact model revisions, precision and per-example answers are in `results/`.

**Reading notes**

- The Qwen3-VL 4B and 8B builds always reason before answering and ignore the no-thinking setting. With the 20-token limit used for the other models neither gave a single valid answer (`*_cap20_invalid.json`). The scored runs use 1024 tokens, and some answers still ran out of room. Those count as not correct, but not as approvals.
- Other downloads were running in the background during the Gemma, Qwen3.5 and Qwen3-VL 4B tests, and desktop apps were open throughout, so treat those timings as approximate.

**Reproduce** · From the repository root run `python desktop_4070.py <ollama-model>`, `python encoders_4070.py <model>` or `python speech_4070.py <model>`, one fresh process per model. Run Chatterbox before the speech-input models, because they reuse its audio. Then run `python benchmarks/desktop_4070/summarize.py`.
