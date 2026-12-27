# Runbook

## Install (Windows, Python 3.12)

```powershell
git clone https://github.com/altayariyasser/BASIR.git; cd BASIR
git switch rescue/production-mvp
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu
```

This installs the packages, downloads the speech models (about 610 MB, checked by SHA-256) and prepares the spoken sentences. `-Gpu` adds CUDA libraries (about 1.2 GB) for fast speech recognition. If PyTorch with CUDA 12 is already on the computer, leave out `-Gpu` and set `BASIR_CUDA_DIR` to its `torch\lib` folder. Without an NVIDIA card BASIR uses the processor.

## Start

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

- **Trainee:** http://127.0.0.1:8420
- **Supervisor:** http://127.0.0.1:8420/supervisor. The PIN is printed in the start window. For a fixed PIN, copy `.env.example` to `.env` and set `BASIR_SUPERVISOR_PIN`.
- **Stop:** Ctrl+C. Open sessions come back paused after a restart.

No kit at hand? Choose **Simulation** on the start page.

## Prepare the table

1. Print the mat from the start page: A4, 100% size, matte paper. Check that the corner markers are 28 mm wide.
2. Cut out the discs on page 2. Glue one blue and one yellow face onto each cardboard disc.
3. Lay the mat flat. Point the camera at it from above so that all four corner markers are visible.
4. Avoid reflections and strong colored light. The arrow on the mat points to the front.

## Settings

All settings are in `.env.example`.

| Setting | Effect |
|---|---|
| `BASIR_LLM=gemma4:12b` | Answers free questions through Ollama |
| `BASIR_REVIEWER=gemma4:12b` | The model must also agree before a step can pass. Slower, not validated |
| `BASIR_KEEP_IMAGES=1` | Offers trainees to store pictures of checked steps |
| `BASIR_RETENTION_DAYS=30` | Sessions are deleted after this time |

## Problems

| What you see | What to do |
|---|---|
| "I can't see the whole mat" | Show the corner markers. Flatten the paper. Move the camera closer |
| "The lighting is not good enough" | Add white light, remove glare, print again if the colors are pale |
| Never passes although it is right | Look at the line under the instruction: it says what is missing. The disc must not touch the ring |
| "Camera stopped" | Check the cable and close other programs that use the camera. It continues by itself |
| Camera blocked in the browser | Allow it in the address bar, then reload |
| No voice | Run `.venv\Scripts\python -m basir.prepare` |
| Voice commands slow or missing | Open `/api/health` and read `asr`. "ready on cpu" is slow on battery. Plug in the laptop or install the CUDA libraries |
| Everything slow | Plug in the laptop. On battery the processor ran at about half speed in our tests |
| "This session cannot be continued" | The procedure file changed. Start a new session |

## Watch and maintain

- **Health:** http://127.0.0.1:8420/api/health shows speech, voices, check times, dropped pictures, memory and graphics card.
- **Logs:** `basir-data\logs\basir.jsonl`, four files of 5 MB at most. Spoken words are not logged.
- **Data:** `basir-data\basir.db`. Stop BASIR and copy the folder to back it up. Sessions can be deleted on the supervisor page.

## Privacy

BASIR only accepts connections from the same computer. Pictures and sound are processed in memory. Pictures are stored only if `BASIR_KEEP_IMAGES=1` **and** the trainee agrees. Trainee names are optional.

## Phone as camera

Use an app that makes the phone appear as a webcam on this computer. Opening BASIR directly on the phone is not supported: browsers block the camera on unencrypted connections, and network access would need HTTPS and user accounts.

## Tests

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q tests
.venv\Scripts\python scripts\evaluate_workflow.py     # all scenarios against a real server
.venv\Scripts\python scripts\evaluate_browser.py      # the real page in Edge with a fake webcam
.venv\Scripts\python scripts\evaluate_vision.py test  # verifier on drawn pictures
```
