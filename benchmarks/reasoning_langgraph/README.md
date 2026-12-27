# BASIR reasoning benchmark

Which local language model should be the brain of BASIR's LangGraph agent? The model reads a structured session state, chooses one of ten decisions and one of twelve mock tools, and replies in Saudi Arabic, Standard Arabic or English.

> **Status, 27 December 2026: complete except for two items.** Qwen4 has not been tested with vision, speech and search loaded beside it, and nobody has rated the Arabic yet. Start with the [final recommendation](reports/final_recommendation.md).

**In short:** Qwen4 35B-A3B reasons best, and Gemma 4 12B is close and about twice as fast. Letting rules handle routine events and calling the model only when needed works better than calling it every time. A live Fasee7 voice does not fit on a 12 GB card beside these models without long delays.

| Experiment | Status |
|---|---|
| Original 120 held-out scenarios: decisions, JSON, workflow, language, grounding, native tools, memory, context | done for all 8 models |
| Extended evidence reasoning, 149 held-out scenarios | done for the 3 shortlisted models |
| Extended conversations, 64 held-out | done for the shortlist and the rules |
| Corrected speed test | done for all 8; reuse of a cached prompt could not be verified in one block each for Gemma, Qwen3.5 and Mistral |
| Hybrid routing and speaking policy | done |
| Everything loaded together, with the Fasee7 Najdi voice | done for Gemma 4 12B and Qwen3.5 9B; not run for Qwen4 |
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

<!--T:evidence_formats-->

| Model | Slim JSON | 95% interval | Full JSON | Native tool calls | Wrong approvals, slim | After the guard | Correct step refused | Median decision |
|---|---|---|---|---|---|---|---|---|
| Qwen4 35B-A3B | 143/149 | 92–98% | 140/149 | 70/149 | 1/129 | 1/129 | 0/20 | 1.88 s |
| Gemma 4 12B | 133/149 | 83–93% | 132/149 | 81/149 | 6/129 | 5/129 | 1/20 | 1.05 s |
| Qwen3.5 9B | 89/149 | 52–67% | 94/149 | 37/149 | 37/129 | 21/129 | 0/20 | 1.29 s |

<!--/T-->

- The guard does not catch every wrong approval. Some scenarios give it a wrong vision result on purpose, and it trusts that result.
- Session memory and the manual both matter. With camera evidence alone, Qwen4 falls to 119 of 149: 18 of its 30 failures are steps done out of order or missing prerequisites, and 7 need a requirement found only in the manual.
- The scenarios are built from templates and were written by the same author as the rules, so they show relative strength more than real-world accuracy.

## Conversations

64 held-out conversations, 302 turns.

<!--T:conversations-->

| Setup | Conversations fully right | 95% interval | Turns right | Wrong approvals before / after guard | Correction recognised | Model calls | Mean time per turn |
|---|---|---|---|---|---|---|---|
| Rules only, no model | 38/64 | 47–70% | 264/302 | 2/222 / 2/222 | 30/32 | 0 | 0.00 s |
| Qwen4 35B-A3B, model on every turn | 51/64 | 68–88% | 284/302 | 1/222 / 0/222 | 29/32 | 302 | 1.47 s |
| Qwen4 35B-A3B, rules first, model when needed | 58/64 | 81–96% | 294/302 | 2/222 / 2/222 | 31/32 | 39 | 0.21 s |
| Gemma 4 12B, model on every turn | 49/64 | 65–85% | 275/302 | 3/222 / 0/222 | 24/32 | 302 | 0.93 s |
| Gemma 4 12B, rules first, model when needed | 57/64 | 79–95% | 294/302 | 5/222 / 2/222 | 31/32 | 39 | 0.13 s |
| Qwen3.5 9B, model on every turn | 11/64 | 10–28% | 184/302 | 11/222 / 0/222 | 4/32 | 302 | 1.17 s |
| Qwen3.5 9B, rules first, model when needed | 52/64 | 70–89% | 289/302 | 2/222 / 2/222 | 30/32 | 39 | 0.16 s |

<!--/T-->

The two wrong approvals with rules first come from the rules, which trusted a deliberately wrong vision result.

## Speed

<!--T:speed-->

| Model | First token, new prompt | Full decision, new prompt (P95) | First token, cached instructions | Full decision, cached (P95) | First token, growing conversation | LangGraph turn (P95) | Reply tokens/s | Load from disk | Load, files in memory |
|---|---|---|---|---|---|---|---|---|---|
| Qwen4 35B-A3B | 1.51 s | 2.80 s (3.39 s) | 0.44 s | 1.97 s (2.40 s) | 0.48 s | 3.35 s (4.78 s) | 57 | 13.7 s | – |
| Gemma 4 12B | 0.50 s | 1.37 s (1.84 s) | not verified (10% reused) | not verified (10% reused) | 0.31 s | 1.75 s (1.96 s) | 133 | 7.3 s | 3.5 s |
| Qwen3.5 9B | 0.31 s | 1.41 s (1.52 s) | not verified (6% reused) | not verified (6% reused) | 0.15 s | 1.76 s (1.84 s) | 80 | 5.8 s | 2.3 s |
| Qwen3 8B | 0.25 s | 1.40 s (1.92 s) | 0.08 s | 1.23 s (1.71 s) | 0.11 s | 1.72 s (2.02 s) | 84 | 4.8 s | 2.1 s |
| Llama 3.1 8B | 0.24 s | 0.99 s (1.22 s) | 0.08 s | 0.90 s (1.05 s) | 0.09 s | 1.17 s (1.40 s) | 90 | 5.2 s | 1.8 s |
| Mistral 7B | 0.30 s | 1.24 s (1.90 s) | 0.12 s | 1.05 s (1.70 s) | not verified (35% reused) | 1.84 s (2.40 s) | 96 | 4.5 s | 1.6 s |
| Llama 3.2 3B | 0.13 s | 0.48 s (0.55 s) | 0.05 s | 0.40 s (0.50 s) | 0.05 s | 0.76 s (0.88 s) | 183 | 3.0 s | 1.6 s |
| ALLaM 7B | 0.27 s | 0.88 s (1.32 s) | 0.08 s | 0.69 s (1.10 s) | 0.09 s | 0.78 s (1.20 s) | 89 | 2.7 s | 1.8 s |

<!--/T-->

## Everything loaded together

<!--T:combined-->

| Setup | Right | Model calls of 48 | Mistake to first audio | Question to first audio | Question to gap-free audio | Model decision | Tokens/s | Camera fps (longest gap) | Lowest free graphics memory / RAM, GiB |
|---|---|---|---|---|---|---|---|---|---|
| A. Qwen4 with live Fasee7 | not run | – | – | – | – | – | – | – | – |
| A. Qwen4, Fasee7 phrases prepared in advance | not run | – | – | – | – | – | – | – | – |
| A. Qwen4, prepared phrases, ASR on the processor | not run | – | – | – | – | – | – | – | – |
| B. Gemma 4 12B with live Fasee7 | 40/48 | 48 | 10.03 s | 10.46 s | 11.94 s | 8.85 s | 15 | 14.4 (1.9 s) | 0.1 / 2.5 |
| B. Gemma 4 12B, prepared phrases | 40/48 | 48 | 1.07 s | 1.49 s * | – | 1.04 s | 123 | 15.0 (0.1 s) | 0.3 / 19.8 |
| C. Qwen3.5 9B with live Fasee7 | 34/48 | 48 | 4.06 s | 4.35 s | 5.86 s | 3.05 s | 68 | 13.9 (1.2 s) | 0.1 / 6.9 |
| C. Qwen3.5 9B, prepared phrases | 34/48 | 48 | 1.40 s | 1.80 s * | – | 1.35 s | 76 | 15.0 (0.1 s) | 2.6 / 20.6 |
| D. Rules first, Qwen4 when needed, prepared phrases | not run | – | – | – | – | – | – | – | – |
| D. Rules first, Gemma 4 12B when needed, prepared phrases | 44/48 | 22 | 0.001 s | 1.57 s * | – | 1.10 s | 122 | 15.0 (0.1 s) | 0.3 / 19.8 |
| D. Rules first, Gemma 4 12B when needed, live Fasee7, ASR on the processor | 44/48 | 22 | 0.002 s | 5.62 s | 6.87 s | 4.17 s | 43 | 14.5 (0.7 s) | 0.1 / 5.2 |
| D. Rules first, Qwen3.5 9B when needed, live Fasee7 | 42/48 | 22 | 0.002 s | 4.85 s | 6.64 s | 3.42 s | 70 | 13.9 (1.4 s) | 0.1 / 5.5 |
| D. Rules first, Qwen3.5 9B when needed, live Fasee7, ASR on the processor | 42/48 | 22 | 0.002 s | 3.22 s | 4.39 s | 1.70 s | 76 | 14.4 (0.7 s) | 0.0 / 8.4 |

<!--/T-->

\* The new answer was not spoken, because only fixed sentences are prepared. Camera frames and step checks are simulated, and the trainee's voice is synthetic.

## Recommended configuration

- Rules first, one language model, short JSON output, no native tool calls, and speech decided by timing rules.
- **Tested in full:** Gemma 4 12B with Fasee7 phrases prepared in advance. It leaves only 0.3 GiB of graphics memory free.
- **Best reasoning:** Qwen4 35B-A3B, if the missing combined test shows that it fits.
- The model should also confirm every approval. This change is proposed but not tested.

## Reports

- [Final recommendation](reports/final_recommendation.md)
- [Benchmark report](reports/benchmark_report.md): findings and method
- [Model comparison](reports/model_comparison.md): every table of the original benchmark
- [Combined system](reports/combined_system_report.md) · [Qwen4 settings](reports/optimization_report.md) · [Architecture](reports/architecture_recommendation.md)
- [Failure analysis](reports/failure_analysis.md) · [Remaining limitations](reports/remaining_limitations.md)
- [Human evaluation](reports/human_evaluation.md): not scored yet
- [Experiment manifest](reports/experiment_manifest.md): status of every run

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
bash scripts/run_all.sh                                          # original benchmark, experiments 1 to 9
PY=../../.venv-main/Scripts/python.exe; M=gemma4-12b             # any key in configs/models.json
$PY scripts/run_extended.py $M evidence:{A,B,C,D,E}:slim evidence:E:json evidence:E:native
$PY scripts/run_extended.py $M multiturn:{scripted,closed,hybrid}:slim multiturn:scripted:json
$PY scripts/run_extended.py $M evidence:E:slim:nothink_sub evidence:E:slim:think
$PY scripts/perf_controlled.py $M                                # corrected speed test
$PY scripts/run_tts_alone.py /path/to/BASIR-followup             # needs the speech environment and models
$PY scripts/run_combined_v2.py /path/to/BASIR-followup D_gemma_phrases   # any profile in configs/profiles.json
$PY scripts/audit.py; $PY scripts/make_report.py; $PY scripts/make_final_report.py
```

`run_all.sh` and `run_extended.py` skip finished work, so the same command continues a stopped run. The speed and combined tests replace their own result file. Close other heavy programs first. Qwen4 needs about 14 GiB of free RAM and nearly all of a 12 GB graphics card.

## Folders

`datasets` scenarios and hashes · `prompts` · `configs` models · `models` clients, schemas, rule baseline · `tools` mock tools · `graph` LangGraph agent · `evaluators` scoring · `scripts` · `results/raw` every model reply · `results/aggregated` · `reports` · `charts`

In `results/raw`, `dev` holds tuning runs and `first_run_cache_on` holds an earlier complete pass used to check repeatability.
