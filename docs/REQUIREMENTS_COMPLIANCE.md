# ECE 209AS brief compliance

Mapped to `final_project_3.pdf`. Status is honest: code can satisfy a requirement, but some items still need people, meters, or a recorded demo.

## Theme

| Brief item | Status | How this project meets it |
| --- | --- | --- |
| Intelligent sensing → inference → decision → actuation on ESP32 | Met in code | Camera → preprocess → on-device model → latch → BLE HID → TikTok |
| Local, robust, low-latency edge UI (not screen-only) | Met in code | Hands-free keys; no cloud |

## Major tasks

| Task | Status | Evidence |
| --- | --- | --- |
| 1. Functional prototype | Met in code | Flashed Freenove ESP32-S3 + live TikTok keys |
| 2. Measure system performance | Partial | Held-out accuracy in `model/deployment/`; latency via serial; RAM/flash via PlatformIO + status JSON; **power table still empty** |
| 3. ML deployment optimizations | Met in code | 64×64 gray, int8 weights, stride-2 conv / tiny MLP, latch + cooldown |
| 4. User study ≥ 5 participants | Not done | Protocol in `evaluation/user_study/`; `responses.csv` has no sessions yet |
| 5. Insights from tech + user eval | Not done | Needs completed metrics + study |

## Closed loop (required)

`sensor → preprocess → ML inference → decision → actuation → feedback`

| Stage | On ESP32? | Notes |
| --- | --- | --- |
| Sensor | Yes | OV3660 camera |
| Preprocess | Yes | JPEG/RGB → 64×64 gray (and optional landmark features from bridge) |
| ML inference | Yes | **CNN always available standalone**; landmark MLP if bridge sends points |
| Decision | Yes | Threshold, neutral latch, cooldown |
| Actuation | Yes | BLE HID Up / Down / L / Space |
| Feedback | Yes | TikTok video change / like / pause; LED blink |

**No laptop / cloud inference (deployment rule):** unplug the serial bridge and the board still classifies with the on-device CNN and can send BLE keys. The laptop bridge is optional assist (preview + landmark features) and for training photos—not required for the closed loop.

## Core prototype checklist

| Requirement | Status |
| --- | --- |
| ≥1 sensing modality (vision / gesture) | Met |
| ≥1 learned model (classification) | Met — CNN `gestures` + landmark MLP `landmark_gestures` |
| ≥1 actuation / output | Met — BLE keyboard → TikTok |
| Real ESP32 deployment, no laptop/cloud inference | Met when running CNN standalone |
| Live or recorded end-to-end demo | Live works; **YouTube upload still required for final** |

## Evaluation

| Requirement | Status |
| --- | --- |
| Technical: accuracy | Met — see `metrics.json` / `landmark_metrics.json` |
| Technical: latency | Scaffold ready — `evaluation/latency/`; collect from live `inference_us` |
| Technical: memory / flash | Met at build — update `evaluation/memory_power/build_notes.md` after each flash |
| Technical: energy / power | **Not done** — fill USB meter table in `evaluation/memory_power/README.md` |
| Usability study ≥ 5 | **Not done** — run `evaluation/user_study/protocol.md` |
| Baseline | Met in design — keyboard vs gesture (study); float32 vs int8 (`metrics.json`) |

## Final notes from brief (disallowed patterns)

| Disallowed | Our project |
| --- | --- |
| Laptop / cloud inference as the deployment | Avoided for standalone CNN path |
| Software-only chatbot, no physical sensing | N/A — camera |
| No realistic action/output | N/A — TikTok keys |
| Classification only with no consequential action | N/A — each accepted pose taps a key |
| No baseline | Keyboard + float/int8 baselines defined |

## Milestone deliverables (team still owns slides / video)

| Milestone | Code/data ready? | Team must still |
| --- | --- | --- |
| Idea | Story in README / milestones | Slides + team ID |
| Midterm | Sensing, on-device model, one key, accuracy file | Slides, bottleneck story, study plan talk |
| Demo | Live system | In-class demo |
| Final | Architecture + metrics files | 10 min talk, **YouTube link**, n≥5 results, power numbers, failure cases from real runs |

## What to finish before calling the brief “done”

1. Run the user study with **at least 5** people; fill `evaluation/user_study/responses.csv`.
2. Measure USB power; fill the table in `evaluation/memory_power/README.md`.
3. Record / upload the final demo to YouTube.
4. Put **team ID** on every slide.
5. Prefer the **standalone CNN** story when graders ask about “no laptop inference”; mention landmark assist only as optional training/preview.
