# BASIR · بصير

**A bilingual voice coach for hands-on training**  
Design proposal · Three students · Five days · One RTX 4070 with 12 GB

Someone fits a wheel to a toy car. BASIR sees the wrong side facing out, says which way to turn it, watches the fix and moves on. The person can keep both hands on the work.

## 01   What a finished session feels like

This example assumes a training kit with a blue mark on one face of the wheel and a yellow mark on the other. The approved exercise requires blue facing out. This is an example you can build yourself, independent of IndustReal.

| Moment | What the trainee does | What BASIR says or shows |
|---|---|---|
| Setup | Opens the training page, chooses Arabic and selects the kit. Mounts the phone facing the work mat. | Shows a framing guide and asks for camera and microphone access. |
| Start | Places the car in the outline. | ضع العجلة الأمامية بحيث تكون العلامة الزرقاء للخارج. |
| Working | Covers the wheel briefly while fitting it. | Waits quietly. The checklist stays open. |
| Mistake | Leaves the yellow side visible. No question is needed. | العلامة الصفراء ظاهرة. اقلب العجلة حتى تظهر العلامة الزرقاء. |
| Question | Asks “خلصت، وش الخطوة اللي بعدها؟” while blocking the view. | ما أقدر أشوف العجلة بوضوح. أبعد يدك قليلًا. |
| Recovery | Turns the wheel and clears the view. | صحيح، العلامة الزرقاء ظاهرة. الآن ركّب العجلة الخلفية. |
| Finish | Completes the remaining checks and ends the session. | Shows the checklist, mistakes corrected, help requests and any checks still needing a supervisor. |

An English session uses the same checks. For example, “I can see the yellow side. Flip the wheel so the blue mark faces out.” If the part is missing, BASIR says “Place the front wheel first” when asked to proceed. It never infers that a visible wheel is tight.

**Supervisor view** · A sample timeline might read “00:12 yellow face visible → 00:14 correction played → 00:22 blue face verified.” Show the approved instruction beside the evidence. A supervisor decides whether the trainee passes.

## 02   System flowchart

```mermaid
flowchart TD
    A[Supervisor approves steps and bilingual corrections] --> B[Local procedure library]
    B --> C[Choose kit and language]
    C --> D[Play current instruction]
    D --> E[Observe work area]
    E --> F[Camera frames or labeled replay]
    E --> G[Optional microphone question]
    F --> H[Crop target area and extract DINOv2 features]
    H --> I[Small trained classifier]
    G --> J[Qwen3 ASR recognizes repeat, help or check]
    I --> K{Compare recent views with current step}
    J --> K
    B --> K
    M[Session history] --> K
    K -->|Working| E
    K -->|Unclear or conflicting| L[Ask for a clearer view if needed]
    K -->|Known mistake| N[Play the approved correction]
    K -->|Correct and stable| O[Record completion]
    L --> E
    N --> E
    O --> P{More steps?}
    P -->|Yes| D
    P -->|No| Q[Supervisor report]
    K -.-> R[Log decision, time and optional evidence]
    R -.-> M
    R -.-> Q
```

## 03   What runs on the computer

| Job | Choice | Reason |
|---|---|---|
| See the work | [DINOv2 ViT-S/14](https://github.com/facebookresearch/dinov2), frozen | Reuse the visual model unchanged. Crop the relevant area so a small wheel is easy to see. |
| Judge the step | A small neural classifier trained in PyTorch | Learn the difference between empty, blue face and yellow face. Use a separate visibility check for blocked or unfamiliar views. |
| Understand speech | [Qwen3-ASR-0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B) | Supports Arabic and English. Test Saudi phrases and workshop noise with your own speakers. |
| Speak | [SILMA TTS v1](https://huggingface.co/silma-ai/silma-tts) | Generate short Arabic and English clips locally before the demo. Review pronunciation and replay instantly. Use a consenting speaker for any reference audio. |
| Decide what to say | Python rules plus an approved step file | Map each visible mistake to one precise correction, its manual section and the next allowed step. |

The three published models list Apache 2.0 licenses. Open weights do not guarantee open training data. SILMA reports some proprietary training data. Preserve licenses, check dependencies and voice rights before redistribution. NVIDIA drivers and CUDA are proprietary infrastructure. No paid inference service is required.

**Hardware budget** · Start at two to four camera samples per second, one user, one cropped view at a time. A 0.6B model at two bytes per parameter takes roughly 1.2 GB for weights alone. Allow a provisional 4–8 GB total for vision and speech with runtime overhead. Generate speech separately and unload the synthesizer. Budget 10–60 minutes to extract features from a few thousand crops and minutes for the classifier. These are planning estimates. Time the first 100 crops, measure peak VRAM and rescale before committing.

**Keep the first build small** · React and TypeScript in the browser, WebSockets to FastAPI, OpenCV for cropping and SQLite for session events. A person enters each approved step, expected view, allowed order, correction and source page. Skip the general chatbot, vector database, object detector, model fine-tuning and automatic expert capture initially. Add detection when the camera must move. A larger vision-language model can later answer open questions with manual references, while the verifier controls progress.

## 04   How BASIR decides when to interrupt

```mermaid
flowchart LR
    A[New observation or question] --> B{Repeat or help?}
    B -->|Yes| C[Replay approved hint and keep step open]
    B -->|No| D{Clear and consistent evidence?}
    D -->|No| E[Wait briefly then request a better view]
    D -->|Yes| F{Required earlier step missing?}
    F -->|Yes| G[Guide user back to that step]
    F -->|No| H{Visible result}
    H -->|Unfinished| I[Wait or explain what remains if asked]
    H -->|Known error| J[Say what is wrong and how to fix it once]
    H -->|Correct| K[Confirm and advance]
```

Start with three consistent recent views. Tune on validation clips. Ignore short hand movements, suppress repeated warnings and check again after a correction. If the evidence stays ambiguous, offer supervisor review. “Done” requests a check and cannot mark a step complete. Do not play a specific correction for a mistake the system cannot identify. Pause microphone recognition during playback to prevent self-triggering.

## 05   Research and data decision

| Work | What to take from it |
|---|---|
| [IndustReal, WACV 2024](https://arxiv.org/abs/2310.17323) | Distinguish a skipped step from an incorrectly performed step. Some errors occur only in validation or test. |
| [CaptainCook4D, NeurIPS 2024](https://proceedings.nips.cc/paper_files/paper/2024/hash/f4a04396c2ed1342a5d8d05e94cb6101-Abstract-Datasets_and_Benchmarks_Track.html) | Alternative for kitchen tasks with mistakes. A poor match for wheel assembly. |
| [Task Graph Maximum Likelihood Estimation, 2025](https://arxiv.org/abs/2502.17753) | Track prerequisite relationships. For three steps, write them by hand. |
| [Online Mistake Detection in Instruction-Conditioned Procedural Video, 2026 preprint](https://arxiv.org/abs/2611.25567) | Evaluate decisions while the task unfolds using only evidence already seen. Measure how soon help arrives. |

**IndustReal feasibility** · The [project](https://timschoonbeek.github.io/industreal) and [repository](https://github.com/TimSchoonbeek/IndustReal) describe 84 recordings from 27 participants, about six hours, RGB JPEGs at 10 fps plus other sensors. AR_labels.csv gives action intervals, OD_labels.json holds COCO assembly annotations, PSR_labels.csv gives completions, PSR_labels_with_errors.csv includes mistakes, and PSR_labels_raw.csv gives component states −1, 0 and 1. Unclear views need separate labels or a calibrated rejection rule.

The authors announce model weights and an Apache 2.0 release. Their [baseline instructions](https://github.com/TimSchoonbeek/IndustReal/tree/main/PSR) describe saved predictions and optional RGB videos. Predictions are distinct from runnable weights. The [4TU v2 archive](https://doi.org/10.4121/b008dd74-020d-4ea4-a8ba-7bb60769d224.v2) was inaccessible during review. Exact download size, current checkpoint availability and individual archive terms remain unverified. Do not make the demo depend on downloading it or redistribute footage before checking permissions. If available, run its baseline separately on its own split. Never present replay as live camera inference.

## 06   What the team can prove

**Question** · Does checking several views and remembering earlier steps reduce false approvals when a trainee says “done” too soon?

1. Film three visible checks on a fixed mat, such as placing the chassis, fitting the front wheel and fitting the rear wheel. Capture both orientations, missing parts, blocked views, early claims, skipped steps and recoveries. Vary lighting and position. Include different speakers.
2. Aim for 10–15 short runs per person. Keep whole recordings together. With only three people, rotate one person out for testing, train on the other two and reserve complete runs from those two for validation. Freeze settings before scoring. Report the small sample limitation.
3. Cache visual features and train the small classifier. Compare a simple color rule, single-frame classifier, multiple-frame classifier and multiple frames with step history. Test the same clips with and without a premature voice claim. Voice triggers checks. This experiment tests verification behavior, not learned speech fusion.
4. Count wrong approvals divided by all attempts that should stay open. Also report missed mistakes, correct steps accepted, unclear-view rate, macro F1, time to first spoken correction and peak GPU memory. Count attempts once so repeated frames cannot inflate performance. Report measured results only.

## 07   Five-day plan

| Day | Student 1 · Vision | Student 2 · Voice and decisions | Student 3 · App and testing |
|---|---|---|---|
| 1 | Set up mat, label regions and film together | Write and review three steps and bilingual prompts | Build camera preview, replay label and session format |
| 2 | Train classifier and color baseline | Test speech commands and generate audio | Connect FastAPI, checklist and web audio |
| 3 | Add visibility checks and recent-frame voting | Handle corrections, skipped steps and repeats | Integrate live camera, microphone and timeline |
| 4 | Run held-out comparisons | Test accents, noise and false claims | Build supervisor report and public replay page |
| 5 | Measure timing and memory | Rehearse correct, wrong and unclear cases | Check privacy, deployment, README, licenses and demo backup |

**Release plan** · Publish a static walkthrough with consented examples and clearly labeled recorded decisions. The full working coach runs on the RTX computer. For a public live application, connect an authenticated HTTPS site to an isolated inference service on that computer, limit sessions and keep it online. That sends visitor media to your computer. For private on-site use, keep the server on the local network with trusted HTTPS for phone access. Store event logs by default and retain images only with permission. Public replay alone does not satisfy a requirement for public live inference.

**Fallback** · If the classifier struggles, enlarge the marks, fix the lighting and compare the color rule honestly. If speech recognition struggles, provide a check button and keep spoken feedback. If the camera fails, use a labeled recording with live inference. Leave hidden fasteners, torque and safety checks to a qualified person.
