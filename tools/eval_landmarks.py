"""Compare landmark rules, the quantized MLP, and the firmware's combination.

The combination matches firmware/src/main.cpp: a rule pose replaces the MLP
at confidence 0.92. If the rules return idle, only POINT_UP with MLP
confidence >= 0.35 is kept. Every other MLP guess becomes NO_GESTURE.

The MLP forward pass quantizes the saved float weights the same way
train_landmarks.py does, then applies them like LandmarkClassifier::classify.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.check_rules import (  # noqa: E402
    CSV_PATH,
    LABELS,
    evaluate,
    format_report,
    held_out_mask,
    load_rows,
    pose_from_features,
    rules_on,
)

NPZ_PATH = ROOT / "model" / "deployment" / "landmark_weights.npz"
POINT_UP_FIRE = 0.35


def quantize(weights):
    scale = float(np.max(np.abs(weights)) / 127.0) or 1.0
    quantized = np.clip(np.round(weights / scale), -127, 127).astype(np.float32)
    return quantized, scale


def mlp_probs(features, w1, b1, w2, b2):
    qw1, s1 = quantize(w1)
    qb1, sb1 = quantize(b1)
    qw2, s2 = quantize(w2)
    qb2, sb2 = quantize(b2)
    hidden = np.maximum(features @ (qw1 * s1) + qb1 * sb1, 0.0)
    logits = hidden @ (qw2 * s2) + qb2 * sb2
    logits = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(logits)
    return exp / exp.sum(axis=1, keepdims=True)


def combine(features, probs, names):
    """One prediction per row, using the live landmark branch in main.cpp."""
    predicted = []
    names = list(names)
    for row, scores in zip(features, probs):
        pose = pose_from_features(row)
        if pose != "NO_GESTURE":
            predicted.append(pose)
            continue
        best = int(np.argmax(scores))
        if names[best] == "POINT_UP" and float(scores[best]) >= POINT_UP_FIRE:
            predicted.append("POINT_UP")
        else:
            predicted.append("NO_GESTURE")
    return np.array(predicted)


def main():
    if not CSV_PATH.exists():
        print(f"No landmark CSV at {CSV_PATH}.")
        print("Record raw rows with the bridge, one label at a time:")
        print("  RECORD_LABEL=POINT_UP python tools/serial_bridge.py COMx")
        return 2
    if not NPZ_PATH.exists():
        print(f"Missing weights {NPZ_PATH}. Run python model/training/train_landmarks.py")
        return 2
    labels, features, ignored = load_rows(CSV_PATH)
    pack = np.load(NPZ_PATH, allow_pickle=True)
    names = [str(name) for name in pack["labels"]]
    if names != LABELS:
        print(f"Weight labels {names} do not match firmware order {LABELS}.")
        return 2
    held = held_out_mask(labels)
    truth = labels[held]
    held_features = features[held]
    probs = mlp_probs(held_features, pack["w1"], pack["b1"], pack["w2"], pack["b2"])
    mlp_pred = np.array(names)[np.argmax(probs, axis=1)]
    print(f"loaded {len(labels)} rows, ignored {ignored} C_HAND rows, held out {int(held.sum())}")
    print(format_report("rules", evaluate(truth, rules_on(held_features))))
    print(format_report("mlp", evaluate(truth, mlp_pred)))
    print(format_report("rules then mlp, as on the board", evaluate(truth, combine(held_features, probs, names))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
