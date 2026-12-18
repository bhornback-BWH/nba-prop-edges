"""Forward track record with real prices.

Each run saves tonight's qualifying picks (good matchup, edge >= 5%, real ask) to
results/picks-<date>.json; the last run of the day (2 PM Pacific) wins. Later runs grade
finished dates from ESPN box scores and keep results/record.json up to date.
"""
import glob
import json
import os

from .model import norm_name

DIR = "results"
MIN_EDGE = 0.05


def save_picks(day, props):
    """props: {stat: players}. Older callers may pass a plain list of points players."""
    if isinstance(props, list):
        props = {"pts": props}
    os.makedirs(DIR, exist_ok=True)
    picks = []
    for p in (p for ps in props.values() for p in ps):
        if p["verdict"] != "favorable":
            continue
        for l in p["lines"]:
            if l["edge"] is not None and l["edge"] >= MIN_EDGE and l["ask"]:
                picks.append({"date": day.isoformat(), "stat": p.get("stat", "pts"), "player": p["player"], "player_id": p["player_id"],
                              "team": p["team"], "opp": p["opp"], "line": l["line"], "ask": l["ask"],
                              "hit": round(l["p"] if l.get("p") is not None else l["hit"], 3), "edge": round(l["edge"], 3), "liquidity": l["liquidity"]})
    json.dump(picks, open(os.path.join(DIR, f"picks-{day}.json"), "w"), indent=1)
    return picks


def grade(logs, today):
    """Grade every saved date before today. Returns the summary dict for the app."""
    rows = {(r["date"], r["player_id"]): r for r in logs}
    played_dates = {r["date"] for r in logs}
    graded = []
    for path in sorted(glob.glob(os.path.join(DIR, "picks-*.json"))):
        d = os.path.basename(path)[6:16]
        if d >= today.isoformat() or d not in played_dates:
            continue
        for pk in json.load(open(path)):
            row = rows.get((d, pk["player_id"]))
            actual = row.get(pk.get("stat", "pts")) if row else None
            if actual is None:
                continue  # didn't play: market usually voids, so skip
            won = actual > pk["line"]
            graded.append({**pk, "actual": actual, "won": won,
                           "profit": round((1 - pk["ask"]) / pk["ask"] if won else -1.0, 3)})
    n = len(graded)
    summary = {
        "since": graded[0]["date"] if graded else None,
        "bets": n,
        "wins": sum(g["won"] for g in graded),
        "profit": round(sum(g["profit"] for g in graded), 2),
        "roi": round(sum(g["profit"] for g in graded) / n, 3) if n else None,
        "expected_win": round(sum(g["hit"] for g in graded) / n, 3) if n else None,
        "recent": graded[-20:][::-1],
    }
    os.makedirs(DIR, exist_ok=True)
    json.dump({"summary": summary, "graded": graded}, open(os.path.join(DIR, "record.json"), "w"), indent=1)
    return summary


def save_values(day, vals):
    """Value bets for the day. Each hourly run replaces the bets for games that haven't started
    (the latest pre-tip look) and keeps what an earlier run saved for games already under way."""
    import datetime as dt
    os.makedirs(DIR, exist_ok=True)
    path = os.path.join(DIR, f"values-{day}.json")
    now = dt.datetime.now(dt.timezone.utc)
    started = lambda v: v.get("game_start") and dt.datetime.fromisoformat(v["game_start"].replace("Z", "+00:00")) <= now
    old = json.load(open(path)) if os.path.exists(path) else []
    keep = ("stat", "player", "player_id", "team", "opp", "game_start", "line", "side", "venue", "price", "cost", "fair", "ev")
    rows = [v for v in old if started(v)] + [{k: v[k] for k in keep} | {"date": day.isoformat()} for v in vals]
    json.dump(rows, open(path, "w"), indent=1)


def grade_values(logs, today):
    """Flat $1 on every value bet. Polymarket counts a no-show as a loss for Over / win for Under;
    Kalshi and sportsbooks void it."""
    rows = {(r["date"], r["player_id"]): r for r in logs}
    played_dates = {r["date"] for r in logs}
    graded = []
    for path in sorted(glob.glob(os.path.join(DIR, "values-*.json"))):
        d = os.path.basename(path)[7:17]
        if d >= today.isoformat() or d not in played_dates:
            continue
        for v in json.load(open(path)):
            row = rows.get((d, v["player_id"]))
            if row is None:
                if v["venue"] != "Polymarket":
                    continue
                won = v["side"] == "Under"
                actual = None
            else:
                actual = row.get(v["stat"])
                won = (actual > v["line"]) == (v["side"] == "Over")
            graded.append({**v, "actual": actual, "won": won, "profit": round(1 / v["cost"] - 1 if won else -1.0, 3)})
    n = len(graded)
    summary = {"since": graded[0]["date"] if graded else None, "bets": n, "wins": sum(g["won"] for g in graded),
               "profit": round(sum(g["profit"] for g in graded), 2),
               "roi": round(sum(g["profit"] for g in graded) / n, 3) if n else None,
               "expected_roi": round(sum(g["ev"] for g in graded) / n, 3) if n else None,
               "recent": graded[-20:][::-1]}
    json.dump({"summary": summary, "graded": graded}, open(os.path.join(DIR, "value-record.json"), "w"), indent=1)
    return summary
