# Architecture

Someone watching TikTok on a laptop should change the video without touching the keyboard. The closed loop that must stay on the ESP32 is: sense the hand, classify the pose, decide once, and emit one HID key.

```
OV3660  →  frame in PSRAM  →  64×64 gray preprocess
        →  on-device CNN  (standalone deployment path)
        →  optional landmark MLP if the training bridge sends 42 features
        →  threshold, neutral latch, cooldown
        →  BLE HID  Up / Down / L / Space
        →  focused TikTok window
```

## No laptop inference (deployment)

The board can classify and send keys with **only** USB power and Bluetooth. That path uses the on-device CNN. The serial bridge and MediaPipe hand tracker are for training, preview, and optional landmark assist—they are not required for the graded closed loop.

## Why this model

**CNN path:** three stride-2 3×3 convolutions (16 → 32 → 48), four-quadrant pool, 5-way head. Weights stored int8, expanded to float in PSRAM. Float vs int8 held-out accuracy is the deployment-optimization baseline.

**Landmark path (optional):** 42 wrist-normalized features → tiny MLP on the ESP32. Used when the class hand tracker is connected because thumbs-up / index-up separate more cleanly.

**Usability baseline:** same TikTok tasks with a physical keyboard vs gestures (`evaluation/user_study/`).

## What can go wrong

- Point-up and thumbs-up can look alike in a 64×64 crop.
- Bright windows can wash out the gray frame.
- Windows may drop BLE HID after a board reset; reconnect **Touchless Keys**.
- TikTok ignores keys when its window is not focused.
- Until real weights are flashed, `kModelTrained` / landmark trained flags keep keys off.
