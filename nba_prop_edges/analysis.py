"""Matchup analysis for every rotation player on tonight's slate.

Verdict comes from the opponent's rank vs the player's position (rank 1 = allows the
most points): 1-10 Favorable, 11-20 Neutral, 21-30 Tough. For each Polymarket line the
"true rate" is the player's hit rate vs defenses in the same tier as tonight's opponent,
which for Favorable matchups is exactly the bottom-10 method.
"""
import collections
import datetime as dt
import statistics

from .model import POSITIONS, defense_vs_position, norm_name

POS_WORD = {"G": "guards", "F": "forwards", "C": "centers"}


def tier(rank):
    return "favorable" if rank <= 10 else ("neutral" if rank <= 20 else "tough")


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _avg(xs):
    return round(statistics.mean(xs), 1) if xs else None


def analyze(day, slate, logs, markets, injuries, min_minutes=12, min_games=5):
    dvp, ranks = defense_vs_position(logs)
    league = {p: statistics.mean(dvp[t][p] for t in dvp) for p in POSITIONS}
    tier_of = {p: {t: tier(ranks[t][p]) for t in ranks} for p in POSITIONS}

    by_player = collections.defaultdict(list)
    for r in sorted(logs, key=lambda r: r["date"]):
        by_player[r["player_id"]].append(r)

    mk = collections.defaultdict(list)
    for m in markets:
        mk[norm_name(m["player"])].append(m)

    opp_of, start_of = {}, {}
    for g in slate:
        opp_of[g["home"]], opp_of[g["away"]] = g["away"], g["home"]
        start_of[g["home"]] = start_of[g["away"]] = g["start"]

    cutoff = (day - dt.timedelta(days=14)).isoformat()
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
        season_avg = _avg([g["pts"] for g in played])
        last5 = _avg([g["pts"] for g in played[-5:]])

        lines = []
        for m in sorted(mk.get(norm_name(last["name"]), []), key=lambda m: m["line"]):
            n = len(same_tier)
            hit = sum(g["pts"] > m["line"] for g in same_tier) / n if n else None
            hit_season = sum(g["pts"] > m["line"] for g in played) / len(played) if played else None
            ask = m["yes_ask"]
            if ask is not None and not (0.03 <= ask <= 0.97):
                ask = None  # empty or one-sided order book: no real price to buy at
            lines.append({
                "line": m["line"], "ask": ask, "bid": m["yes_bid"],
                "hit": hit, "n": n, "hit_season": hit_season,
                "edge": (hit - ask) if (hit is not None and ask) else None,
                "liquidity": round(m["liquidity"]),
                "url": f"https://polymarket.com/event/{m['slug']}" if m.get("slug") else None,
            })
        best = max((l for l in lines if l["edge"] is not None and l["n"] >= min_games),
                   key=lambda l: l["edge"], default=None)

        p = {
            "player_id": pid, "player": last["name"], "team": team, "opp": opp, "pos": pos,
            "game_start": start_of[team],
            "verdict": t, "opp_rank": rank,
            "opp_allowed": round(dvp[opp][pos], 1),
            "vs_league": round(dvp[opp][pos] - league[pos], 1),
            "season_avg": season_avg, "last5_avg": last5,
            "min_avg": _avg([g["min"] for g in recent]),
            "avg_vs_fav": _avg([g["pts"] for g in vs_fav]), "n_vs_fav": len(vs_fav),
            "avg_vs_tough": _avg([g["pts"] for g in vs_tough]), "n_vs_tough": len(vs_tough),
            "avg_same_tier": _avg([g["pts"] for g in same_tier]), "n_same_tier": len(same_tier),
            "injury": inj,
            "lines": lines,
            "best": best,
            "games_same_tier": [{"date": g["date"], "opp": g["opp"], "pts": g["pts"]} for g in same_tier][-12:],
        }
        p["summary"] = summarize(p)
        players.append(p)
    return players


def summarize(p):
    """Plain-English read on the matchup."""
    word = POS_WORD[p["pos"]]
    parts = [w for w in p["player"].split(" ") if w.lower().strip(".") not in ("jr", "sr", "ii", "iii", "iv")]
    first = parts[-1]
    diff = p["vs_league"]
    rel = f"{abs(diff):.1f} {'more' if diff >= 0 else 'fewer'} than the league average"
    rank = p["opp_rank"]
    if p["verdict"] == "favorable":
        s = [f"{p['opp']} gives up the {ordinal(rank)}-most points to {word} "
             f"({p['opp_allowed']} a game, {rel})."]
    elif p["verdict"] == "neutral":
        s = [f"{p['opp']} ranks {ordinal(31 - rank)} of 30 at defending {word} "
             f"({p['opp_allowed']} a game, {rel})."]
    else:
        s = [f"{p['opp']} allows the {ordinal(31 - rank)}-fewest points to {word} "
             f"({p['opp_allowed']} a game, {rel})."]

    form = f"{first} averages {p['season_avg']} this season"
    if p["last5_avg"] is not None:
        trend = p["last5_avg"] - (p["season_avg"] or 0)
        if abs(trend) >= 3:
            form += f" and is {'hot' if trend > 0 else 'cold'} lately ({p['last5_avg']} over his last 5)"
        else:
            form += f" ({p['last5_avg']} over his last 5)"
    s.append(form + ".")

    if p["n_vs_fav"] >= 3 and p["n_vs_tough"] >= 3:
        gap = p["avg_vs_fav"] - p["avg_vs_tough"]
        if gap >= 3:
            s.append(f"He feasts on weak defenses: {p['avg_vs_fav']} vs bottom-10 teams, {p['avg_vs_tough']} vs top-10.")
        elif gap <= -1:
            s.append(f"Oddly, he's scored more against good defenses: {p['avg_vs_fav']} vs bottom-10 teams, {p['avg_vs_tough']} vs top-10.")
        else:
            s.append(f"He scores {p['avg_vs_fav']} vs bottom-10 teams and {p['avg_vs_tough']} vs top-10.")

    b = p["best"]
    if b and b["edge"] >= 0.05:
        s.append(f"Best price: over {b['line']} at {round(b['ask']*100)}¢, which he's cleared "
                 f"{round(b['hit']*100)}% of the time in {b['n']} similar matchups.")
    elif p["lines"]:
        s.append("No line on Polymarket looks underpriced right now.")
    else:
        s.append("No Polymarket line posted yet.")
    if p["injury"]:
        s.append(f"Injury report: {p['injury']['status']}.")
    return " ".join(s)
