# BASIR · بصير
Arabic and English voice coaching for hands-on assembly. A trainee can ask “خلصت؟” and the coach checks the visible result before advancing. It can request a clearer view, explain a known mistake and check the fix.

[Walkthrough, architecture, dataset review and five-day plan](DESIGN.md)

**Stage** · Research and model selection. The app is in design. No safety certification or verification of hidden mechanical conditions.

## Benchmark results
Measured RTX 4070 scores are in the [desktop benchmark report](benchmarks/desktop_4070/README.md). Laptop scores are kept separately. Rank by false approvals first, then useful feedback, delay and memory within each device.

| Engine | Starting point | Alternatives | Test |
|---|---|---|---|
| Visual features | DINOv2 Small | DINOv2 Base, MobileNetV3 Large | Held-out assembly state macro F1 |
| Verification | MLP | Linear classifier, temporal voting | False approvals, missed errors and delay |
| Speech input | Qwen3-ASR 0.6B | Whisper small, base | Arabic and English word error rate and command accuracy |
| Voice output | SILMA TTS | Piper bilingual voice pair, approved recordings | Listener comprehension, pronunciation and time to audio |
| Manual search | Qwen3-Embedding 0.6B | multilingual E5 small, BM25 | Recall@1 and @5 on bilingual questions |
| Visual reasoning | Qwen3-VL 4B | Qwen3-VL 8B, Qwen3.5 9B | Correct, wrong, missing and obscured views plus misleading claims |

## Deployment target
Run inference locally on one workstation. Keep weights, raw recordings and private manuals outside Git. Use approved instructions for corrections and supervisor review for unresolved cases. Compare identical examples on the same device and label synthetic, replay and live results separately.
