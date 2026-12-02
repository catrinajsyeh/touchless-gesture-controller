import csv, sys, collections
from pathlib import Path
from check_rules import pose_from_features as pose

N = int(sys.argv[1]) if len(sys.argv) > 1 else 2
runs = collections.defaultdict(list)
for r in csv.reader(open(Path(__file__).resolve().parent.parent / "model/training/trace.csv")):
    runs[r[0]].append((int(r[2]), [float(v) for v in r[3:]]))

for tag, rows in runs.items():
    fires, cur, n, armed = collections.Counter(), None, 0, True
    for hand, f in rows:
        p = pose(f) if hand else "NO_GESTURE"
        if p in ("NO_GESTURE", "FIST"):
            cur, n, armed = None, 0, True
            continue
        n = n + 1 if p == cur else 1
        cur = p
        if armed and n >= N:
            fires[p] += 1; armed = False
    good = fires.pop(tag, 0)
    print(f"{tag:12s} N={N} correct={good:2d} wrong={sum(fires.values()):2d} {dict(fires)}")
