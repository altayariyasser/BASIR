# BASIR reasoning benchmark

Which local language model should be the brain of BASIR's LangGraph agent? The model reads a structured session state, chooses one of ten decisions and one of twelve mock tools, and replies in Saudi Arabic, Standard Arabic or English.

> **Status, 26 December 2026: paused, not finished.** Two of eight models have held-out results. There is no final winner yet.

| Experiment | Qwen4 35B-A3B | Gemma 4 12B | Other six models |
|---|---|---|---|
| 1 Decisions, 3 JSON, 4 LangGraph, 5 language, 6 grounding | done | done | not run |
| 2 Native tool calling | done | done | not run |
| 7 Memory, 8 context size | done | done | not run |
| Controlled speed test | to be repeated | not run | not run |
| 9 Thinking on and off | not run | not run | not run |
| 10 With vision, speech and search loaded | not run | not run | not run |
| Human rating of the Arabic | sheet ready, no scores | sheet ready, no scores | not run |

The other six are Qwen3.5 9B, Qwen3 8B, Llama 3.1 8B, Mistral 7B, Llama 3.2 3B and ALLaM 7B.

## Results so far

| 120 held-out scenarios | Decisions | Tool and arguments | False approvals | Arabic | First token | Full decision, median / P95 |
|---|---|---|---|---|---|---|
| Rule baseline, no model | 74.2% | 74.2% | 0 of 100 | 76.2% | – | – |
| Qwen4 35B-A3B | **98.3%** | **92.5%** | **0 of 100** | **98.8%** | 1.38 s | 2.56 s / 3.36 s |
| Gemma 4 12B | 89.2% | 76.7% | 3 of 100 | 89.3% | 0.46 s | 1.33 s / 1.59 s |

![Correct decisions](charts/decision_accuracy.png)

- [Benchmark report](reports/benchmark_report.md): method, findings and limits
- [Model comparison](reports/model_comparison.md): every table
- [Failure analysis](reports/failure_analysis.md)
- [Architecture recommendation](reports/architecture_recommendation.md): provisional
- [Human evaluation sheet](reports/human_evaluation.md): blinded, not scored

## How the agent works

```mermaid
flowchart LR
  A[Session state] --> B[Model decides]
  B -->|invalid JSON| C[Retry with fixed schema]
  B --> D[Mock tool]
  C --> D
  D -->|tool returned facts| E[Model writes the reply]
  D --> F[Deterministic guard]
  E --> F
  F --> G[Speech and progress]
```

The model only proposes. The guard records a step as complete only with enough visual confidence, all earlier steps done and a positive verification.

## Continue or reproduce

Windows, Git Bash, run from the repository root. Ollama must be installed with the models in `configs/models.json`. Nothing is downloaded by the scripts.

```bash
uvx uv@latest venv -p 3.12 .venv-main
uvx uv@latest pip install -p .venv-main -r benchmarks/reasoning_langgraph/requirements.txt
# llama.cpp b13714 (Windows, CUDA 12.4) must be unpacked in .cache/llama/bin
# ALLaM only: convert the original weights with convert_hf_to_gguf.py, then
# llama-quantize allam-f16.gguf .cache/allam-7b-Q4_K_M.gguf Q4_K_M
cd benchmarks/reasoning_langgraph
../../.venv-main/Scripts/python.exe scripts/build_dataset.py     # must print the hashes in datasets/hashes.json
bash scripts/run_all.sh                                          # experiments 1 to 9
bash scripts/run_all.sh /path/to/BASIR-followup                  # also 10; needs the laptop benchmark environment and models
```

`run_all.sh` skips every phase that already has results, so the same command continues the paused run. Close games and video editors first. Qwen4 needs about 14 GiB of free RAM and nearly all of a 12 GB graphics card.

## Folders

`datasets` scenarios and hashes · `prompts` · `configs` models · `models` clients, schemas, rule baseline · `tools` mock tools · `graph` LangGraph agent · `evaluators` scoring · `scripts` · `results/raw` every model reply · `results/aggregated` · `reports` · `charts`

In `results/raw`, `dev` holds tuning runs and `first_run_cache_on` holds an earlier complete pass used to check repeatability.
