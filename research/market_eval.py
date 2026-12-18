"""Model vs Kalshi's pre-game prices: is the model adding information, and what betting rule pays?

python -m research.market_eval
"""
import collections, datetime as dt, json, math, os, sys
from nba_prop_edges import espn, projection as pj
from nba_prop_edges.model import norm_name

FEE = 0.07
SPLIT = "2026-12-01"


def logit(p): p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))
def sig(x): return 1 / (1 + math.exp(-x))
def ll(p, y): p = min(max(p, 0.01), 0.99); return -math.log(p if y else 1 - p)


def build(params=pj.P):
    hist = json.load(open(os.path.join(espn.CACHE, "kalshi", "hist.json")))
    logs = espn.season_logs(dt.date(2026, 10, 20), dt.date(2026, 12, 17), log=lambda *_: None)
    by_date = collections.defaultdict(list)
    for r in logs:
        by_date[r["date"]].append(r)
    hd = collections.defaultdict(list)
    for h in hist:
        hd[h["date"]].append(h)
    rows = []
    for d in sorted(hd):
        if d < "2026-11-03":
            continue
        before = [r for r in logs if r["date"] < d]
        ctx = pj.Context(before)
        today = {norm_name(r["name"]): r for r in by_date.get(d, [])}
        cache = {}
        for h in hd[d]:
            r = today.get(norm_name(h["player"]))
            if not r or h["result"] not in ("yes", "no"):
                continue  # didn't play (live app drops Out players) or unresolved
            g = ctx.by_player.get(r["player_id"], [])
            if len(g) < 5:
                continue
            if r["player_id"] not in cache:
                pos = r["pos"] if r["pos"] in pj.POS else "F"
                cache[r["player_id"]] = pj.project(g, pos, r["opp"], ctx, params)[0]
            mu = cache[r["player_id"]]
            p = pj.p_over(mu[h["stat"]], h["line"], params["r"][h["stat"]])
            last = g[-30:]
            pa = sum(x[h["stat"]] > h["line"] for x in last) / len(last)
            ask, bid = h["ask"], h["bid"]
            if not (0.02 <= ask <= 0.98) or bid <= 0 or ask - bid > 0.10:
                continue  # no real two-sided market
            rows.append({"date": d, "stat": h["stat"], "player": h["player"], "line": h["line"],
                         "p": p, "pa": pa, "ask": ask, "bid": bid, "mid": (ask + bid) / 2,
                         "y": h["result"] == "yes", "vol": h.get("vol_pre", 0)})
    return rows


def blend(r, w):
    return sig(w * logit(r["p"]) + (1 - w) * logit(r["mid"]))


def bets(rows, w, th, side="both", min_vol=0):
    out = []
    for r in rows:
        if r["vol"] < min_vol:
            continue
        q = blend(r, w)
        # buy YES at ask
        cy = r["ask"] + FEE * r["ask"] * (1 - r["ask"])
        if side in ("both", "yes") and q - cy >= th:
            out.append((r, "yes", cy, q, (1 / cy - 1) if r["y"] else -1.0))
        # buy NO at 1 - bid
        pn = 1 - r["bid"]
        cn = pn + FEE * pn * (1 - pn)
        if side in ("both", "no") and (1 - q) - cn >= th:
            out.append((r, "no", cn, 1 - q, (1 / cn - 1) if not r["y"] else -1.0))
    return out


def summ(bs):
    if not bs:
        return "0 bets"
    n = len(bs); wins = sum(b[4] > 0 for b in bs); roi = sum(b[4] for b in bs) / n
    # $1 flat bets; std error of ROI
    m = roi; sd = (sum((b[4] - m) ** 2 for b in bs) / max(n - 1, 1)) ** .5
    return f"{n:5} bets  win {wins/n*100:5.1f}%  model {sum(b[3] for b in bs)/n*100:5.1f}%  avg cost {sum(b[2] for b in bs)/n*100:4.1f}c  ROI {roi*100:+5.1f}% (+-{sd/n**.5*100:.1f})"


if __name__ == "__main__":
    rows = build()
    tr = [r for r in rows if r["date"] < SPLIT]; te = [r for r in rows if r["date"] >= SPLIT]
    print(len(rows), "priced lines;", len(tr), "train (Nov),", len(te), "test (Dec)")
    for name, part in (("train", tr), ("test", te)):
        print(f"\n== {name}: log loss (lower is better)")
        print(f"  market mid {sum(ll(r['mid'], r['y']) for r in part)/len(part):.4f}")
        print(f"  old model  {sum(ll(r['pa'], r['y']) for r in part)/len(part):.4f}")
        for w in (0, .1, .2, .3, .4, .5, .7, 1):
            print(f"  blend w={w:.1f} {sum(ll(blend(r, w), r['y']) for r in part)/len(part):.4f}")
    for w in (0.2, 0.3, 0.5, 1.0):
        for th in (0.02, 0.04, 0.06, 0.08, 0.10):
            for side in ("yes", "no"):
                print(f"w={w} th={th:.2f} {side:3}  train {summ(bets(tr, w, th, side))}  ||  test {summ(bets(te, w, th, side))}")
