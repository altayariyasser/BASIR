# BASIR · Camera pilot without a kit

**Goal** · Test whether BASIR can see a wrong placement, wait during a fix and confirm the corrected result. This pilot tests a tabletop task only. It cannot establish mechanical assembly accuracy.

## Set up in ten minutes

1. Draw a car outline on paper and mark two clearly separated circles FRONT and REAR. Add an arrow toward the front. Tape the sheet to a table.
2. Make two identical cardboard discs with a blue face and a yellow reverse. A correct front shows blue and a correct rear shows yellow. Place front first. Keep spare discs outside the outline.
3. Fix a phone in landscape above the table. Keep both targets fully visible and large enough to distinguish. Use ordinary video at 720p or 1080p, 30 fps if available. Keep original timestamps. Mute audio, film hands only and get agreement before recording. Use a private local folder outside Git and cloud sync.
4. Record one rehearsal of each scenario in plan.csv. Keep each take around 10–15 seconds. Start empty, pause after each placement and film the recovery. Watch the six takes and resolve any disagreements before collecting scored clips. Exclude rehearsals from scoring.
5. A team member performs, another checks framing, and the third labels. Rotate roles. Do not put expected outcomes in filenames or in model inputs.

## Collection plan

plan.csv contains 54 planned clips, not observations. Three people each record six scenarios in three setups. Use the clip ID as the filename. For blocked takes alternate the hidden face across sessions. Change lighting or camera height within reason. Keep all states represented in each setup. The third person is reserved for the final test. Use the first two people's third sessions only for validation. Choose the model and thresholds before looking at test results. One held-out person gives a preliminary estimate. A later study should use more people.

## Labels

Use labels.csv for real observations. example.csv illustrates the format with invented times only. Add one row per interval for the target being checked. Start is inclusive and end is exclusive, in milliseconds from video start. Split an interval whenever the view, action or expected response changes. Check labels against actual footage even if the performer deviated from the script.

- target = front or rear. Crop the same marked region for that target and supply the target identity to the verifier. Blue is correct only at the front.
- visible_state = correct, wrong, missing or unclear. Missing requires a visible empty target. If you cannot see enough to judge, mark unclear even if you know what is underneath.
- activity = idle, working or fixing. An empty target alone does not prove a skipped step.
- order_issue = yes or no. Mark yes when rear is placed before front. Use prior observations to detect this, never the final frame alone.
- expected_response = wait, instruct, correct, request_view or confirm. Wait during active movement, ask for a clearer view if a blockage persists at inspection, and confirm only after stable evidence and required earlier steps. Record new prompts once per event rather than once per frame.
- reviewer = anonymous reviewer ID. Have a second person independently check at least one take of every scenario per performer. Resolve disagreements and note unresolvable intervals as unclear.

## First experiment

Keep each video, its frames and all augmentations in one split. Sample at 5 fps using timestamps. Compare a simple color rule with frozen DINOv2 Small plus logistic regression. Compare single-frame decisions against three consecutive matching clear views. Reset the confirmation counter when blocked or contradicted. Do not feed activity, order_issue or expected_response labels to a vision model as features.

Count false approvals per attempt that should stay open, accepted correct attempts, wrong-face recall, blocked-view recall, unnecessary interruptions during fixes and time to correction. Report counts as well as percentages. A system that always waits must not win. Keep this pilot separate from IndustReal and from any future real kit.

## IndustReal track

Use the [official repository](https://github.com/TimSchoonbeek/IndustReal) and [4TU v2](https://doi.org/10.4121/b008dd74-020d-4ea4-a8ba-7bb60769d224.v2). First check a training recording for matching RGB image names, PSR_labels_raw.csv and PSR_labels_with_errors.csv. Inspect label timing before assigning states to frames. Use official participant splits, train on train, tune on validation and evaluate test once. Choose a visible component with sufficient errors in training. Keep 0 as not yet complete, −1 as incorrectly completed and 1 as correctly completed. Annotate blocked views separately. Do not apply the paper color rule to these videos.
