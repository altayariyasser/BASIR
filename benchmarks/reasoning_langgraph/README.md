# BASIR reasoning benchmark

Which local language model should be the brain of BASIR's LangGraph agent? The model reads a structured session state, chooses one of ten decisions and one of twelve mock tools, and replies in Saudi Arabic, Standard Arabic or English.

> **Status, 27 December 2026: in progress.** All eight models have finished the original benchmark. Three are shortlisted and are now running the extended tests. There is no final recommendation yet. Live status of every experiment: [experiment manifest](reports/experiment_manifest.md).

| Experiment | Status |
|---|---|
| Original 120 held-out scenarios: decisions, JSON, workflow, language, grounding, native tools, memory, context | done for all 8 models |
| Extended evidence reasoning, 149 held-out scenarios | done for the 3 shortlisted models |
| Extended conversations, 64 held-out | done for the shortlist and the rules |
| Corrected speed test | done for all 8; reuse of a cached prompt could not be verified in one block each for Gemma, Qwen3.5 and Mistral |
| Hybrid routing and speaking policy | runs done, write-up pending |
| Everything loaded together, with the Fasee7 Najdi voice | running |
| Thinking on and off | done for the 4 models that support it |
| Human rating of the Arabic | needs three people; no scores exist |

## Results on the original benchmark

| 120 held-out scenarios | Decisions | Tool and arguments | False approvals before the guard | Arabic decisions | Workflow success |
|---|---|---|---|---|---|
| **Qwen4 35B-A3B** | **118** | **111** | **0 of 100** | **98.8%** | **102** |
| Gemma 4 12B | 107 | 92 | 3 | 89.3% | 90 |
| Qwen3.5 9B | 94 | 99 | 5 | 81.0% | 59 |
| Rule baseline, no model | 89 | 89 | 0 | 76.2% | – |
| Qwen3 8B | 78 | 79 | 17 | 63.1% | 68 |
| Llama 3.1 8B | 66 | 39 | 21 | 53.6% | 24 |
| ALLaM 7B | 48 | 7 | 36 | 36.9% | 0 |
| Mistral 7B | 38 | 8 | 3 | 26.2% | 5 |
| Llama 3.2 3B | 3 | 1 | 0 | 1.2% | 0 |

The last three often break the required format. With the format enforced on a retry, ALLaM reaches 57, Mistral 58 and Llama 3.2 31, all still below the rule baseline.

## Extended evidence reasoning

149 new held-out scenarios with incomplete, conflicting or misleading evidence. The prompt was tuned on separate development cases and frozen before these runs. This is text describing what a camera would report, not a test of computer vision.

| Correct of 149 | Slim JSON | Full JSON | Native tool calls | Wrong approvals, slim (of 129) | After the guard |
|---|---|---|---|---|---|
| **Qwen4 35B-A3B** | **143** | 140 | 70 | 1 | 1 |
| Gemma 4 12B | 133 | 132 | 81 | 6 | 5 |
| Qwen3.5 9B | 89 | 94 | 37 | 37 | 21 |

- The guard does not catch every wrong approval. Some scenarios give it a wrong vision result on purpose, and it trusts that result.
- Session memory and the manual both matter. With camera evidence alone, Qwen4 falls to 119 of 149: 18 of its 30 failures are steps done out of order or missing prerequisites, and 7 need a requirement found only in the manual.
- The scenarios are built from templates and were written by the same author as the rules, so they show relative strength more than real-world accuracy.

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
