# Baselines

## System / usability baseline

Same TikTok tasks (next, previous, like, pause/play) with:

1. Physical keyboard (Up, Down, L, Space)
2. Gesture controller

Protocol: `user_study/protocol.md`. Results go in `user_study/responses.csv` after ≥5 participants.

## Deployment-optimization baseline (CNN)

From the last training export in `model/deployment/metrics.json`:

| Weights | Held-out accuracy |
| --- | --- |
| float32 | ~87.9% |
| int8 dequantized | ~87.9% |

Same test images; int8 storage is the on-device deployment choice. Re-run `model/training/train.py` after collecting more photos and refresh these numbers.
