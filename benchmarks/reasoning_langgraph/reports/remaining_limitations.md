# Remaining limitations

## Not done

- **Qwen4 with everything loaded:** four setups, not run because of low memory.
- **Human rating of the Arabic,** and of Fasee7 at 10 steps against 25.
- **The proposed approval check** by the model in the rules-first design.
- **Switching between models while running.**

## What the scores do not show

- **No computer vision was tested for accuracy.** The camera evidence is text written for the test. The vision model ran on random images to create load.
- **The scenarios are built from templates** and are cleaner than real speech and real camera output.
- **The same author wrote the scenarios, the rules and the prompt.** The rules were tuned on development cases only, but the comparison still favours them.
- **The right answer follows BASIR's own policy,** which the prompt also describes. The scores show how well a model applies that policy.
- **Intervals are wide.** Categories have only 6 to 12 cases, and Qwen4 and Gemma with rules first differ by one conversation.
- **The original 120 scenarios were studied before the new prompt was written.** That is why new held-out sets were made.

## Measurement limits

- One PC, one run per setting, normal Windows programs open.
- The settings comparison for Qwen4 used 10 scenarios once.
- The voice of the trainee in the combined test is synthetic, so recognition may be better or worse with real people and workshop noise.
- Voice A of Fasee7 was used as the default. The other two were not measured.
- Thinking was limited to 4,096 tokens, which cut off Gemma in 13 of 34 cases.
