# Course requirements

Mapped to ECE 209AS `final_project_3.pdf`. See also `docs/REQUIREMENTS_COMPLIANCE.md`.

| Requirement | How this project meets it | Still open |
| --- | --- | --- |
| Closed loop on ESP32: sense → preprocess → infer → decide → act → feedback | OV3660 → 64×64 gray → on-device CNN (or landmark MLP) → latch → BLE HID → TikTok | — |
| ≥1 real sensing modality | Vision / gesture recognition | — |
| Learned model on ESP32, **no laptop/cloud inference** | CNN in `gesture_classifier.cpp` runs standalone. Landmark MLP also on-device; laptop MediaPipe is optional assist only. | Demo standalone path if asked |
| Real actuation | HID Up / Down / L / Space to focused TikTok | — |
| Technical evaluation | Accuracy in `model/deployment/`; latency from serial; RAM/flash from build + status JSON | Power meter readings |
| Usability evaluation, ≥5 participants | `evaluation/user_study/` | Run sessions; fill `responses.csv` |
| Baseline | Keyboard vs gesture (study); float32 vs int8 in `metrics.json` | Study numbers |
| Deployment optimization | 64×64, int8 weights, small CNN / MLP, confidence deadband, one-shot latch | — |
| Idea / midterm / demo / final | `docs/milestones.md` | Team ID, YouTube, final slides |

Do not invent user-study or power numbers. Measure them, then commit the filled files.
