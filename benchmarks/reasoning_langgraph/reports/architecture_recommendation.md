# Architecture recommendation (provisional)

Six models, the thinking test and the combined test are still missing, so this may change.

| Question | Answer today |
|---|---|
| Best decisions | Qwen4 35B-A3B |
| Real-time use | Gemma 4 12B, with the guard, and only if its missing-step weakness is fixed |
| Arabic and Saudi decisions | Qwen4 35B-A3B; naturalness is not rated yet |
| Tool calling | Qwen4 35B-A3B with JSON output, not native calls |
| Most memory-efficient | Unknown until the smaller models run |
| Production configuration | Not decided |
| Two-model routing | Not justified by the data yet |

**Is Qwen4 35B-A3B worth it on an RTX 4070?** For decision quality, yes so far: 11 more correct decisions of 120 than Gemma and no false approvals. For the full assistant it is unproven. It uses 10.1 GiB of graphics memory and 13.2 GiB of RAM, which leaves little room for vision and speech. Experiment 10 decides this.

## What to keep whichever model wins

- One LangGraph agent. The model proposes, and deterministic code alone advances a step.
- JSON output with a schema retry, not native tool calls.
- Derive speech and progress from the decision, not from the model's flags.
- Check for missing earlier steps in code. The completed-steps list makes this exact, and it is where Gemma fails.
- Limit the prompt cache with `--cache-ram`, because the 8 GiB default can exhaust a 32 GB PC.
