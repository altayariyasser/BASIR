# Optimization report: Qwen4 35B-A3B on 12 GB

**Use the baseline settings with a larger batch.** On a new prompt this cut the first token from 1.48 s to 1.00 s for about 0.5 GiB more RAM and no extra graphics memory.

```bash
llama-server -m Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf -c 8192 -np 1 --jinja \
  --load-mode none --fit-target 1536 -b 2048 -ub 2048 --cache-ram 0
```

This combination was tested only in the short comparison below. The full benchmark ran with the baseline settings.

<!--T:sweep-->

| Setting | First token, new prompt | Full decision, new prompt | First token, cached | Full decision, cached | Tokens/s | Graphics memory added, GiB | RAM added, GiB | Lowest free RAM, GiB |
|---|---|---|---|---|---|---|---|---|
| Baseline: 1.5 GB of graphics memory kept free | 1.48 s | 2.99 s | 0.44 s | 1.99 s | 57 | 9.5 | 13.3 | 11.7 |
| 0.5 GB kept free | 1.39 s | 2.64 s | 0.41 s | 1.76 s | 59 | 10.5 | 12.3 | 12.7 |
| 3 GB kept free | 1.64 s | 3.24 s | 0.47 s | 2.14 s | 53 | 8.0 | 15.0 | 10.1 |
| All experts on the processor | 2.30 s | 4.08 s | 0.64 s | 2.37 s | 46 | 3.2 | 19.6 | 5.4 |
| Compressed context (q8 KV) | 1.48 s | 2.85 s | 0.44 s | 1.83 s | 57 | 9.5 | 13.3 | 11.8 |
| 8 processor threads | 1.49 s | 2.96 s | 0.43 s | 2.00 s | 57 | 9.5 | 13.3 | 11.7 |
| Batch and micro-batch 2048 | 1.00 s | 2.23 s | 0.45 s | 1.95 s | 56 | 9.5 | 13.8 | 11.3 |
| 1 GiB prompt cache in RAM | 1.50 s | 2.98 s | 0.44 s | 1.98 s | 57 | 9.5 | 14.2 | 10.9 |

<!--/T-->

Each setting ran once on 10 development scenarios (6 turns for the conversation). Differences of a few percent are noise.

- **Keep the fixed instructions at the start of the prompt.** This matters more than any flag: reusing them cuts the first token from 1.5 s to 0.44 s.
- **Do not go below 1.5 GB of free graphics memory.** 0.5 GB was a little faster and worked here, but keeping 1 GB free failed in 2 of 5 earlier starts.
- **Keeping 3 GB free leaves room for vision and speech** and costs about 8% in total response time.
- **All experts on the processor** needs only 3.2 GiB of graphics memory but about 20 GiB of RAM, which left 5.4 GiB free with nothing else loaded.
- **Compressed context, 8 threads and a 1 GiB prompt cache** made no clear difference.
- **Default loading is unsafe on 32 GB.** It ran out of RAM and the memory watchdog stopped it. `--load-mode none` fixed this.
