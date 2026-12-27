# BASIR vision benchmark on real video

Can a camera tell BASIR what a trainee is doing, and whether it was done right? Tested on 250 real recordings of five hands-on tasks, on one RTX 4070.

## Short answer

- **What the trainee is doing: partly.** The best setup reaches a macro F1 of 0.48 over 29 actions on people it has never seen. Packing works well (0.74), battery replacement and workstation cabling do not (0.28 and 0.36).
- **Whether there was a mistake: no.** The chosen visual detector missed 34 of 53 recordings with mistakes and raised 8 false alarms on 26 correct ones. That is no better than guessing.
- **Mistakes in a new task: no.** Across five tasks left out of training, it missed 39 of 53.
- **Wrong approvals: fixed for written evidence, not yet for camera pictures.** The two wrong approvals from the reasoning benchmark are now blocked, and no valid completion was held up. On real frames, Gemma recognised only 19 of 50 finished steps.

**Recommendation:** use action recognition to follow along and offer help. Do not let BASIR judge a step from the camera yet. Keep every step pending until a person or a trained completion check confirms it. The next step is a small amount of manual labelling on the existing videos, described [below](#next-decision).

## Data

[IndEgo](https://huggingface.co/datasets/FraunhoferIPK/IndEgo) by Chavan et al., Fraunhofer IPK and collaborators, NeurIPS 2025, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). BASIR added merged annotations, Arabic step names, time indices and its own splits. The videos are not in this repository. See [the dataset notes](../../indego/README.md).

| Check | Result |
|---|---|
| Clips | 250 clips, five tasks, all file hashes correct and different |
| Split | 127 training, 44 validation, 79 test |
| People | 3, 2 and 2, nobody in two splits |
| Unseen-task folds | the named task never appears in training or validation |
| Recordings without step-level mistake labels | 6, used only for actions and the whole-recording label |

This split was made for BASIR and is not an official benchmark. Rooms overlap between splits.

**Possible shortcuts in the training clips:** one person made mistakes in all 9 battery recordings and another in all 6 workstation recordings, so a model can learn the person or the room instead of the mistake. No text overlays were seen in the pictures that were checked. File names contain the answer, so models never receive them. They also never receive audio, IDs, metadata, labels or future frames.

## Which action is happening?

<!--T:actions-->

| Encoder | Method | Validation macro F1 | Test macro F1 | 95% interval | Test accuracy | Test macro F1, task known |
|---|---|---|---|---|---|---|
| DINOv2 Base | one frame at a time | 0.44 | 0.35 | 0.32–0.38 | 50% | 0.42 |
| DINOv2 Base | averaged over recent seconds | 0.47 | 0.37 | 0.34–0.39 | 52% | 0.43 |
| DINOv2 Base | small causal GRU **(chosen)** | 0.57 | 0.48 | 0.42–0.52 | 61% | 0.51 |
| SigLIP Base | one frame at a time | 0.46 | 0.35 | 0.32–0.37 | 46% | 0.43 |
| SigLIP Base | averaged over recent seconds | 0.49 | 0.38 | 0.34–0.40 | 52% | 0.44 |
| SigLIP Base | small causal GRU | 0.55 | 0.49 | 0.44–0.53 | 62% | 0.53 |
| DINOv2 Small | one frame at a time | 0.45 | 0.32 | 0.29–0.35 | 44% | 0.40 |
| DINOv2 Small | averaged over recent seconds | 0.47 | 0.34 | 0.31–0.37 | 47% | 0.41 |
| DINOv2 Small | small causal GRU | 0.53 | 0.37 | 0.33–0.40 | 50% | 0.43 |
| – | always the most common action | – | 0.01 | – | 16% | – |

<!--/T-->

![Action recognition](charts/actions.png)

- **Memory of past frames helps most.** The small GRU adds about 0.13 over single frames for DINOv2 Base and 0.14 for SigLIP. For DINOv2 Small it adds 0.05.
- **DINOv2 Base and SigLIP Base are equally good here.** Their intervals overlap almost completely. DINOv2 Base was chosen on validation, so it stays the choice.
- "Task known" limits the answer to the steps of the procedure the trainee selected, as in the real product.

<!--T:actions_task-->

| Task | Test timestamps | Macro F1 | Macro F1, task known |
|---|---|---|---|
| PC assembly | 11,190 | 0.53 | 0.56 |
| Workstation | 2,355 | 0.36 | 0.41 |
| Battery | 2,762 | 0.28 | 0.32 |
| Packing | 2,876 | 0.74 | 0.81 |
| Camera mount | 12,105 | 0.64 | 0.64 |

<!--/T-->

![Action recognition by task](charts/actions_by_task.png)

Seeing an action does not show that it was completed correctly.

## Did the recording contain a mistake?

<!--T:mistakes-->

| Method | Missed mistakes | False alarms | Precision | Recall | F1 | Balanced accuracy | 95% interval |
|---|---|---|---|---|---|---|---|
| Always "mistake" | 0 of 53 | 26 of 26 | 0.67 | 1.00 | 0.80 | 0.50 | 0.50–0.50 |
| Recording length only (diagnostic) | 35 of 53 | 1 of 26 | 0.95 | 0.34 | 0.50 | 0.65 | 0.58–0.73 |
| Whole-recording average, DINOv2 Base | 29 of 53 | 14 of 26 | 0.63 | 0.45 | 0.53 | 0.46 | 0.34–0.57 |
| First 2 seconds only (shortcut check), DINOv2 Base | 15 of 53 | 19 of 26 | 0.67 | 0.72 | 0.69 | 0.49 | 0.39–0.61 |
| Small GRU, DINOv2 Base | 35 of 53 | 13 of 26 | 0.58 | 0.34 | 0.43 | 0.42 | 0.31–0.54 |
| Whole-recording average, SigLIP Base **(chosen)** | 34 of 53 | 8 of 26 | 0.70 | 0.36 | 0.47 | 0.53 | 0.42–0.63 |
| First 2 seconds only (shortcut check), SigLIP Base | 1 of 53 | 26 of 26 | 0.67 | 0.98 | 0.79 | 0.49 | 0.47–0.50 |
| Small GRU, SigLIP Base | 31 of 53 | 9 of 26 | 0.71 | 0.42 | 0.52 | 0.53 | 0.43–0.65 |
| Whole-recording average, DINOv2 Small | 27 of 53 | 16 of 26 | 0.62 | 0.49 | 0.55 | 0.44 | 0.33–0.56 |
| First 2 seconds only (shortcut check), DINOv2 Small | 16 of 53 | 18 of 26 | 0.67 | 0.70 | 0.69 | 0.50 | 0.40–0.62 |
| Small GRU, DINOv2 Small | 42 of 53 | 7 of 26 | 0.61 | 0.21 | 0.31 | 0.47 | 0.37–0.57 |
| Skipped-step check (late addition) | 21 of 53 | 10 of 26 | 0.76 | 0.60 | 0.67 | 0.61 | 0.50–0.73 |

<!--/T-->

![Mistake detection](charts/mistakes.png)

- **No visual method beats guessing with confidence.** Always answering "mistake" has the highest F1 (0.80) but flags every correct recording. This is why balanced accuracy matters more here.
- **Recording length alone does better** (0.65), with one false alarm. It still misses 35 of 53. It is a diagnostic, not a usable detector, and it fails on unseen tasks (0.49).
- **Why length helps:** 180 of the 299 flagged steps in the data have no action interval, which mostly means that the step was skipped. Skipping makes recordings shorter.
- **Checking for skipped steps** is the most promising idea (0.61), but its interval still reaches 0.50. It was added after the validation results and before any test clip was scored. For single steps, it found 22 of 68 skipped ones, with 56 false alarms.
- **Validation looked better than it was.** The first 2 seconds of video reached an AUROC of 0.67 to 0.76 on validation and about 0.5 on test. With 44 validation clips from two people, such results are not reliable.

<!--T:mistakes_task-->

| Task | Whole-recording average, SigLIP Base | Recording length only (diagnostic) | Skipped-step check (late addition) |
|---|---|---|---|
| PC assembly | missed 11 of 11, false 0 of 3 | missed 7 of 11, false 0 of 3 | missed 2 of 11, false 0 of 3 |
| Workstation | missed 7 of 11, false 2 of 4 | missed 8 of 11, false 0 of 4 | missed 0 of 11, false 3 of 4 |
| Battery | missed 4 of 11, false 4 of 8 | missed 8 of 11, false 0 of 8 | missed 3 of 11, false 7 of 8 |
| Packing | missed 7 of 8, false 0 of 6 | missed 7 of 8, false 1 of 6 | missed 8 of 8, false 0 of 6 |
| Camera mount | missed 5 of 12, false 2 of 5 | missed 5 of 12, false 0 of 5 | missed 8 of 12, false 0 of 5 |

<!--/T-->

A whole-recording score cannot say when or where a mistake happened, so BASIR never speaks a correction because of it.

## Tasks never seen in training

Each row is a fresh pipeline: features, normalisation, method and threshold were chosen on the other four tasks only.

<!--T:unseen-->

| Task never seen in training | Chosen on the other four tasks | Missed mistakes | False alarms | Precision | Recall | F1 | Balanced accuracy |
|---|---|---|---|---|---|---|---|
| PC assembly | Whole-recording average, SigLIP Base | 11 of 11 | 0 of 3 | – | 0.00 | 0.00 | 0.50 |
| Workstation | Small GRU, DINOv2 Small | 11 of 11 | 0 of 4 | – | 0.00 | 0.00 | 0.50 |
| Battery | Whole-recording average, SigLIP Base | 4 of 11 | 4 of 8 | 0.64 | 0.64 | 0.64 | 0.57 |
| Packing | Whole-recording average, SigLIP Base | 8 of 8 | 0 of 6 | – | 0.00 | 0.00 | 0.50 |
| Camera mount | Whole-recording average, SigLIP Base | 5 of 12 | 2 of 5 | 0.78 | 0.58 | 0.67 | 0.59 |
| **All five, chosen method** |  | 39 of 53 | 6 of 26 | 0.70 | 0.26 | 0.38 | 0.52 |
| All five, always "mistake" |  | 0 of 53 | 26 of 26 | 0.67 | 1.00 | 0.80 | 0.50 |
| All five, recording length only |  | 26 of 53 | 14 of 26 | 0.66 | 0.51 | 0.57 | 0.49 |

<!--/T-->

![Unseen tasks](charts/unseen_task.png)

There is no evidence of generalisation to new tasks. These clips also come from new people, so both difficulties are combined.

## Blocking wrong approvals

In the reasoning benchmark, the rules twice approved a wrong part (conversations `mt2_030` and `mt2_032`), because the vision check wrongly said "correct".

A step now needs two independent sources, implemented in [`approval.py`](approval.py):

1. A positive, confident and stable result from the vision check, with all earlier steps done.
2. Gemma 4 12B looks at the current evidence **without being told that result**. It must quote what it sees and name anything that speaks against completion.

Anything unclear, old, contradictory or unreadable keeps the step pending. A model that repeats the vision check does not count.

<!--T:gate-->

| Set | Approvals proposed by the rules | Wrong, before | Wrong, first version of the gate | Wrong, final gate | Valid completions blocked | Median check |
|---|---|---|---|---|---|---|
| 64 held-out conversations | 76 | 2 | 0 | 0 | 0 of 74 | 0.50 s |
| 22 written cases | 22 | 14 | 1 | 0 | 0 of 8 | 0.51 s |
| 16 fresh cases, written after the last change | 16 | 8 | not used | 0 | 0 of 8 | 0.50 s |

<!--/T-->

The first version approved one written case in which two cameras disagreed. The words against completion were then made a required answer, and 16 fresh cases were written to check the change. The gate was built with the two known failures in view, so the first two rows are regression tests, not new evidence of accuracy.

**On real camera pictures, the second opinion is not reliable yet:**

<!--T:completion-->

| Real frame | Said complete | Said not complete | Said unclear |
|---|---|---|---|
| 1 s before the step began | 9 | 35 | 5 |
| just after a step without a mistake | 19 | 30 | 1 |
| just after an attempt flagged as a mistake | 12 | 6 | 0 |

<!--/T-->

These 117 validation pictures cover steps with a visible end state. Gemma called 9 of 49 steps complete a second before they began, and 12 of 18 flagged attempts complete.

## Live replay

Two validation recordings were played at real speed through the vision model, LangGraph rules, Gemma and the prepared Fasee7 phrases.

<!--T:replay-->

| Measurement | Result |
|---|---|
| Frames processed / dropped | 471 / 0 |
| Frame arrival to action prediction, median / P95 | 42 / 58 ms |
| Gemma looking at the frame, median | 0.82 s |
| Triggering frame to phrase ready to play, median / longest | 0.90 / 0.94 s |
| Finished activities noticed / approved | 6 / 0 |
| Peak graphics memory, whole PC | 10.0 GiB of 12 |
| Lowest free RAM | 22.4 GiB |
| Live action accuracy, workstation recording 1 | 89 of 141 timestamps |
| Live action accuracy, workstation recording 2 | 29 of 169 timestamps |

<!--/T-->

- **Nothing was approved, by design.** The action model reports activity and was never trained to verify completion, so it may not act as the positive check. BASIR said "show me the part clearly" three times instead.
- **Gemma called two steps complete.** In one of them the labels show that the step was still going on.
- **Live predictions match the offline ones** on all 471 frames. The low score on the second recording is a real weakness.
- **Fallbacks:** the prepared phrase was used every time, and no live voice was tried. Audio was muted, so the delay of the speakers is not included. An action must stay stable for 2 seconds before it counts, and this waiting time comes before the times above. Speech recognition did not run.

## Speed

<!--T:latency-->

| Encoder | One frame, median | P95 | Batch speed, frames/s | Peak GPU memory, one frame | Process RAM |
|---|---|---|---|---|---|
| DINOv2 Base | 4.6 ms | 5.0 ms | 662 to 695 | 191 MiB | 1,651 MiB |
| SigLIP Base | 5.0 ms | 8.4 ms | 719 to 820 | 205 MiB | 2,025 MiB |
| DINOv2 Small | 4.8 ms | 5.3 ms | 1053 to 1243 | 63 MiB | 1,528 MiB |

<!--/T-->

Times cover picture preparation, the encoder and one step of the action model. Decoding adds about 0.7 ms per video frame. Vision speed is not a limit for BASIR; accuracy is.

## Next decision

**Label existing footage, or keep the camera as a guide only?** To judge steps, BASIR needs labels that this dataset does not have:

| Label needed on the training and validation videos | Why |
|---|---|
| The moment a step is visibly finished, and whether the result can be seen at all | trains and tests a real completion check |
| The first moment each mistake can be seen | needed to correct the trainee in time |
| Skipped, done wrongly, or fixed later | these need different detectors |
| Pictures that look finished but are not | tests against wrong approvals |

Start with packing and PC assembly, where actions are recognised best. No new filming is needed. The test clips have now been scored once, so later choices should not be tuned on them.

## Limits

- Seven people in total and two in the test set. Results for other people, places and equipment may differ.
- 26 correct test recordings, so false-alarm rates are uncertain. Single tasks have only 3 to 8.
- Intervals come from resampling clips and do not cover differences between people.
- The encoders were not fine-tuned. Larger video models were not tested.
- The skipped-step check was added late and only for known tasks.
- The approval gate runs in the replay. The frozen policy of the reasoning benchmark was not changed.
- The six rooms, lighting and camera of this dataset are not a Saudi workshop.

## Reproduce

Needs Python 3.12, an NVIDIA GPU, the prepared dataset and the three encoders in the Hugging Face cache. The Gemma steps need Ollama with `gemma4:12b` and the environment of the [reasoning benchmark](../reasoning_langgraph/README.md).

```bash
export BASIR_INDEGO_ROOT=/path/to/data/indego      # holds raw/ and prepared/
export BASIR_VISION_CACHE=/path/to/local/cache     # optional: features and weights, never in Git
pip install -r requirements.txt
python verify.py
for e in dinov2-base siglip-base dinov2-small; do python extract.py $e train,validation,test; done   # resumable
python experiments.py actions && python experiments.py mistakes && python experiments.py folds && python experiments.py missing
python experiments.py test                          # uses configs/frozen
for e in dinov2-base siglip-base dinov2-small; do python bench_latency.py $e; done
python -m unittest discover -s tests
python visual_completion.py frames
# in the reasoning environment:
python approval_regression.py
python visual_completion.py ask
python replay.py /path/to/vision/python /path/to/phrases 06e8f70c155b76 0fcbd1406299e1
# in the vision environment:
python report.py
```

| Encoder | Revision | Licence |
|---|---|---|
| facebook/dinov2-base | `f9e44c814b77203eaa57a6bdbbd535f21ede1415` | Apache-2.0 |
| google/siglip-base-patch16-224 | `7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed` | Apache-2.0 |
| facebook/dinov2-small | `ed25f3a31f01632728cabb09d1542f84ab7b0056` | Apache-2.0 |

- **Order of events in Git:** candidates fixed in `b5114f0`, settings frozen in `fa4f410`, test scored after that. The first scoring attempt crashed while loading a file, before it printed or saved any result.
- **Results:** [`test_results.json`](results/test_results.json), [dataset check](results/dataset_check.json), [candidates](configs/candidates.json), [frozen settings](configs/frozen), [replay log](results/replay.json).
