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


def save_picks(day, players):
    os.makedirs(DIR, exist_ok=True)
    picks = []
    for p in players:
        if p["verdict"] != "favorable":
            continue
        for l in p["lines"]:
            if l["edge"] is not None and l["edge"] >= MIN_EDGE and l["ask"]:
                picks.append({"date": day.isoformat(), "player": p["player"], "player_id": p["player_id"],
                              "team": p["team"], "opp": p["opp"], "line": l["line"], "ask": l["ask"],
                              "hit": round(l["hit"], 3), "edge": round(l["edge"], 3), "liquidity": l["liquidity"]})
    json.dump(picks, open(os.path.join(DIR, f"picks-{day}.json"), "w"), indent=1)
    return picks


def grade(logs, today):
    """Grade every saved date before today. Returns the summary dict for the app."""
    pts = {(r["date"], r["player_id"]): r["pts"] for r in logs}
    played_dates = {r["date"] for r in logs}
    graded = []
    for path in sorted(glob.glob(os.path.join(DIR, "picks-*.json"))):
        d = os.path.basename(path)[6:16]
        if d >= today.isoformat() or d not in played_dates:
            continue
        for pk in json.load(open(path)):
            actual = pts.get((d, pk["player_id"]))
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
