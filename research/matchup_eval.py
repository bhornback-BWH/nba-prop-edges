"""Do overs vs bottom-10 defenses (by stat and position) beat Kalshi's prices?"""
import collections, datetime as dt, json, os
from nba_prop_edges import espn
from nba_prop_edges.model import norm_name, defense_vs_position
FEE = 0.07
hist = json.load(open(os.path.join(espn.CACHE, "kalshi", "hist.json")))
logs = espn.season_logs(dt.date(2026, 10, 20), dt.date(2026, 12, 17), log=lambda *_: None)
by_date = collections.defaultdict(list)
for r in logs: by_date[r["date"]].append(r)
res = collections.defaultdict(list)
hd = collections.defaultdict(list)
for h in hist: hd[h["date"]].append(h)
for d in sorted(hd):
    if d < "2026-11-10": continue
    before = [r for r in logs if r["date"] < d]
    today = {norm_name(r["name"]): r for r in by_date.get(d, [])}
    ranks = {}
    for h in hd[d]:
        r = today.get(norm_name(h["player"]))
        if not r or h["result"] not in ("yes", "no") or r["pos"] not in ("G", "F", "C"): continue
        if not (0.02 <= h["ask"] <= 0.98) or h["bid"] <= 0 or h["ask"] - h["bid"] > 0.10: continue
        st = h["stat"]
        if st not in ranks: ranks[st] = defense_vs_position(before, st)[1]
        rk = ranks[st].get(r["opp"], {}).get(r["pos"])
        if rk is None: continue
        tier = "bottom-10 D" if rk <= 10 else ("middle" if rk <= 20 else "top-10 D")
        c = h["ask"] + FEE * h["ask"] * (1 - h["ask"])
        y = h["result"] == "yes"
        res[(tier, "all")].append(((1 / c - 1) if y else -1, y, (h["ask"] + h["bid"]) / 2))
        res[(tier, st)].append(((1 / c - 1) if y else -1, y, (h["ask"] + h["bid"]) / 2))
for k in sorted(res):
    v = res[k]; n = len(v); m = sum(x[0] for x in v) / n
    sd = (sum((x[0] - m) ** 2 for x in v) / (n - 1)) ** .5
    print(f"{k[0]:12} {k[1]:7} n={n:6} hit {sum(x[1] for x in v)/n*100:5.1f}%  market said {sum(x[2] for x in v)/n*100:5.1f}%  over ROI {m*100:+5.1f}% (+-{sd/n**.5*100:.1f})")
