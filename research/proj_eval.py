"""Compare probability models on every player-game, at Kalshi-style ladder lines.

python -m research.proj_eval [--grid]
Uses only box scores (no prices), so it measures how good the probabilities are.
"""
import collections, datetime as dt, json, math, sys, itertools
from nba_prop_edges import espn
from nba_prop_edges import projection as pj
from nba_prop_edges.calibration import calibrate

LADDER = {"pts": [9.5, 14.5, 19.5, 24.5, 29.5, 34.5], "reb": [3.5, 5.5, 7.5, 9.5, 11.5, 13.5],
          "ast": [1.5, 3.5, 5.5, 7.5, 9.5], "threes": [0.5, 1.5, 2.5, 3.5, 4.5],
          "stl": [0.5, 1.5, 2.5], "blk": [0.5, 1.5, 2.5]}
START, SPLIT, END = dt.date(2026, 11, 10), dt.date(2026, 12, 1), dt.date(2026, 12, 17)


def load():
    return espn.season_logs(dt.date(2026, 10, 20), END, log=lambda *_: None)


def rows_for(logs, params):
    """Yield (date, stat, line, pA, pB, won) for each eligible player-game and ladder line."""
    by_date = collections.defaultdict(list)
    for r in logs:
        by_date[r["date"]].append(r)
    dates = sorted(d for d in by_date if START.isoformat() <= d <= END.isoformat())
    out = []
    for d in dates:
        before = [r for r in logs if r["date"] < d]
        ctx = pj.Context(before)
        for r in by_date[d]:
            g = ctx.by_player.get(r["player_id"], [])
            if len(g) < 5 or sum(x["min"] for x in g[-5:]) / 5 < 15:
                continue
            pos = r["pos"] if r["pos"] in pj.POS else "F"
            mu, mins = pj.project(g, pos, r["opp"], ctx, params)
            last = g[-30:]
            for s, lines in LADDER.items():
                for L in lines:
                    pa = sum(x[s] > L for x in last) / len(last)
                    pb = pj.p_over(mu[s], L, params["r"][s])
                    out.append((d, s, L, pa, pb, r[s] > L))
    return out


def ll(p, y):
    p = min(max(p, 0.02), 0.98)
    return -math.log(p if y else 1 - p)


def score(rows, idx):
    if not rows:
        return float("nan"), float("nan")
    return (sum(ll(r[idx], r[5]) for r in rows) / len(rows),
            sum((r[idx] - r[5]) ** 2 for r in rows) / len(rows))


def report(rows, label=""):
    mk = [r for r in rows if 0.1 <= r[3] <= 0.9]  # the part of the ladder markets actually trade
    print(f"\n== {label} ({len(rows)} lines, {len(mk)} in 10-90% range)")
    print(f"{'stat':7} {'n':>6} {'A logloss':>10} {'B logloss':>10} {'A brier':>8} {'B brier':>8}")
    for s in list(LADDER) + ["ALL"]:
        rs = [r for r in mk if s == "ALL" or r[1] == s]
        a, ab = score(rs, 3); b, bb = score(rs, 4)
        print(f"{s:7} {len(rs):6} {a:10.4f} {b:10.4f} {ab:8.4f} {bb:8.4f}")
    print("calibration (B): predicted -> actual")
    bk = collections.defaultdict(list)
    for r in mk:
        bk[min(int(r[4] * 10), 9)].append(r[5])
    for k in sorted(bk):
        print(f"  {k*10:2}-{k*10+10}%: n={len(bk[k]):5}  actual {sum(bk[k])/len(bk[k])*100:5.1f}%")
    print("calibration (A): predicted -> actual")
    bk = collections.defaultdict(list)
    for r in mk:
        bk[min(int(r[3] * 10), 9)].append(r[5])
    for k in sorted(bk):
        print(f"  {k*10:2}-{k*10+10}%: n={len(bk[k]):5}  actual {sum(bk[k])/len(bk[k])*100:5.1f}%")


if __name__ == "__main__":
    logs = load()
    rows = rows_for(logs, pj.P)
    report([r for r in rows if r[0] < SPLIT.isoformat()], "train (Nov 10-30)")
    report([r for r in rows if r[0] >= SPLIT.isoformat()], "test (Dec 1-17)")
