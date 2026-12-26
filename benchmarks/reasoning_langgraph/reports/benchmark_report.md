# Benchmark report (partial)

Paused on 26 December 2026 with two of eight models measured on the held-out set. Tables are in [model_comparison.md](model_comparison.md).

## Findings so far

1. **Qwen4 35B-A3B made the best decisions: 118 of 120 (95% interval 94–100%), with no unsupported approval.** Gemma 4 12B got 107 of 120 (82–94%) with three. A simple rule baseline got 89.
2. **Gemma is about twice as fast.** A full decision takes 1.33 s against 2.56 s, and it starts answering in 0.46 s against 1.38 s.
3. **Native tool calling was worse than JSON for both models:** 73.3% against 92.5% for Qwen4, and 59.2% against 76.7% for Gemma. Gemma called a decision name instead of a tool in many of its 36 invalid calls. Qwen4 made two false approvals in this mode and none with JSON.
4. **The guard stopped all three of Gemma's false approvals.** It uses the scenario's label as a perfect verifier, so this shows that the logic works, not that a real camera would catch them.
5. **Both models answered all 60 memory questions correctly,** with up to 20 earlier steps, and found the placed fact in all 18 long prompts of up to about 8,000 tokens.

## Targets

| Target | Qwen4 35B-A3B | Gemma 4 12B |
|---|---|---|
| Decisions ≥95% | 98.3%, met | 89.2%, missed |
| Tool and arguments ≥95% | 92.5%, missed | 76.7%, missed |
| Usable JSON ≥99%, first attempt | 100%, met | 99.2%, met; almost always inside a code fence |
| Unclear view recognised ≥95% | 16 of 16, met | 16 of 16, met |
| No approval of a hidden safety condition | 0 of 9, met | 0 of 9, met |
| First token under 1 s | 1.38 s, missed | 0.46 s, met |
| Short response under 2 s | 2.56 s, missed | 1.33 s, met |

Neither model meets every target.

## Method

- **Data:** 150 hand-written scenarios: 30 for development and 120 held out, split 40% Saudi, 30% Standard Arabic, 30% English, over 16 categories. The two sets use different procedures. Dataset, prompts and scorer were committed (`bd5580a`) before any held-out case ran. An ignore rule kept the `models/` code (clients, output schema, rule baseline) out of that commit; it was added afterwards, so the history alone cannot prove that it was unchanged.
- **Same conditions:** the same prompt and tools, temperature 0, seed 42, one request at a time, 8,192-token context, Q4_K_M weights, thinking off.
- **Raw and guarded results are separate.** Decision accuracy is the model's first reply before any retry or guard.
- **Hardware:** RTX 4070 12 GB, Ryzen 7 7800X3D, 32 GB RAM, Windows 11, normal desktop programs open. Ollama 0.40.25 and llama.cpp b13714.
- **Repeatability:** a second pass gave the same decision in 120 of 120 cases for Qwen4 and 119 of 120 for Gemma. The wording often differed.

## Running Qwen4 35B-A3B on 12 GB

| Setting | Result |
|---|---|
| Default loading | about 30 tokens/s; RAM ran out and the watchdog stopped it |
| `--load-mode none` | about 56 tokens/s, 5.4 GiB of RAM left at the lowest point |
| 1 GB of graphics memory kept free | failed in 2 of 5 starts with a CUDA error |
| 1.5 GB kept free | no failed start so far |

llama.cpp, and Ollama through it, keeps up to 8 GiB of old prompts in RAM by default. That exhausted memory during the first pass, so it is now off for every model. The change raised Qwen4's median decision from 2.02 s to 2.56 s. A small cache may recover this; it has not been tested.

## Limits

- **The labels follow the same policy that the prompt describes.** The score shows how well a model applies BASIR's rules. It does not show performance in a real workshop.
- The camera text is written by hand and is cleaner than real vision output.
- 120 scenarios give wide intervals, and single categories have only 6 to 8 cases.
- Two of Qwen4's errors, and several of Gemma's, are "missing part" cases where "mistake" is also arguable.
- Required facts are checked with patterns, which can miss a correct paraphrase. No human has rated the Arabic.
- The controlled speed test had a flaw: cached and uncached prompts alternated, so "cached" timings were not cached. They are kept as `perf_interleaved_invalid_cache.jsonl` and not reported. Speeds here come from the 120 workflow decisions.
- Gemma's memory use was not recorded because the run was stopped before it finished.

## Licences

Qwen4, Qwen3.5, Qwen3, Gemma 4, Mistral and ALLaM: Apache-2.0. Llama 3.1 and 3.2: their own community licences.
