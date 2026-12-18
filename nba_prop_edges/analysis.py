"""Matchup analysis for every rotation player on tonight's slate.

Verdict comes from the opponent's rank vs the player's position (rank 1 = allows the
most points): 1-10 Favorable, 11-20 Neutral, 21-30 Tough. For each Polymarket line the
"true rate" is the player's hit rate vs defenses in the same tier as tonight's opponent,
which for Favorable matchups is exactly the bottom-10 method.
"""
import collections
import datetime as dt
import statistics

from .calibration import calibrate
from . import projection as pj
from .model import POSITIONS, defense_vs_position, norm_name

TEAMMATE_ADJ = False
# noun, verb phrase, threshold for "meaningful" differences
STATS = {
    "pts": ("points", "scores", 3.0),
    "reb": ("rebounds", "grabs", 1.5),
    "ast": ("assists", "dishes", 1.5),
    "threes": ("3-pointers", "hits", 0.6),
    "stl": ("steals", "gets", 0.4),
    "blk": ("blocks", "gets", 0.4),
}
POS_WORD = {"G": "guards", "F": "forwards", "C": "centers"}


def tier(rank):
    return "favorable" if rank <= 10 else ("neutral" if rank <= 20 else "tough")


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _avg(xs):
    return round(statistics.mean(xs), 1) if xs else None


def analyze(day, slate, logs, markets, injuries, min_minutes=12, min_games=5, stat="pts"):
    dvp, ranks = defense_vs_position(logs, stat)
    league = {p: statistics.mean(dvp[t][p] for t in dvp) for p in POSITIONS}
    tier_of = {p: {t: tier(ranks[t][p]) for t in ranks} for p in POSITIONS}

    by_player = collections.defaultdict(list)
    for r in sorted(logs, key=lambda r: r["date"]):
        by_player[r["player_id"]].append(r)

    # how much players score above their own average vs each opponent tier (usually ~+1 / 0 / -0.5)
    season_mean = {pid: statistics.mean(g[stat] for g in gs if g["min"] >= 10) for pid, gs in by_player.items()
                   if sum(g["min"] >= 10 for g in gs) >= 5}
    resid = collections.defaultdict(list)
    for r in logs:
        if r["min"] >= 10 and r["player_id"] in season_mean and r["pos"] in POSITIONS and r["opp"] in ranks:
            resid[tier(ranks[r["opp"]][r["pos"]])].append(r[stat] - season_mean[r["player_id"]])
    tier_shift = {t: (statistics.mean(v) if len(v) > 50 else 0.0) for t, v in resid.items()}

    mk = collections.defaultdict(list)
    for m in markets:
        mk[norm_name(m["player"])].append(m)

    opp_of, start_of = {}, {}
    for g in slate:
        opp_of[g["home"]], opp_of[g["away"]] = g["away"], g["home"]
        start_of[g["home"]] = start_of[g["away"]] = g["start"]

    cutoff = (day - dt.timedelta(days=14)).isoformat()

    # who played in each team game, to measure "with vs without" a teammate
    team_games = collections.defaultdict(set)
    played_in = collections.defaultdict(set)  # player_id -> game ids
    for r in logs:
        team_games[r["team"]].add(r["game_id"])
        played_in[r["player_id"]].add(r["game_id"])

    # key teammates ruled out tonight: averaged 15+ points or 28+ minutes for that team
    out_key = collections.defaultdict(list)
    for pid, games in by_player.items():
        inj = injuries.get(pid)
        if not inj or inj["status"].lower() != "out":
            continue
        team = games[-1]["team"]
        tg = [g for g in games if g["team"] == team]
        if team in opp_of and tg and (_avg([g["pts"] for g in tg]) >= 15 or _avg([g["min"] for g in tg]) >= 28):
            out_key[team].append({"player_id": pid, "name": games[-1]["name"], "pts": _avg([g["pts"] for g in tg])})

    ctx = pj.Context(logs)
    players = []
    for pid, games in by_player.items():
        last = games[-1]
        team, pos = last["team"], last["pos"]
        if team not in opp_of or pos not in POSITIONS or last["date"] < cutoff:
            continue
        # only games for his current team count toward his role
        recent = [g for g in games if g["team"] == team][-5:]
        if _avg([g["min"] for g in recent]) < min_minutes:
            continue
        inj = injuries.get(pid)
        if inj and inj["status"].lower() == "out":
            continue
        opp = opp_of[team]
        if opp not in ranks:
            continue
        rank = ranks[opp][pos]
        t = tier(rank)
        played = [g for g in games if g["min"] >= 10]
        same_tier = [g for g in played if tier_of[pos].get(g["opp"]) == t]
        vs_fav = [g for g in played if tier_of[pos].get(g["opp"]) == "favorable"]
        vs_tough = [g for g in played if tier_of[pos].get(g["opp"]) == "tough"]
        season_avg = _avg([g[stat] for g in played])
        last5 = _avg([g[stat] for g in played[-5:]])

        lines = []
        base = played[-30:]  # his last 30 games, all opponents: a much bigger sample than one tier
        for m in sorted(mk.get(norm_name(last["name"]), []), key=lambda m: m["line"]):
            n = len(base)
            nt = len(same_tier)
            hit_tier = sum(g[stat] > m["line"] for g in same_tier) / nt if nt else None
            hit = sum(g[stat] + tier_shift.get(t, 0.0) > m["line"] for g in base) / n if n else None
            hit_season = sum(g[stat] > m["line"] for g in played) / len(played) if played else None
            ask = m["yes_ask"]
            if ask is not None and not (0.03 <= ask <= 0.97):
                ask = None  # empty or one-sided order book: no real price to buy at
            lines.append({
                "line": m["line"], "ask": ask, "bid": m["yes_bid"],
                "hit": hit, "n": n, "hit_season": hit_season, "hit_tier": hit_tier, "n_tier": nt,
                "edge": (hit - ask) if (hit is not None and ask) else None,
                "liquidity": round(m["liquidity"]),
                "depth": m.get("yes_depth"), "no_ask": m.get("no_ask"), "no_depth": m.get("no_depth"),
                "url": f"https://polymarket.com/event/{m['slug']}" if m.get("slug") else None,
            })
        # model chance = projection (minutes x per-minute rate, negative binomial); calibrated in the
        # Nov-Dec walk-forward test, unlike raw hit rates, so no extra calibration step
        proj = pj.project(games, pos, opp, ctx)
        mu = round(proj[0][stat], 1) if proj else None
        for l in lines:
            l["p"] = round(pj.p_over(proj[0][stat], l["line"], pj.P["r"][stat]), 3) if proj else None
            l["edge"] = (l["p"] - l["ask"]) if (l["p"] is not None and l["ask"]) else None
        best = max((l for l in lines if l["edge"] is not None and l["n"] >= min_games),
                   key=lambda l: l["edge"], default=None)

        # teammates out tonight: how does he score without them?
        without = []
        for mate in sorted(out_key.get(team, []), key=lambda m: -m["pts"]):
            if mate["player_id"] == pid:
                continue
            mine = [g for g in played if g["team"] == team]
            wo = [g for g in mine if g["game_id"] not in played_in[mate["player_id"]]]
            wi = [g for g in mine if g["game_id"] in played_in[mate["player_id"]]]
            if len(wo) >= 3 and len(wi) >= 3:
                without.append({"name": mate["name"], "n_without": len(wo), "avg_without": _avg([g[stat] for g in wo]),
                                "n_with": len(wi), "avg_with": _avg([g[stat] for g in wi])})
        boost = round(without[0]["avg_without"] - without[0]["avg_with"], 1) if without else 0.0
        # shrink toward 0 when the "without" sample is small (full weight at 10+ games)
        # Backtest (Nov 10 - Dec 16) found shifting hit rates for teammates out didn't improve picks,
        # so it's off by default and only described in the summary. Set TEAMMATE_ADJ = True to re-enable.
        adj = (round(boost * min(1.0, without[0]["n_without"] / 10), 1)
               if TEAMMATE_ADJ and without and abs(boost) >= 2 else 0.0)
        if adj:
            for l in lines:
                n = len(base)
                l["hit_raw"], l["edge_raw"] = l["hit"], l["edge"]
                l["hit"] = sum(g[stat] + tier_shift.get(t, 0.0) + adj > l["line"] for g in base) / n if n else None
                l["edge"] = (l["hit"] - l["ask"]) if (l["hit"] is not None and l["ask"]) else None
                l["adjusted"] = True
            best = max((l for l in lines if l["edge"] is not None and l["n"] >= min_games),
                       key=lambda l: l["edge"], default=None)

        p = {
            "stat": stat,
            "player_id": pid, "player": last["name"], "team": team, "opp": opp, "pos": pos,
            "game_start": start_of[team],
            "verdict": t, "opp_rank": rank, "tier_shift": round(tier_shift.get(t, 0.0), 1),
            "opp_allowed": round(dvp[opp][pos], 1),
            "vs_league": round(dvp[opp][pos] - league[pos], 1),
            "season_avg": season_avg, "last5_avg": last5,
            "min_avg": _avg([g["min"] for g in recent]),
            "avg_vs_fav": _avg([g[stat] for g in vs_fav]), "n_vs_fav": len(vs_fav),
            "avg_vs_tough": _avg([g[stat] for g in vs_tough]), "n_vs_tough": len(vs_tough),
            "avg_same_tier": _avg([g[stat] for g in same_tier]), "n_same_tier": len(same_tier),
            "injury": inj,
            "teammates_out": [m["name"] for m in out_key.get(team, []) if m["player_id"] != pid],
            "without": without,
            "boost": boost,
            "adj": adj,
            "lines": lines,
            "best": best,
            "proj": mu, "proj_min": round(proj[1], 1) if proj else None,
            "games_same_tier": [{"date": g["date"], "opp": g["opp"], "v": g[stat]} for g in same_tier][-12:],
        }
        p["summary"] = summarize(p, stat)
        players.append(p)
    return players


def summarize(p, stat="pts"):
    """Plain-English read on the matchup."""
    word = POS_WORD[p["pos"]]
    noun, verb, big = STATS[stat]
    parts = [w for w in p["player"].split(" ") if w.lower().strip(".") not in ("jr", "sr", "ii", "iii", "iv")]
    first = parts[-1]
    diff = p["vs_league"]
    rel = f"{abs(diff):.1f} {'more' if diff >= 0 else 'fewer'} than the league average"
    rank = p["opp_rank"]
    if p["verdict"] == "favorable":
        s = [f"{p['opp']} gives up the {ordinal(rank)}-most {noun} to {word} "
             f"({p['opp_allowed']} a game, {rel})."]
    elif p["verdict"] == "neutral":
        s = [f"{p['opp']} ranks {ordinal(31 - rank)} of 30 at limiting {noun} by {word} "
             f"({p['opp_allowed']} a game, {rel})."]
    else:
        s = [f"{p['opp']} allows the {ordinal(31 - rank)}-fewest {noun} to {word} "
             f"({p['opp_allowed']} a game, {rel})."]

    form = f"{first} averages {p['season_avg']} {noun} this season"
    if p["last5_avg"] is not None:
        trend = p["last5_avg"] - (p["season_avg"] or 0)
        if abs(trend) >= big:
            form += f" and is {'hot' if trend > 0 else 'cold'} lately ({p['last5_avg']} over his last 5)"
        else:
            form += f" ({p['last5_avg']} over his last 5)"
    s.append(form + ".")

    if p["n_vs_fav"] >= 3 and p["n_vs_tough"] >= 3:
        gap = p["avg_vs_fav"] - p["avg_vs_tough"]
        if gap >= big:
            s.append(f"He feasts on weak defenses: {p['avg_vs_fav']} vs bottom-10 teams, {p['avg_vs_tough']} vs top-10.")
        elif gap <= -big / 3:
            s.append(f"Oddly, he's scored more against good defenses: {p['avg_vs_fav']} vs bottom-10 teams, {p['avg_vs_tough']} vs top-10.")
        else:
            s.append(f"He {verb} {p['avg_vs_fav']} vs bottom-10 teams and {p['avg_vs_tough']} vs top-10.")

    if p["without"]:
        w = p["without"][0]
        delta = w["avg_without"] - w["avg_with"]
        if abs(delta) >= big * 0.67:
            s.append(f"{w['name']} is out tonight. Without him, {first} averages {w['avg_without']} "
                     f"({w['n_without']} games) vs {w['avg_with']} with him, so expect "
                     f"{'a bigger' if delta > 0 else 'a smaller'} role." + (
                     f" Hit rates below are adjusted {'+' if p['adj'] > 0 else '−'}{abs(p['adj'])} points for this."
                     if p['adj'] else " Keep it in mind; it isn't built into the numbers."))
        else:
            s.append(f"{w['name']} is out tonight, but that hasn't changed {first}'s {noun} much "
                     f"({w['avg_without']} without him, {w['avg_with']} with).")
    elif p["teammates_out"]:
        s.append(f"Out tonight for {p['team']}: {', '.join(p['teammates_out'])} (not enough games apart to measure the effect).")

    if p.get("proj") is not None:
        s.append(f"We project {p['proj']} {noun} in about {round(p['proj_min'])} minutes.")
    b = p["best"]
    if b and b["edge"] >= 0.05:
        where = f" on {b['best_venue']}" if b.get("best_venue") else ""
        mkt = f", the market {round(b['market_p']*100)}%" if b.get("market_p") is not None else ""
        s.append(f"Biggest gap: over {b['line']} at {round(b.get('best_ask') or b['ask'], 2)*100:.0f}¢{where}. "
                 f"Our model gives it {round(b['p']*100)}%{mkt}; he's cleared it in {round(b['hit']*100)}% of his last {b['n']} games.")
    elif p["lines"]:
        s.append("No line looks underpriced right now.")
    elif stat == "pts":
        s.append("No Polymarket line posted yet.")
    if p["injury"]:
        s.append(f"Injury report: {p['injury']['status']}.")
    return " ".join(s)
