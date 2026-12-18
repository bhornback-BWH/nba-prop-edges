"""Projection model: tonight's minutes x per-minute rate x opponent factor -> a full
distribution (negative binomial) for each stat, so every line gets a probability.

Why: hit rates from ~30 yes/no games are noisy (a 60% from 30 games has a +-9% error bar),
and the noise is what made the old model overconfident. Modelling the stat itself uses
every game's actual number, not just whether it cleared one line.
"""
import collections
import math

POS = ("G", "F", "C")
STATS = ("pts", "reb", "ast", "threes", "stl", "blk")

# tuned in research/proj_eval.py (walk-forward, Nov 10 - Nov 30 train, Dec test)
P = {
    "hl_min": 3.0,      # half-life in games for minutes (recent role matters most)
    "hl_rate": 20.0,    # half-life in games for per-minute production
    "m0": 60.0,         # prior minutes of league-average production mixed into the rate
    "beta": 0.0,        # opponent adjustment: tested 0 / 0.5 / 1, it didn't help out of sample
    "r": {"pts": 8.0, "reb": 20.0, "ast": 40.0, "threes": 8.0, "stl": 5.0, "blk": 8.0},
}


class Context:
    """League and opponent numbers from the games before tonight."""

    def __init__(self, logs):
        self.by_player = collections.defaultdict(list)
        for r in sorted(logs, key=lambda r: r["date"]):
            self.by_player[r["player_id"]].append(r)
        tot = collections.defaultdict(lambda: [0.0] * (len(STATS) + 1))  # pos -> stats..., minutes
        opp = collections.defaultdict(lambda: [0.0] * (len(STATS) + 1))  # (opp, pos)
        for r in logs:
            pos = r["pos"] if r["pos"] in POS else None
            if not pos:
                continue
            for acc in (tot[pos], opp[(r["opp"], pos)]):
                for i, s in enumerate(STATS):
                    acc[i] += r[s]
                acc[-1] += r["min"]
        self.lg_rate = {p: {s: tot[p][i] / max(tot[p][-1], 1) for i, s in enumerate(STATS)} for p in tot}
        self.opp_ratio = {}
        for (team, pos), acc in opp.items():
            if acc[-1] < 300:
                continue
            self.opp_ratio[(team, pos)] = {s: (acc[i] / acc[-1]) / max(self.lg_rate[pos][s], 1e-9)
                                           for i, s in enumerate(STATS)}


def _ewm(values, weights):
    return sum(v * w for v, w in zip(values, weights)), sum(weights)


def project(games, pos, opp, ctx, params=P, minutes=None):
    """games: this player's prior games (oldest first). Returns {stat: mean} and projected minutes."""
    if not games:
        return None
    n = len(games)
    wm = [0.5 ** ((n - 1 - i) / params["hl_min"]) for i in range(n)]
    mins = minutes if minutes is not None else _ewm([g["min"] for g in games], wm)[0] / sum(wm)
    wr = [0.5 ** ((n - 1 - i) / params["hl_rate"]) for i in range(n)]
    sum_min = sum(g["min"] * w for g, w in zip(games, wr))
    lg = ctx.lg_rate.get(pos) or ctx.lg_rate["F"]
    ratio = ctx.opp_ratio.get((opp, pos), {})
    mu = {}
    for s in STATS:
        rate = (sum(g[s] * w for g, w in zip(games, wr)) + params["m0"] * lg[s]) / (sum_min + params["m0"])
        f = 1 + params["beta"] * (ratio.get(s, 1.0) - 1)
        mu[s] = max(mins * rate * f, 0.01)
    return mu, mins


def p_over(mu, line, r):
    """P(X > line) for a negative binomial with mean mu and size r (var = mu + mu^2 / r)."""
    k = math.floor(line)  # X > 14.5  <=>  X >= 15  <=>  1 - P(X <= 14)
    p = r / (r + mu)
    # pmf recursion
    pmf = p ** r
    cdf = pmf
    for x in range(1, k + 1):
        pmf *= (x - 1 + r) / x * (1 - p)
        cdf += pmf
    return min(max(1 - cdf, 0.0), 1.0)
