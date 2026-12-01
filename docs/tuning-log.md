# Landmark tuning log

Real held-out numbers are blocked. `model/training/real_landmarks.csv` is not in this repo, and it is not elsewhere on this machine. The scores below are the project's synthetic templates, 200 noisy draws each. They are not camera accuracy. No rule threshold was changed, because a change is kept only when a held-out recording shows better recall and no rise in false triggers.

False trigger here means the predicted pose sends a key and is not the true label. A miss that falls through to no-gesture does not count.

## Iteration 0 — rules before C-hand removal

Port of `poseFromLandmarks` as it was, including the C-hand rule. Synthetic template recall:

| Label | Same label | Other landings |
| --- | --- | --- |
| POINT_UP | 200/200 | |
| POINT_DOWN | 200/200 | |
| THUMBS_UP | 200/200 | |
| OPEN_PALM | 200/200 | |
| FIST | 109/200 | thumbs up 69, idle 22 |
| removed pose | 180/200 | thumbs up 16, idle 4 |
| THUMB_LEFT | 130/200 | thumbs up 61, point down 5, idle 4 |
| THUMB_RIGHT | 131/200 | idle 69 |
| NO_GESTURE | 72/200 | removed pose 59, thumbs up 37, fist 17, point down 14, open palm 1 |

`tools/check_rules.py` did not exist. The claimed live edits (sideways thumb `abs(dx) > 0.5` and `abs(dx) > abs(dy) * 0.75`, thumbs-up margin 0.35, open palm must point up, point-down ignoring the middle finger) are not in `main.cpp`.

## Iteration 1 — remove C-hand

C-hand is gone from the rules, the 8-class landmark MLP, and the firmware enum. Same synthetic draw seed as iteration 0:

| Label | Same label | Other landings |
| --- | --- | --- |
| POINT_UP | 200/200 | |
| POINT_DOWN | 200/200 | |
| THUMBS_UP | 200/200 | |
| OPEN_PALM | 200/200 | |
| FIST | 109/200 | thumbs up 69, idle 22 |
| THUMB_LEFT | 138/200 | thumbs up 59, point down 2, idle 1 |
| THUMB_RIGHT | 128/200 | idle 72 |
| NO_GESTURE | 102/200 | fist 48, thumbs up 41, point down 9 |

The old C-hand template, which is no longer a class, lands on fist 148/200, idle 38, thumbs up 12, thumb left 2. The fixed C example in `tools/hand_gestures.py` is now a fist. Fist still sends M, so that shape would send M instead of C.

On synthetic noise labeled no-gesture, fist guesses rose from 17 to 48 because the C-hand rule no longer absorbs them. That is not a real false-trigger rate. Thresholds were left alone.

## Stop

No further iterations. The 90% recall and 2% false-trigger targets need held-out recordings, split by session, from `python tools/eval_landmarks.py`.
