"""Exact port of firmware/src/main.cpp poseFromLandmarks.

Feature layout matches the firmware helpers: X = f[2 * i], Y = f[2 * i + 1].
Image y grows downward, so a smaller y is higher.

This file is the Python source of the rule. tools/hand_gestures.py calls it,
and the C++ function in firmware/src/main.cpp must stay the same.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "model" / "training" / "real_landmarks.csv"

# Order matches GestureId in firmware/src/config/gesture_config.h.
LABELS = [
    "POINT_UP",
    "POINT_DOWN",
    "THUMBS_UP",
    "OPEN_PALM",
    "FIST",
    "THUMB_LEFT",
    "THUMB_RIGHT",
    "NO_GESTURE",
]
TARGETS = [name for name in LABELS if name != "NO_GESTURE"]
# Fist is recognized but does not send a key. This matches gesture_config.h.
SENDS_KEY = {name: name not in {"NO_GESTURE", "FIST"} for name in LABELS}


def pose_from_features(features) -> str:
    """Return the pose name for 42 wrist-normalized floats."""
    pts = np.asarray(features, dtype=np.float32).reshape(21, 2)

    def dist(a, b):
        return float(np.linalg.norm(pts[a] - pts[b]))

    def from_wrist(i):
        return float(np.linalg.norm(pts[i]))

    def extended(tip, pip, mcp):
        return from_wrist(tip) > from_wrist(pip) * 1.12 and dist(tip, mcp) > dist(pip, mcp)

    index = extended(8, 6, 5)
    middle = extended(12, 10, 9)
    ring = extended(16, 14, 13)
    pinky = extended(20, 18, 17)
    thumb = extended(4, 3, 2)
    if index and middle and ring and pinky and float(pts[12, 1]) < float(pts[9, 1]):
        return "OPEN_PALM"

    other_tips_y = min(float(pts[8, 1]), float(pts[12, 1]), float(pts[16, 1]), float(pts[20, 1]))
    thumb_highest = pts[4, 1] < other_tips_y - 0.35
    thumb_raised = pts[4, 1] < pts[3, 1] and pts[4, 1] < pts[2, 1]
    if index and not ring and not pinky and pts[8, 1] > pts[5, 1] + 0.05:
        return "POINT_DOWN"
    if thumb_highest and thumb_raised and abs(float(pts[4, 1])) > abs(float(pts[4, 0])) + 0.3 and not (index and middle):
        return "THUMBS_UP"

    folded = not middle and not ring and not pinky
    # A sideways thumb is farther left or right than it is up or down.
    if folded and not index and thumb:
        dx = float(pts[4, 0])
        dy = float(pts[4, 1])
        if abs(dx) > 0.5 and abs(dx) > abs(dy) * 0.75:
            return "THUMB_LEFT" if dx < 0 else "THUMB_RIGHT"
    if index and folded and pts[8, 1] < pts[5, 1] - 0.05:
        return "POINT_UP"
    if index and folded and pts[8, 1] > pts[5, 1] + 0.05:
        return "POINT_DOWN"

    gap = dist(4, 8)
    knuckles_out = from_wrist(5) > 0.15
    if folded and not index and knuckles_out and not thumb and gap < 0.45:
        return "FIST"
    return "NO_GESTURE"


def load_rows(path: Path = CSV_PATH):
    """Load LABEL + 42 features. C_HAND rows are ignored, not deleted."""
    labels = []
    features = []
    ignored = 0
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None:
            return np.array([]), np.zeros((0, 42), dtype=np.float32), 0
        for row in reader:
            if not row or row[0].startswith("#"):
                continue
            label = row[0].strip()
            if label == "LABEL":
                continue
            if label == "C_HAND":
                ignored += 1
                continue
            values = [float(item) for item in row[1:43]]
            if len(values) != 42:
                continue
            labels.append(label)
            features.append(values)
    return np.array(labels), np.asarray(features, dtype=np.float32), ignored


def held_out_mask(labels) -> np.ndarray:
    """Hold out a contiguous time block per class. Never shuffle frames.

    Two or more bursts of the same label: hold out the last burst.
    One burst: hold out its last 20% of rows, which is still the same session.
    """
    labels = list(labels)
    held = np.zeros(len(labels), dtype=bool)
    blocks = []
    start = 0
    for index in range(1, len(labels) + 1):
        if index == len(labels) or labels[index] != labels[start]:
            blocks.append((start, index, labels[start]))
            start = index
    grouped = {}
    for block in blocks:
        grouped.setdefault(block[2], []).append(block)
    for group in grouped.values():
        if len(group) >= 2:
            start, end, _ = group[-1]
            held[start:end] = True
            continue
        start, end, _ = group[0]
        cut = start + int((end - start) * 0.8)
        if cut >= end:
            cut = max(start, end - 1)
        held[cut:end] = True
    return held


def evaluate(truth, predicted):
    """Per-class recall, confusion, and key false-trigger rate.

    A false trigger is a frame whose prediction sends a key and is not the
    true label. A miss that falls through to NO_GESTURE is not a false trigger.
    """
    truth = np.asarray(truth)
    predicted = np.asarray(predicted)
    index = {name: i for i, name in enumerate(LABELS)}
    matrix = np.zeros((len(LABELS), len(LABELS)), dtype=np.int64)
    recall = {}
    for name in LABELS:
        mask = truth == name
        support = int(mask.sum())
        hits = int(np.sum(mask & (predicted == name)))
        recall[name] = None if support == 0 else hits / support
        for pred_name in predicted[mask]:
            if pred_name in index:
                matrix[index[name], index[pred_name]] += 1
    sends = np.array([SENDS_KEY.get(name, False) for name in predicted])
    false_triggers = sends & (predicted != truth)
    rate = float(false_triggers.mean()) if len(truth) else 0.0
    return {"recall": recall, "confusion": matrix, "false_trigger_rate": rate, "n": int(len(truth))}


def format_report(title, report) -> str:
    lines = [title, f"frames {report['n']}", f"false_trigger_rate {report['false_trigger_rate']:.4f}"]
    for name in LABELS:
        value = report["recall"][name]
        shown = "n/a" if value is None else f"{value:.3f}"
        lines.append(f"  {name:12} recall {shown}")
    header = "truth\\pred".ljust(12) + " ".join(name[:6].rjust(6) for name in LABELS)
    lines.append(header)
    for row, name in enumerate(LABELS):
        cells = " ".join(f"{int(report['confusion'][row, col]):6d}" for col in range(len(LABELS)))
        lines.append(f"{name[:12].ljust(12)}{cells}")
    return "\n".join(lines)


def rules_on(features):
    return np.array([pose_from_features(row) for row in features])


def main():
    if not CSV_PATH.exists():
        print(f"No landmark CSV at {CSV_PATH}.")
        print("Record raw rows with the bridge, one label at a time:")
        print("  RECORD_LABEL=POINT_UP python tools/serial_bridge.py COMx")
        print("C_HAND rows already in that file are ignored. Do not delete them.")
        return 2
    labels, features, ignored = load_rows(CSV_PATH)
    print(f"loaded {len(labels)} rows, ignored {ignored} C_HAND rows")
    held = held_out_mask(labels)
    report = evaluate(labels[held], rules_on(features[held]))
    print(format_report("rules held-out", report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
