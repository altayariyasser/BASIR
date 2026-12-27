# BASIR · بصير

> **Vision benchmark on 250 real recordings, 27 December 2026:** [results and recommendation](../benchmarks/vision_indego/README.md). Action recognition works in part. Detecting mistakes from video does not work yet.

**A bilingual voice coach for hands-on assembly.** A trainee works with both hands while BASIR watches through a camera, listens in Arabic or English, explains known mistakes and checks the fix before moving on.

A trainee can ask “خلصت؟” (“am I done?”), but saying so never completes a step. Only clear, consistent visual evidence does.

> **Project stage:** research and model selection. The RTX 4070 benchmarks are complete. The coaching app is designed but not built yet, so the diagrams below show the planned system.

[Architecture](#architecture) · [How a step is checked](#how-a-step-is-checked) · [Results](#benchmark-results) · [Reproduce](#reproduce-the-benchmarks) · [Roadmap](#roadmap) · [Full design](../DESIGN.md)

## What it does

| Situation | Planned response |
|---|---|
| The part is fitted correctly | Confirms and gives the next instruction |
| A known mistake is visible | Says what is wrong and how to fix it, then checks again |
| A hand blocks the view | Asks for a clearer view and keeps the step open |
| The trainee says “done” too early | Checks the image independently and does not advance |
| An earlier step was skipped | Guides the trainee back to it |
| The evidence stays unclear | Offers supervisor review |

The example exercise is a toy car wheel with a blue mark on one face and a yellow mark on the other. Blue must face out.

## Architecture

Everything is planned to run locally on one workstation with an RTX 4070 (12 GB).

```mermaid
flowchart TD
    subgraph Browser["Browser: React and TypeScript"]
        CAM[Camera or labeled replay]
        MIC[Microphone]
        UI[Checklist and audio playback]
    end

    subgraph Server["Local server: FastAPI"]
        CROP[Crop the work area with OpenCV]
        ENC[Frozen DINOv2 visual features]
        CLS[Small trained step classifier]
        ASR[Qwen3-ASR speech recognition]
        RULES{Decision rules: recent views, step order, trainee request}
    end

    subgraph Storage["Local storage"]
        STEPS[(Approved steps and corrections)]
        CLIPS[(Reviewed Arabic and English audio)]
        LOG[(SQLite session events)]
    end

    SUP[Supervisor]

    CAM -->|WebSocket frames| CROP
    CROP --> ENC
    ENC --> CLS
    CLS -->|visible state| RULES
    MIC -->|WebSocket audio| ASR
    ASR -->|repeat, help or check| RULES
    SUP -->|approves content| STEPS
    STEPS --> RULES
    RULES -->|selects a clip| CLIPS
    CLIPS --> UI
    RULES -->|step status| UI
    RULES --> LOG
    LOG -->|session history| RULES
    LOG -->|session report| SUP
```

| Part | Planned choice | Role |
|---|---|---|
| Vision | DINOv2 Small, frozen | Turns each cropped view into features |
| Step check | Small PyTorch classifier | Separates correct, wrong, missing and unclear views |
| Speech input | Qwen3-ASR 0.6B | Recognizes “repeat”, “help” and “check” requests |
| Voice output | SILMA TTS, generated in advance | Plays reviewed prompts without delay |
| Decisions | Python rules and an approved step file | Chooses the next step or correction |
| App | React, FastAPI, WebSockets, SQLite | Interface, live connection and session log |

Manual search and visual reasoning models were benchmarked as **possible later additions** for open questions. They are not in the first build, and they would not control progress.

## How a step is checked

```mermaid
flowchart TD
    A[Play the current instruction] --> B[Watch the work area and listen]
    B --> C{Repeat or help request?}
    C -->|Yes| D[Replay the approved hint]
    D --> B
    C -->|No| E{Clear and consistent recent views?}
    E -->|No| F[Wait, then ask for a clearer view]
    F --> B
    F -.->|Still unclear| S[Offer supervisor review]
    E -->|Yes| G{Earlier step missing?}
    G -->|Yes| H[Guide back to that step]
    H --> B
    G -->|No| I{What is visible?}
    I -->|Unfinished| B
    I -->|Known mistake| J[Explain the approved correction]
    J --> B
    I -->|Correct| K[Record completion]
    K --> L{More steps?}
    L -->|Yes| A
    L -->|No| M[Supervisor report]
```

## Benchmark results

Measured on one RTX 4070 (12 GB), one model at a time. These are **small first-pass tests**, so close scores are not a real difference. The main measure is the **false approval**: accepting work that should be held.

| Job | Leading result | Evidence | Main caution |
|---|---|---|---|
| Visual reasoning | Gemma 4 12B | 0 false approvals in 60 checks, median 268 ms | Never recognized a blocked view as unclear |
| Visual features | DINOv2 Base, linear classifier | 119/120 correct, 1 false approval in 90 | Synthetic images only |
| Speech accuracy | Qwen3-ASR 1.7B | Word error 6.2% Arabic, 2.9% English | About 4.4 GB peak GPU memory |
| Speech speed | Whisper Large v3 Turbo | About 5 times faster, word error 7.9% Arabic, 5.4% English | More errors on read speech |
| Manual search | No clear winner | Right passage first: BGE-M3 24/32, E5 Large 23/32 | Only 16 fictional passages |
| Voice output | Undecided | Chatterbox generates faster than real time | One 20.8 s runaway clip, no listener ratings |

[Full tables, caveats and per-example answers](../benchmarks/desktop_4070/README.md)

**What these tests do not show**

- The desktop tests used larger models than the first build plans: DINOv2 Base instead of Small, and Qwen3-ASR 1.7B instead of 0.6B. SILMA TTS has not been measured here.
- No test used the project's own kit, a live camera, workshop noise or Saudi dialect recordings.
- Smaller models for a 4 GB laptop are a [separate benchmark task](../LAPTOP_BENCHMARKS.md), and their results will be reported separately.
- The choice of the agent's reasoning model is a [separate benchmark in progress](../benchmarks/reasoning_langgraph/README.md): two of eight models are measured so far.

## Reproduce the benchmarks

The scripts need an NVIDIA GPU, a CUDA build of PyTorch, and models that are already downloaded. The visual reasoning test also needs a running Ollama server and `ffmpeg`. There is no pinned dependency file yet; recorded versions are in the result files.

Run from the repository root, one model per process:

```bash
# Visual reasoning (Qwen3-VL needs room to reason)
python desktop_4070.py <ollama-model>
python desktop_4070.py qwen3-vl:8b --max-tokens 1024

# Visual features and manual search
python encoders_4070.py <model>

# Voice first: speech recognition reuses its audio
python speech_4070.py ResembleAI/chatterbox
python speech_4070.py Qwen/Qwen3-ASR-1.7B
python speech_4070.py openai/whisper-large-v3-turbo

# Rebuild the report
python benchmarks/desktop_4070/summarize.py
```

## Repository guide

| Path | Contents |
|---|---|
| [DESIGN.md](../DESIGN.md) | Example session, decision rules, dataset review, experiment and five-day plan |
| [benchmarks/desktop_4070/](../benchmarks/desktop_4070/README.md) | RTX 4070 report and raw results |
| [LAPTOP_BENCHMARKS.md](../LAPTOP_BENCHMARKS.md) | Instructions for the 4 GB laptop tests |
| [desktop_4070.py](../desktop_4070.py) | Visual reasoning benchmark |
| [encoders_4070.py](../encoders_4070.py) | Visual feature and manual search benchmark |
| [speech_4070.py](../speech_4070.py) | Voice output and speech recognition benchmark |

## Roadmap

- [x] Design the coaching flow and decision rules
- [x] Benchmark larger models on the RTX 4070
- [ ] Benchmark lightweight models on the 4 GB laptop
- [ ] Record and label the training kit, including mistakes and blocked views
- [ ] Train the step classifier and test it on held-out people
- [ ] Build the live app, voice prompts and supervisor report
- [ ] Measure false approvals, correction delay and GPU memory end to end

The main experiment asks: **does checking several views and remembering earlier steps reduce false approvals when a trainee says “done” too soon?**

## Safety and privacy

- BASIR judges only what is visible. It does not certify safety or verify torque, tightness or hidden fasteners.
- A supervisor approves the instructions and decides whether a trainee passes.
- Inference is planned to stay local. Event logs are kept by default, and images only with permission.
- Model weights, raw recordings and private manuals stay out of Git.
- Models, voices and datasets have their own licenses. Check them before redistribution.
