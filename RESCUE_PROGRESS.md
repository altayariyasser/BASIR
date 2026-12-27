# Progress and handover

**Last update:** 27 December 2026. **Branch:** `rescue/production-mvp`, not merged into `main`.

## Done

- Audit of all branches; reported vision numbers recounted from the raw files.
- Application: camera, video and simulation; Arabic and English; decision engine; supervisor page; saved sessions; recovery from failures.
- 73 automated tests, 22 end-to-end scenarios, a browser test, a 3-minute soak: all pass.
- Setup and start scripts, desktop script, scoring script for the real recordings.
- Contains the earlier branches `vision-indego`, `reasoning-langgraph`, `laptop-4gb-desktop-followup` and `desktop-4070`. Those branches are unchanged.

## Next, in this order

1. **Print and try the mat** (1 hour): start BASIR, print the mat from the start page, make two discs, run one live session.
2. **Film and label** the pilot clips, following `vision_pilot/README.md` with the printed mat.
3. **Run the desktop tasks:** `scripts\run_desktop_rescue.ps1`, then again with `-Pilot` and `-Labels`.

## Good to know

- The verifier was frozen in commit `f3781bc` before the held-out synthetic pictures were scored. Do not tune on `evaluate_vision.py test`; use `dev`.
- A 4B vision model on the 4 GB laptop needs 15 to 42 s per answer. The requests are valid, but the app does not wait that long. Test models on the desktop.
- On battery this laptop runs at about half speed: speech on the processor took 8 to 11 s and new voice sentences about 2 s. On the graphics card speech takes 0.2 to 0.5 s.
- `BASIR_CUDA_DIR` in the local `.env` points to the CUDA files of the older benchmark environment. A new computer uses `setup.ps1 -Gpu` instead. That option has not been run yet.
- The untracked file `.cachecheck.py` in the original folder was left alone.
