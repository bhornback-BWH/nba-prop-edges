"""The Linemaker-style method.

1. Rank every defense by points allowed per game to each position group (G/F/C).
   The 10 teams allowing the most are the "bottom 10" at that position.
2. For a player facing a bottom-10 defense at his position tonight, his "true
   probability" of clearing a line = share of his games vs bottom-10 defenses
   (at his position) where he scored more than the line.
3. Edge = true probability - price to buy Yes (Polymarket price = implied prob).
"""
import collections
import statistics
import unicodedata
import re

POSITIONS = ("G", "F", "C")


def norm_name(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[.'’,-]", "", s.lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def defense_vs_position(logs, stat="pts"):
    """{team: {pos: avg points allowed per game to that position}} and ranks."""
    per_game = collections.defaultdict(float)  # (defense, game_id, pos) -> pts
    games = collections.defaultdict(set)       # defense -> game ids
    for r in logs:
        if r["pos"] in POSITIONS:
            per_game[(r["opp"], r["game_id"], r["pos"])] += r.get(stat, 0)
        games[r["opp"]].add(r["game_id"])
    dvp = {}
    for team, gids in games.items():
        dvp[team] = {p: sum(per_game.get((team, g, p), 0) for g in gids) / len(gids) for p in POSITIONS}
    # rank 1 = allows the most (worst defense); bottom 10 = rank <= 10
    ranks = {t: {} for t in dvp}
    for p in POSITIONS:
        for i, t in enumerate(sorted(dvp, key=lambda t: -dvp[t][p]), 1):
            ranks[t][p] = i
    return dvp, ranks


def bottom10(ranks, pos):
    return {t for t, r in ranks.items() if r.get(pos, 99) <= 10}


def player_index(logs):
    """Latest team/position and all game lines per normalized player name."""
    by = collections.defaultdict(list)
    for r in sorted(logs, key=lambda r: r["date"]):
        by[norm_name(r["name"])].append(r)
    return by


def evaluate(markets, logs, tonight_opp, min_games=5, min_minutes=10):
    """Return one row per market for players with a bottom-10 matchup tonight."""
    dvp, ranks = defense_vs_position(logs)
    idx = player_index(logs)
    rows = []
    for m in markets:
        games = idx.get(norm_name(m["player"]))
        if not games:
            continue
        last = games[-1]
        team, pos = last["team"], last["pos"]
        opp = tonight_opp.get(team)
        if not opp or pos not in POSITIONS or opp not in ranks:
            continue
        weak = bottom10(ranks, pos)
        vs_weak = [g for g in games if g["opp"] in weak and g["min"] >= min_minutes]
        season = [g for g in games if g["min"] >= min_minutes]
        hits_weak = sum(g["pts"] > m["line"] for g in vs_weak)
        hits_all = sum(g["pts"] > m["line"] for g in season)
        n = len(vs_weak)
        true_p = hits_weak / n if n else None
        ask = m["yes_ask"]
        rows.append({
            **m,
            "team": team, "opp": opp, "pos": pos,
            "opp_rank": ranks[opp][pos],
            "opp_allowed": round(dvp[opp][pos], 1),
            "favorable": opp in weak,
            "n_vs_weak": n,
            "hit_vs_weak": true_p,
            "n_season": len(season),
            "hit_season": hits_all / len(season) if season else None,
            "avg_pts_vs_weak": round(statistics.mean(g["pts"] for g in vs_weak), 1) if vs_weak else None,
            "edge": (true_p - ask) if (true_p is not None and ask) else None,
            "enough_sample": n >= min_games,
            "player_id": last["player_id"],
            "games_vs_weak": [{"date": g["date"], "opp": g["opp"], "pts": g["pts"]} for g in vs_weak][-12:],
        })
    return rows
