# Failure analysis (partial)

Two models measured. No runtime error occurred in the reported runs, so every failure below is a reasoning or format failure.

![Wrong decisions by category](../charts/failure_categories.png)

## Qwen4 35B-A3B: 2 wrong decisions, 18 failed workflow tasks

- **Wrong decisions:** P05 and P07. It chose `correct_mistake` where a part was absent and `explain_missing_step` was expected. Neither approved anything.
- **Supervisor cases:** all 9 decisions were right, but `speak_response` came without its text. The words were in the `response` field instead. This is the largest group of tool failures.
- **Contradictory flag:** `should_speak` matched the decision in only about 16% of replies. The workflow therefore derives speech from the decision.
- **Two empty replies:** N03 and N04 had the right decision but nothing to say.
- **Multi-turn, 1 of 6:** the final turn was always decided correctly, but an earlier turn was often wrong. In O02 and O06 it repeated a correction while the technician was already fixing the mistake.
- **Native mode:** it sometimes wrote the call as plain text instead of calling the tool.

## Gemma 4 12B: 13 wrong decisions, 30 failed workflow tasks

- **Missing steps, 3 of 12 found:** in seven cases it stayed silent when the trainee was about to continue without a required part. This is its most serious weakness.
- **Three false approvals:** D03 (closed-valve claim), J02 (wire in the wrong terminal) and N03 (an earlier part missing). All three show a mistake that must be worked out from the text.
- **Supervisor and clarification cases:** the decision was right, but it chose no tool.
- **Native mode:** it often called a decision name, such as `correct_mistake`, as if it were a tool.

## Design changes to test next

1. Remove `should_speak` and `advance_step` from the model's reply and derive them from the decision.
2. Let the graph choose the tool for decisions that have only one sensible tool.
3. Keep the spoken text in one place, not in both `response` and the tool arguments.

These need a new held-out set, because this one has now been studied.
