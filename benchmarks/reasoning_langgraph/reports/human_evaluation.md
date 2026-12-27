# Human evaluation

**No human scores exist yet.** Nothing in the reports claims that any model's Arabic sounds natural.

## Plan

- 30 prompts in Saudi and Standard Arabic: corrections, confirmations, questions and unclear cases.
- Three Arabic-speaking raters, each working alone.
- Seven qualities scored from 1 to 5, including naturalness, Saudi dialect, technical correctness, clarity, helpfulness and brevity.
- Model names are hidden and the order is mixed for every prompt. The key and the raw replies stay off GitHub until all ratings are in.

## Status

| Step | Status |
|---|---|
| Prompts and rating page | ready |
| Replies from Gemma 4 12B and Qwen3.5 9B | generated |
| Replies from Qwen4 35B-A3B | not generated yet |
| Rating page with all three models | waiting for Qwen4 |
| Ratings from three people | not started |

```bash
python scripts/human_package.py generate qwen4-35b-a3b
python scripts/human_package.py build                    # writes human_eval/rating_page.html, opens in any browser
python scripts/human_package.py collect rater1.json rater2.json rater3.json
```

An earlier sheet with 16 scenarios is in the Git history. It was never scored.
