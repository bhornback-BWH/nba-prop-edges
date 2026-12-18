import itertools, copy
from research.proj_eval import load, rows_for, score, SPLIT
from nba_prop_edges import projection as pj
logs = load()
def ev(params, part="train"):
    rows = rows_for(logs, params)
    rows = [r for r in rows if (r[0] < SPLIT.isoformat()) == (part == "train") and 0.1 <= r[3] <= 0.9]
    return score(rows, 4)[0], rows
best = None
for hm, hr, m0, b in itertools.product([3, 6, 10], [10, 20, 40], [60, 120, 250], [0, 0.5, 1.0]):
    p = copy.deepcopy(pj.P); p.update(hl_min=hm, hl_rate=hr, m0=m0, beta=b)
    s, _ = ev(p)
    if not best or s < best[0]: best = (s, p)
print("best structural", best[0], {k: best[1][k] for k in ("hl_min","hl_rate","m0","beta")})
p = best[1]
for st in pj.STATS:
    res = []
    for r in [3, 5, 8, 12, 20, 40, 100]:
        q = copy.deepcopy(p); q["r"][st] = r
        rows = rows_for(logs, q)
        rs = [x for x in rows if x[0] < SPLIT.isoformat() and x[1] == st and 0.1 <= x[3] <= 0.9]
        res.append((score(rs, 4)[0], r))
    p["r"][st] = min(res)[1]
    print(st, sorted(res)[:3])
print("FINAL", p)
print("test", ev(p, "test")[0], "baseline test", ev(pj.P, "test")[0])
