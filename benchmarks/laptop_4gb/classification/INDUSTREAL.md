# IndustReal: access, licensing, splits (investigated 2026-12-26)

Sources: https://github.com/TimSchoonbeek/IndustReal (readme.md, license.txt), 4TU.ResearchData
record https://data.4tu.nl/datasets/b008dd74-020d-4ea4-a8ba-7bb60769d224 (v2, 2024-08-23,
DOI 10.4121/b008dd74-020d-4ea4-a8ba-7bb60769d224.v2), and the paper (arXiv:2310.17323, WACV 2024).
Paper/metadata details were read through a web summary; re-check the split CSVs after download.

| Item | Finding |
|---|---|
| Content | 84 egocentric HoloLens 2 recordings, 27 participants, assembly + maintenance of a STEMFIE construction-toy car. RGB 1080x720 @ 10 fps, stereo grey, depth, gaze, hands, head pose. |
| Tasks / labels | Procedure step recognition (PSR, incl. `PSR_labels_with_errors.csv`), action recognition, assembly state detection (COCO boxes, 22 correct + 27 error states). Component state encoding: 1 correct, 0 not installed, -1 incorrectly installed. |
| Errors | 38 execution errors (14 only in val/test), e.g. wheels without washers, forgotten wheel; ~13% of ASD-annotated frames show error states; 42% of videos contain a missing or incorrect step. |
| Code license | Apache-2.0 (`license.txt`). |
| Data license | Apache-2.0 (4TU record `license` field). No login or click-through terms shown; files have direct download URLs with MD5 checksums. |
| Size | ~77.1 GB unzipped in total. Recordings: train_p1–p4 (20.4 GB), val_p1–p2 (10.0 GB), test_p1–p3 (23.7 GB); `all_rgb_videos.zip` 4.96 GB; synthetic ASD data 16.1 GB. |
| Official splits | `recordings/{train,val,test}` + `train.csv`, `val.csv`, `test.csv`. Split **by participant**: 12 train / 5 val / 10 test participants, so participants are disjoint. |

## Status on the laptop

**Not downloaded or evaluated.** The full recordings need ~55 GB of zips plus extraction space, while
about 80 GB is free on a disk that also holds OneDrive. The RGB-only zip (4.96 GB) has no split or label
files of its own. Evaluating it needs the label CSVs from the recording zips. All
classification/vision scores in this folder therefore come from the **synthetic** generator.

## Protocol for the desktop run (RTX 4070)

1. Download `val_p*.zip`, `test_p*.zip`, `train_p*.zip` and verify MD5s from the 4TU JSON API
   (`https://data.4tu.nl/v2/articles/b008dd74-020d-4ea4-a8ba-7bb60769d224/files`).
2. Use the official participant-disjoint splits unchanged. Keep every recording entirely in one split.
   Fit scalers/classifiers on train, choose thresholds (acceptance gate tau) on val only, and score test once.
3. Derive per-frame verification targets from the PSR/ASD labels: *correct*, *incorrect* (state -1),
   *missing/not yet installed* (0). Frames with no visible assembly, or with hands occluding it, get a
   separate *unclear* label only where the annotation supports it. **Never infer "obscured" from a
   missing-part label.** If unclear frames are not annotated, calibrate a rejection threshold on val instead.
4. Reuse `vision/experiment.py` (encoders) and `classification/experiment.py` (heads, voting, causal GRU,
   attempt-level false completion, detection delay at the true 10 fps).
5. Cite: Schoonbeek et al., "IndustReal: A Dataset for Procedure Step Recognition Handling Execution Errors
   in Egocentric Videos in an Industrial-Like Setting", WACV 2024, pp. 4365–4374.
