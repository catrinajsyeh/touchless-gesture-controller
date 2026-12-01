import csv, math, collections
from pathlib import Path

CSV = Path(__file__).resolve().parent.parent / "model" / "training" / "real_landmarks.csv"

def X(f, i): return f[2 * i]
def Y(f, i): return f[2 * i + 1]
def wrist(f, i): return math.hypot(X(f, i), Y(f, i))
def dist(f, a, b): return math.hypot(X(f, a) - X(f, b), Y(f, a) - Y(f, b))

def ext(f, tip, pip, mcp):
    return wrist(f, tip) > wrist(f, pip) * 1.12 and dist(f, tip, mcp) > dist(f, pip, mcp)

def pose(f):
    index, middle = ext(f, 8, 6, 5), ext(f, 12, 10, 9)
    ring, pinky = ext(f, 16, 14, 13), ext(f, 20, 18, 17)
    thumb = ext(f, 4, 3, 2)
    if index and middle and ring and pinky and Y(f, 12) < Y(f, 9): return "OPEN_PALM"
    other_y = min(Y(f, 8), Y(f, 12), Y(f, 16), Y(f, 20))
    thumb_highest = Y(f, 4) < other_y - 0.35
    thumb_raised = Y(f, 4) < Y(f, 3) and Y(f, 4) < Y(f, 2)
    if index and not ring and not pinky and Y(f, 8) > Y(f, 5) + 0.05: return "POINT_DOWN"
    if thumb_highest and thumb_raised and abs(Y(f, 4)) > abs(X(f, 4)) + 0.3 and not (index and middle): return "THUMBS_UP"
    folded = not middle and not ring and not pinky
    if folded and not index and thumb:
        dx, dy = X(f, 4), Y(f, 4)
        if abs(dx) > 0.5 and abs(dx) > abs(dy) * 0.75:
            return "THUMB_LEFT" if dx < 0 else "THUMB_RIGHT"
    if index and folded and Y(f, 8) < Y(f, 5) - 0.05: return "POINT_UP"
    gap = dist(f, 4, 8)
    knuckles = wrist(f, 5) > 0.15
    if folded and not index and knuckles and not thumb and gap < 0.45: return "FIST"
    return "NONE"

stats = collections.defaultdict(collections.Counter)
for r in csv.reader(open(CSV)):
    if len(r) == 43:
        stats[r[0]][pose([float(v) for v in r[1:]])] += 1

for label, c in sorted(stats.items()):
    total = sum(c.values())
    ok = c[label]
    print(f"{label:12s} {ok}/{total} correct ({100*ok//total}%)  ->", dict(c.most_common()))

import statistics as st
rows = [(r[0], [float(v) for v in r[1:]]) for r in csv.reader(open(CSV)) if len(r) == 43]
for lab in ("THUMBS_UP", "FIST", "THUMB_LEFT", "THUMB_RIGHT"):
    d = [wrist(f, 4) for l, f in rows if l == lab]
    v = [abs(Y(f, 4)) - abs(X(f, 4)) for l, f in rows if l == lab]
    print(lab, "thumb dist median", round(st.median(d), 2), "| vertical-minus-horizontal median", round(st.median(v), 2))

for l, f in rows:
    if l == "POINT_DOWN" and pose(f) != "POINT_DOWN":
        print(pose(f), [int(ext(f, *t)) for t in ((8,6,5),(12,10,9),(16,14,13),(20,18,17),(4,3,2))], round(Y(f, 8) - Y(f, 5), 2))

def thumb_info(f):
    oy = min(Y(f, 8), Y(f, 12), Y(f, 16), Y(f, 20))
    return (int(ext(f, 4, 3, 2)), round(Y(f, 4) - oy, 2), round(X(f, 4), 2), round(Y(f, 4), 2))

for lab in ("THUMBS_UP", "FIST", "THUMB_LEFT"):
    sel = [thumb_info(f) for l, f in rows if l == lab and pose(f) == "THUMBS_UP"][:6]
    print(lab, "read as THUMBS_UP:", sel)
