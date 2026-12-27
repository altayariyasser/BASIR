# Architecture recommendation

```mermaid
flowchart LR
  A[Camera, speech, session state] --> B{Clear verifier result?}
  B -->|mistake or in progress| C[Rules]
  B -->|question, conflict, unclear| D[Language model]
  B -->|looks correct| E[Model checks the approval]
  E --> F[Guard]
  C --> F
  D --> F
  F --> G[Speaking policy]
  G --> H[Prepared phrase or live voice]
```

The approval check by the model is a proposed change. **It has not been tested.** In the tested version, rules approve clear cases on their own.

## Why rules first

<!--T:conversations-->

| Setup | Conversations fully right | 95% interval | Turns right | Wrong approvals before / after guard | Correction recognised | Model calls | Mean time per turn |
|---|---|---|---|---|---|---|---|
| Rules only, no model | 38/64 | 47–70% | 264/302 | 2/222 / 2/222 | 30/32 | 0 | 0.00 s |
| Qwen4 35B-A3B, model on every turn | 51/64 | 68–88% | 284/302 | 1/222 / 0/222 | 29/32 | 302 | 1.47 s |
| Qwen4 35B-A3B, rules first, model when needed | 58/64 | 81–96% | 294/302 | 2/222 / 2/222 | 31/32 | 39 | 0.21 s |
| Gemma 4 12B, model on every turn | 49/64 | 65–85% | 275/302 | 3/222 / 0/222 | 24/32 | 302 | 0.93 s |
| Gemma 4 12B, rules first, model when needed | 57/64 | 79–95% | 294/302 | 5/222 / 2/222 | 31/32 | 39 | 0.13 s |
| Qwen3.5 9B, model on every turn | 11/64 | 10–28% | 184/302 | 11/222 / 0/222 | 4/32 | 302 | 1.17 s |
| Qwen3.5 9B, rules first, model when needed | 52/64 | 70–89% | 289/302 | 2/222 / 2/222 | 30/32 | 39 | 0.16 s |

<!--/T-->

- The model is called on 39 of 302 turns instead of all of them.
- The rules never forget earlier steps and never repeat a correction too soon, which were the main model errors.
- The rules cannot answer questions. Alone they handle only 38 of 64 conversations.

**The comparison favours the rules.** The same author wrote the rules and the conversations, and rules act on the same verifier fields that define the right answer. Expect a smaller gain with real users.

## Why the approval needs a second check

The guard checks confidence, stability, earlier steps and the verifier's result. It cannot notice that the verifier itself is wrong. In conversations 30 and 32 the camera text showed a wrong part while the verifier reported "correct" with 0.84 confidence. The rules approved both. With a model on every turn, neither was approved.

## Fixed rules for the design

- The model proposes. Only code records a step as complete.
- JSON output with a fixed schema, not native tool calls. Code picks the tool from the decision.
- Speech follows from the decision and the timing rules, not from a flag set by the model.
- Keep the fixed instructions first in the prompt so that they can be reused.
- One language model. A second one is not justified by the results and would not fit in memory.
