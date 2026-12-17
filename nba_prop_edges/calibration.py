"""Map the model's raw hit rate to how often lines actually hit (isotonic fit on the backtest).

Refit with: python -m nba_prop_edges.calibration  (reads reports/backtest/bets.json)
"""
import bisect
import json
import os

PATH = os.path.join(os.path.dirname(__file__), "calibration.json")


def fit(pairs):
    """Pool-adjacent-violators: monotone map from raw p to observed hit rate."""
    pairs = sorted(pairs)
    blocks = []  # [sum_x, sum_y, n]
    for x, y in pairs:
        blocks.append([x, y, 1])
        while len(blocks) > 1 and blocks[-2][1] / blocks[-2][2] >= blocks[-1][1] / blocks[-1][2]:
            a = blocks.pop()
            blocks[-1] = [blocks[-1][0] + a[0], blocks[-1][1] + a[1], blocks[-1][2] + a[2]]
    # merge thin blocks (fewer than 25 lines) into a neighbour so the ends aren't overfit
    i = 0
    while i < len(blocks) and len(blocks) > 1:
        if blocks[i][2] < 25:
            j = i + 1 if i + 1 < len(blocks) else i - 1
            lo, hi = min(i, j), max(i, j)
            blocks[lo] = [blocks[lo][k] + blocks[hi][k] for k in range(3)]
            del blocks[hi]
            i = max(lo - 1, 0)
        else:
            i += 1
    return [(round(b[0] / b[2], 4), round(b[1] / b[2], 4)) for b in blocks]


_table = None


def calibrate(p):
    global _table
    if p is None:
        return None
    if _table is None:
        _table = json.load(open(PATH)) if os.path.exists(PATH) else []
    if not _table:
        return p
    return min(0.93, max(0.03, _interp(p)))


def _interp(p):
    xs = [t[0] for t in _table]
    i = bisect.bisect_left(xs, p)
    if i == 0:
        return _table[0][1]
    if i >= len(xs):
        return _table[-1][1]
    (x0, y0), (x1, y1) = _table[i - 1], _table[i]
    return y0 + (y1 - y0) * (p - x0) / (x1 - x0) if x1 > x0 else y1


if __name__ == "__main__":
    bets = json.load(open("reports/backtest/bets.json"))
    table = fit([(b["hit"], 1.0 if b["won"] else 0.0) for b in bets])
    json.dump(table, open(PATH, "w"))
    for x, y in table:
        print(f"{x:.2f} -> {y:.2f}")
