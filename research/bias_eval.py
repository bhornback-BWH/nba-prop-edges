"""Is there a consistent pricing bias on Kalshi props (e.g. longshot overs overpriced)?"""
import collections
from research.market_eval import build, FEE, SPLIT
rows = build()
def roi(rs, side):
    out = []
    for r in rs:
        if side == "yes":
            c = r["ask"] + FEE * r["ask"] * (1 - r["ask"]); out.append((1 / c - 1) if r["y"] else -1)
        else:
            pn = 1 - r["bid"]; c = pn + FEE * pn * (1 - pn); out.append((1 / c - 1) if not r["y"] else -1)
    n = len(out); m = sum(out) / n if n else 0
    sd = (sum((x - m) ** 2 for x in out) / max(n - 1, 1)) ** .5 if n else 0
    return f"n={n:5} ROI {m*100:+5.1f}% (+-{sd/max(n,1)**.5*100:4.1f})"
for label, f in [("by mid price", lambda r: min(int(r["mid"] * 10), 9)), ("by stat", lambda r: r["stat"])]:
    print("\n##", label)
    for part, rs in (("Nov", [r for r in rows if r["date"] < SPLIT]), ("Dec", [r for r in rows if r["date"] >= SPLIT])):
        g = collections.defaultdict(list)
        for r in rs: g[f(r)].append(r)
        for k in sorted(g):
            act = sum(r["y"] for r in g[k]) / len(g[k]); mid = sum(r["mid"] for r in g[k]) / len(g[k])
            print(f"{part} {str(k):7} mid {mid*100:4.1f}c actual {act*100:4.1f}%  YES {roi(g[k],'yes')}  NO {roi(g[k],'no')}")
