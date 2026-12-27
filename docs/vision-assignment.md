# BASIR next assignment

Continue implementation on the RTX 4070. Run the experiments and publish the results. Do not repeat completed reasoning or voice benchmarks. Do not retry the memory-heavy Qwen4 combined runs in this assignment.

Read the latest reports under benchmarks/reasoning_langgraph/reports in <reasoning-worktree>. Start a separate branch and worktree from that benchmark branch. Preserve existing work. Read the local dataset handoff at

    <project-root>\indego\README.md

Point BASIR_INDEGO_ROOT to the existing folder

    <project-root>\data\indego

Do not download or move the dataset. Keep paths configurable. Include the existing indego preparation scripts and README with attribution in the new branch if absent. Keep videos, features, weights and machine paths out of Git.

## 1. Test real video first

- Verify 250 clips across five tasks and the existing participant splits of 127 train, 44 validation and 79 test. Assert disjoint users and clip hashes. Check training samples for visual shortcuts. Exclude filenames, audio, IDs, metadata and reference annotations from visual inputs. Filenames reveal the answers.
- Start with cached facebook/dinov2-base. Compare google/siglip-base-patch16-224 and facebook/dinov2-small. Verify checkpoint availability and licenses. Use frozen encoders, their official preprocessing and resumable feature caches. Run sequentially. Smoke-test on training clips before scaling up.
- Decode the existing 5 Hz timestamp plans. Train a linear classifier for the 29 task-specific actions. Score only single-label timestamps. Test whether adding a small causal GRU improves over the linear head. Never feed future frames or annotated step boundaries into replay.
- Separately predict whether a whole recording contains a mistake. Compare a majority baseline, duration-only diagnostic, pooled visual features with logistic regression and a small temporal model. A recording label cannot identify when an error happened. Never turn it into frame labels. Respect the six missing step annotations. Detecting an action cannot prove success.
- Fit on train, choose settings and thresholds on validation, then freeze before scoring test. Report action macro F1, mistake precision, recall, F1, balanced accuracy, missed mistakes and false alarms with counts by task. Report latency p50/p95 at batch one, throughput, peak VRAM and RAM. Compare false alarms and misses against the baselines honestly.
- Test generalization using all five prepared unseen_task folds for binary mistake detection. Predefine candidates before the standard benchmark. Within each fold independently refit and select the pipeline, including normalization and thresholds, using only the other four tasks for development. Never use the standard benchmark winner to select a fold model. Do not claim universal generalization.

## 2. Protect against wrong approvals

Find the two unsupported approvals from the rules-first conversation benchmark. Add focused regression tests for them plus valid completions, conflicting evidence and unclear views. Require independent visible completion evidence and model agreement before advancement. A model repeating a classifier output is insufficient. If completion cannot be verified, keep the step pending. Report blocked valid completions too. Run targeted tests only.

## 3. Demonstrate and publish

Replay a validation video in real time with predictions from past and current frames only. Use Gemma 4 12B with LangGraph rules first and prepared Fasee7 phrases if memory allows. Measure actual delay from incoming frames to first audio, and report any fallback. Never speak a specific correction from a whole-video score alone. Keep reference labels exclusively in the evaluator. Separate real video results from synthetic tests. If evidence is insufficient, show uncertainty and identify what needs manual annotation on existing footage.

Push the new branch to altayariyasser/BASIR with reproducible commands, tests, model revisions, split checks, compact metrics, charts and a short recommendation. Send me the branch link, results, remaining limitations and the next decision. No merging into main.
