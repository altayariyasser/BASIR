# BASIR architecture

One Python process on the trainee's computer serves the web page and makes every decision. No internet connection is needed after setup.

```mermaid
flowchart LR
  CAM[Camera, video file or simulation] -->|one picture at a time, with epoch and age| V[Mat verifier]
  MIC[Microphone] --> ASR[Whisper Small] --> I[Fixed commands]
  V -->|what is visible| E{Decision engine}
  I -->|repeat, help, check, pause| E
  SUP[Supervisor page] -->|confirm, redo, close| E
  E -->|prepared sentence| OUT[Text and Piper voice]
  E --> DB[(SQLite)]
  E -.->|optional, can only hold back| R[Second look by a vision model]
  I -.->|free question, optional| L[Local language model] -.->|explanation only| OUT
```

| Question | Who answers | File |
|---|---|---|
| What is visible? | Mat verifier: markers, guide ring, printed colors. No trained model | `basir/verifier.py`, `basir/mat.py` |
| Is it enough, and what may happen next? | Decision engine: plain rules | `basir/engine.py` |
| What is right for this step? | Procedure file, approved text in both languages | `basir/procedures/*.json` |
| How is it said? | Prepared Piper audio, text on screen | `basir/speech.py`, `basir/static/` |
| Who has the last word? | Supervisor, signed in with a PIN | `/supervisor` |
| Why? (optional) | Local language model, limited to the approved step text | `basir/llm.py` |

## Why a printed mat

The earlier vision work asked a model to infer mistakes from head-worn video. The mat turns that into a measurement:

- **Four corner markers** give the position of each target from any angle. At least three must be visible.
- **A black and white ring** around each target must be intact. A hand, tool or badly placed part breaks it, so "blocked" is something the camera can see.
- **A checker pattern** under each part makes "empty" a positive finding too.
- **Printed blue and yellow patches** show how these colors look in the current light.

Anything that does not fit is reported as blocked or unclear. There is no path from "unknown" to "correct".

## States

What the camera sees now: `CORRECT`, `INCORRECT`, `MISSING`, `OCCLUDED`, `UNCERTAIN`. This is shown but never stored as progress.

```mermaid
stateDiagram-v2
  [*] --> NOT_STARTED
  NOT_STARTED --> IN_PROGRESS: earlier steps verified
  IN_PROGRESS --> CORRECTION_REQUIRED: stable wrong view
  CORRECTION_REQUIRED --> IN_PROGRESS: part removed
  IN_PROGRESS --> WAITING_FOR_CONFIRMATION: stable correct view
  CORRECTION_REQUIRED --> WAITING_FOR_CONFIRMATION: stable correct view
  WAITING_FOR_CONFIRMATION --> IN_PROGRESS: part moved or camera lost
  WAITING_FOR_CONFIRMATION --> VERIFIED: supervisor
  IN_PROGRESS --> VERIFIED: stable correct view, automatic mode only
  CORRECTION_REQUIRED --> VERIFIED: stable correct view, automatic mode only
  IN_PROGRESS --> SUPERVISOR_REQUIRED: asked for, or second look disagrees
  CORRECTION_REQUIRED --> SUPERVISOR_REQUIRED: fourth wrong attempt
  SUPERVISOR_REQUIRED --> VERIFIED: supervisor
  SUPERVISOR_REQUIRED --> IN_PROGRESS: supervisor asks to redo
  VERIFIED --> IN_PROGRESS: part changed later
```

**A stable view** is at least 5 pictures in a row that agree, covering at least 1 second, with no gap over 1 second. To pass, every earlier part must be correct in the same way at the same time.

## Late and lost results

Every picture carries the **epoch** of the question it was taken for. The epoch changes when the step changes, the camera is lost, the session is paused or a step is held. Results from an older epoch, older than 1.5 seconds or out of order are dropped and counted. The browser sends the next picture only after the last answer, so no queue can build up. A live camera that repeats an identical picture counts as stopped.

## Decisions

| Decision | Reason |
|---|---|
| Start with one tabletop procedure | It is the only one whose end state can be measured now. IndEgo has no labels for a finished step |
| No action recognition in the product | It says what someone is doing, not whether the result is right |
| No LangGraph | The reasoning benchmark used rules for 263 of 302 turns. What remains is one optional call, which a function covers. The benchmark code stays in the repository |
| Language model off by default | It may explain. It cannot approve |
| Second look off by default | On real pictures Gemma recognized 19 of 50 finished steps and accepted 12 of 18 flagged ones. It has to earn its place on the mat first (task T3) |
| Piper instead of Fasee7 or SILMA | Runs on the processor and leaves the graphics card free |
| Whisper Small instead of Qwen3-ASR | Six fixed commands need little, and a list of expected phrases helps more than a bigger model. No PyTorch needed |
| Plain JavaScript instead of React | Two pages, no build step |
| Per-step confirmation is the default | The camera check has not been validated with real recordings |

## Adding a procedure

Copy a file in `basir/procedures/`, change the steps and the text in both languages, and restart. A file with missing text, an unknown target or an unknown color is refused at startup. A different kind of part needs its own verifier that returns the same labels, plus its own real recordings.
