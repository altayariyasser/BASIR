# BASIR · بصير

**A bilingual coach for hands-on training that runs on one computer.** The trainee places parts on a printed mat. BASIR watches through a camera, explains mistakes in Arabic or English, checks the fix, and keeps a record for the supervisor.

![A trainee session in Arabic](results/ui_mistake_ar.png)

> **Status: ready for a supervised trial, not for unsupervised use.** The complete workflow runs. The camera check has only been tested with drawn pictures so far, never with a real mat. That is why a supervisor confirms each step by default. See [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md).

## Start

Windows with Python 3.12:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu     # once; leave out -Gpu without an NVIDIA card
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

The trainee page opens by itself. The window shows the supervisor address and PIN. To try BASIR without a kit, choose **Simulation**. To use a camera, print the mat from the start page. Details are in the [runbook](RUNBOOK.md).

## What it does

| Situation | BASIR |
|---|---|
| Part placed correctly | Asks the supervisor to confirm, or moves on in automatic mode |
| Wrong side up, or off center | Says exactly that and how to fix it, then checks again |
| Part missing, trainee says "I'm done" | Says what is missing. The step stays open |
| Hand in the way, poor light, mat not visible | Says why it cannot judge, and waits |
| Later part placed first, or an earlier part removed | Goes back to the right step |
| Fourth wrong attempt | Holds the step for the supervisor |
| Camera, speech or model fails | Says so and approves nothing meanwhile |

**Supported today:** two exercises with a front and a rear wheel, live camera, recorded video or simulation, buttons and fixed voice commands, session history and supervisor review.

**Not supported:** other parts or tasks, tightness or torque, hidden fasteners, open conversation (optional and not validated), several computers at once.

## How a step passes

At least five pictures in a row, over at least one second, must show the right part in the right place with nothing covering it, and all earlier parts must still be right. Speech and language models can never approve a step. More in [PRODUCTION_ARCHITECTURE.md](PRODUCTION_ARCHITECTURE.md).

## Documents

| | |
|---|---|
| [RESCUE_AUDIT.md](RESCUE_AUDIT.md) | What was wrong and why |
| [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) | Evidence, open blockers, go or no-go |
| [WORKFLOW_EVALUATION.md](WORKFLOW_EVALUATION.md) | All end-to-end scenarios |
| [RESCUE_ROADMAP.md](RESCUE_ROADMAP.md) · [RESCUE_PROGRESS.md](RESCUE_PROGRESS.md) | Next steps and handover |
| [DESKTOP_4070_RESCUE_TASKS.md](DESKTOP_4070_RESCUE_TASKS.md) | Work for the RTX 4070 computer |
| [Earlier research](docs/README-research.md) · [DESIGN.md](DESIGN.md) | Benchmarks and original design |

## Code

`basir/` is the application, `tests/` and `scripts/` check it, `results/` holds the latest measurements. `benchmarks/`, `indego/` and `vision_pilot/` are the earlier research, unchanged.

Arabic voice trained on [ClArTTS](https://huggingface.co/datasets/MBZUAI/ClArTTS) (CC BY 4.0), English voice on LJSpeech (public domain), speech recognition by Whisper (MIT). Voices run through [Piper](https://github.com/OHF-Voice/piper1-gpl), which is GPL-3.0: check this before distributing BASIR as a closed product.
