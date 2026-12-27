# BASIR · Five-task video dataset

Start with [the local viewer](../data/indego/review.html). It plays training videos only, initially muted. Open it in a browser in place so relative paths work. No cloud player is needed.

Source: [IndEgo, Chavan et al., Fraunhofer IPK and collaborators](https://huggingface.co/datasets/FraunhoferIPK/IndEgo/tree/c822468b5e0c9c42ebbf2939d3be936c2b203704/Mistake_Detection), NeurIPS 2025, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived work includes merged annotations, Arabic step names, time indices, review page and custom splits. Preserve attribution with derivatives. Source videos remain unchanged.

## Local handoff

Use the project root containing this folder. Raw and derived data live under `data/indego/` and are ignored by Git. From another worktree, point to this existing absolute dataset folder on the same PC. No network, GPU, model or extraction step is needed to read it. The parent workspace is in OneDrive. Git exclusion does not disable OneDrive sync.

| Task | Clips | Clips with mistakes | Train | Validation | Test |
|---|---:|---:|---:|---:|---:|
| PC assembly | 46 | 31 | 26 | 6 | 14 |
| Workstation | 65 | 44 | 32 | 18 | 15 |
| Battery replacement | 50 | 32 | 25 | 6 | 19 |
| Packing | 45 | 26 | 23 | 8 | 14 |
| Camera mount | 44 | 27 | 21 | 6 | 17 |
| Total | 250 | 160 | 127 | 44 | 79 |

All 515 source files passed hash checks. FFprobe decoded 254,111 frames in 250 unique videos. Each is 480 × 480 at 10 fps. Total duration 25,411.1 s. The standard split uses participant codes u01/u14/u16 for training, u15/u18 for validation and u02/u17 for test. It is a BASIR pilot split, not an official benchmark. Codes are taken from filenames, and rooms overlap. The data cannot establish performance on arbitrary equipment or people.

## Files in prepared/

- **clips.csv** links anonymous clip IDs to videos and whole-recording mistake flags. Resolve relative_path against data/indego. Do not pass filenames to models. Source filenames encode correct or mistaken condition. Exclude audio, metadata, participant and room IDs, reference labels and future frames from visual model input.
- **actions.csv** has 1,360 human-labeled time intervals in seconds, start inclusive and end exclusive. These indicate activity, not successful completion.
- **vocabulary.csv** maps (task, zero-based step_index) to 29 English and Arabic task-specific action names. Order in this file is not a mandatory sequence. Arabic names are working translations.
- **step_targets.csv** has 1,447 per-recording, per-step targets for 244 exact matches. Source code 0 means unflagged. Nonzero codes 1 and 2 are retained with notes. The flagged column combines them. Use them as weak attempt-level supervision only. Some mistakes are omissions and have no action interval. Never label every video frame with the recording outcome.
- **audit.csv** records six unmatched workstation IDs, six unused annotation keys and one overlap over 100 ms. The unmatched clips have reliable recording flags and human step times. Do not guess their detailed error vectors.
- **splits/** has train, validation and test CSV files plus gzip CSV indices at 5 Hz. The latter are timestamp plans, not extracted images. For action recognition start with status=single. Do not treat gaps or overlaps as incorrect, missing or obscured.
- **unseen_task/** has five independent folds. Train and tune on the four other tasks only. Evaluate the named task on held-out users. Start a fresh model per fold, including preprocessing. Ignore excluded rows and do not reuse weights trained on the held-out task. Use shared error prediction or instruction-conditioned verification, since a closed-set step classifier cannot name unseen classes.

## First experiment for Claude

Use frozen DINOv2 Small with a linear head for timed action recognition. Separately test clip-level mistake detection on pooled embeddings with a majority baseline. Report per-task results and counts. Compare held-out participants to held-out task plus participants. Keep evaluation labels separate from input. Use validation only for thresholds and model selection. Do not use ground-truth temporal boundaries as inputs for a live system. Real-time intervention timing, visibility, recovery and when a mistake first becomes observable need a separate review of the existing clips. No new recordings required for a replay pilot.

## Rebuild if files are lost

Requires Python 3.11+, requests and ffprobe on PATH. From repository root run in order:

```sh
python indego/fetch.py
python indego/check_video.py
python indego/prepare.py
python indego/index_frames.py
python indego/review.py
```

The downloader verifies pinned Hugging Face hashes, skips intact files and retries errors. Only 480p videos, recording flags, annotation manifests, human key steps and mistake vectors are included. High-resolution streams and model-generated fine-grained labels are excluded. The 5 Hz index uses timestamps every 200 ms. Keep source files and generated data outside public code commits.
