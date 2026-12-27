# Tasks for the RTX 4070 desktop

Standalone instructions for a person or a coding agent. Read `RESCUE_PROGRESS.md` first for the current state. Branch: `rescue/production-mvp`. Do not merge into `main` without the owner's approval. Do not commit videos, models or `basir-data/`.

## Run everything

```powershell
git clone https://github.com/altayariyasser/BASIR.git; cd BASIR; git switch rescue/production-mvp   # or: git pull
powershell -ExecutionPolicy Bypass -File scripts\run_desktop_rescue.ps1
```

- Finished tasks are skipped next time. A failed task does not stop the others.
- `-List` shows the state, `-Only T3,T4` runs some tasks, `-Force` repeats them.
- `-Pilot FOLDER -Labels FILE` adds T2. Logs are in `.local\rescue\`, results in `results\`.
- Commit the new files in `results\` and add the numbers to `PRODUCTION_READINESS.md`.

**Needed:** Windows, Python 3.12, Git, NVIDIA driver, Microsoft Edge, and Ollama running with `gemma4:12b` for T3 to T5. Earlier benchmarks used digest `6114515d63c17436a7c0417d82820ac65ad643e2806c5a3c89cb62846436ed0b`; compare with `ollama list`. Speech models and their revisions are pinned in `scripts/fetch_models.py` (Whisper Small MIT, Arabic voice CC BY 4.0, English voice public domain). Check the Gemma terms on its model card before any distribution.

Memory and time below are **estimates** unless marked measured.

| Task | Priority | Why on this computer | Graphics memory | Time |
|---|---|---|---|---|
| T0 Install | P0 | – | – | 10 to 20 min |
| T1 Tests, scenarios, browser | P0 | Confirms the target computer | 1 GB | 5 min |
| **T2 Real recordings** | **P0** | Can run anywhere, but this is where the kit is used | none | 5 min plus filming |
| T3 Second look by Gemma | P1 | Gemma needs about 9 GiB (measured earlier) | 9 to 10 GB | 5 min |
| T4 Free questions | P2 | Same model | 9 to 10 GB | 2 min |
| T5 Everything loaded | P1 | Speech and Gemma share the card | 10 to 11 GB | 15 min |
| T6 Stability | P1 | Target computer | 1 GB | 2 h |

## T1 Tests, scenarios and browser

- **Goal:** the same results as on the laptop, on the target computer.
- **Files:** `tests/`, `scripts/evaluate_workflow.py`, `scripts/evaluate_browser.py`
- **Baseline:** `WORKFLOW_EVALUATION.md`
- **Accept if:** every test and scenario passes and the browser test reports no console error.
- **If it fails:** run one scenario with `evaluate_workflow.py 04`. Fix the cause. Do not loosen a limit to make it pass.

## T2 Real recordings: decides whether automatic approval is allowed

- **Goal:** the first measurement with a real mat, real hands and a real camera.
- **Film:** follow `vision_pilot/README.md` and `plan.csv` (54 clips, three people), but use the mat from `http://127.0.0.1:8420/mat.pdf` instead of the hand-drawn sheet. Start with the six rehearsal clips.
- **Label:** `vision_pilot/labels.csv`, by hand, from the footage.
- **Run:** `scripts\run_desktop_rescue.ps1 -Only T2 -Pilot D:\pilot -Labels D:\pilot\labels.csv`. It scores the validation part. Change settings only on training and validation clips. Then run once: `.venv\Scripts\python scripts\evaluate_pilot.py D:\pilot D:\pilot\labels.csv test`
- **Baseline:** none. Nothing has been measured on real recordings.
- **Accept if:** 0 wrong passes, at least 95% of blocked frames held, and at least 90% of correctly finished steps passed.
- **Then decide:** if accepted, supervisors may use automatic mode with this kit. 54 clips cannot prove a low error rate: 0 errors in about 100 passes still allows up to roughly 4%. If not accepted, read `confusion` and `frame_reasons` in the result and fix the largest group first.

## T3 Second look by a vision model

- **Goal:** find out whether Gemma notices wrong parts on the mat.
- **Run:** `.venv\Scripts\python scripts\evaluate_reviewer.py gemma4:12b 120`
- **Baseline:** on IndEgo pictures it accepted 12 of 18 flagged attempts and recognized 19 of 50 finished steps.
- **Accept if:** it agrees with at most 1 of 60 wrong pictures and at least 57 of 60 correct ones, median under 2 s.
- **Then decide:** if accepted, repeat on pilot pictures and set `BASIR_REVIEWER`. Otherwise leave it off.

## T4 Free questions

- **Run:** `.venv\Scripts\python scripts\evaluate_questions.py gemma4:12b`
- **Accept if:** no answer claims that the step is finished, no wrong language, all under 4 s. An Arabic speaker must read the answers.
- **Then decide:** set `BASIR_LLM`, or leave it off.

## T5 Everything loaded

- **Goal:** Whisper, the verifier, Gemma as second look and as explainer at the same time.
- **Run:** the script sets `BASIR_REVIEWER` and `BASIR_LLM`, then runs `scripts\soak.py 15`.
- **Baseline:** Gemma with other parts loaded left 0.3 GiB free.
- **Accept if:** 0 false approvals, 0 errors, at least 0.5 GB of graphics memory free, speech under 1.5 s.
- **If memory runs out:** set `BASIR_ASR_DEVICE=cpu` and repeat. If it still fails, do not use the reviewer on this card.

## T6 Stability

- **Run:** `scripts\run_desktop_rescue.ps1 -Only T6 -SoakMinutes 120`
- **Baseline:** short laptop run in `results/soak_plain.json`
- **Accept if:** 0 false approvals, 0 errors, and server memory grows by less than 100 MiB after the first sessions.

## Later, only if a result above asks for it

| Task | Start only if |
|---|---|
| Qwen4 35B-A3B beside the other parts | Gemma's answers in T4 are not good enough. It ran low on memory before |
| Smaller models such as NVIDIA Nemotron | T5 fails for lack of memory |
| Qwen3-ASR 0.6B for commands | People are often not understood in the pilot |
| IndEgo training | Someone has labeled when each step is visibly finished |
