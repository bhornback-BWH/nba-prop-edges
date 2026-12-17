"""Nightly run: python -m nba_prop_edges.run [--date YYYY-MM-DD]"""
import argparse
import csv
import json
import datetime as dt
import os
from zoneinfo import ZoneInfo

from . import espn, polymarket
from .model import evaluate
from .analysis import analyze

ET = ZoneInfo("America/New_York")
SEASON_START = dt.date(2026, 10, 20)


def et_date(ts):
    if not ts:
        return None
    t = dt.datetime.fromisoformat(ts.replace(" ", "T").replace("+00", "+00:00").replace("Z", "+00:00"))
    return t.astimezone(ET).date()


def pct(x):
    return "-" if x is None else f"{x*100:.0f}%"


def write_board(site_dir, day, slate, markets, players):
    """JSON the web app reads: every rotation player on tonight's slate."""
    os.makedirs(site_dir, exist_ok=True)
    board = {
        "date": day.isoformat(),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "games": [{"home": g["home"], "away": g["away"], "start": g["start"]} for g in slate],
        "market_count": len(markets),
        "players": players,
    }
    with open(os.path.join(site_dir, "board.json"), "w") as f:
        json.dump(board, f, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="slate date (ET), default today")
    ap.add_argument("--min-games", type=int, default=5)
    ap.add_argument("--min-edge", type=float, default=0.05)
    ap.add_argument("--out", default="reports")
    ap.add_argument("--site", default="site/data")
    a = ap.parse_args()
    day = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(ET).date()

    logs = espn.season_logs(SEASON_START, day - dt.timedelta(days=1))
    slate = espn.scoreboard(day, use_cache=False)
    tonight_opp = {}
    for g in slate:
        tonight_opp[g["home"]], tonight_opp[g["away"]] = g["away"], g["home"]
    markets = [m for m in polymarket.points_markets() if et_date(m["game_start"]) == day]
    print(f"{len(slate)} games, {len(markets)} open Polymarket points markets for {day}")

    rows = evaluate(markets, logs, tonight_opp, min_games=a.min_games)
    fav = [r for r in rows if r["favorable"] and r["edge"] is not None]
    fav.sort(key=lambda r: -r["edge"])

    os.makedirs(a.out, exist_ok=True)
    cols = ["player", "team", "opp", "pos", "opp_rank", "opp_allowed", "line", "yes_ask", "yes_bid",
            "hit_vs_weak", "n_vs_weak", "hit_season", "n_season", "avg_pts_vs_weak", "edge",
            "enough_sample", "liquidity", "event", "slug"]
    with open(os.path.join(a.out, f"{day}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(fav)

    try:
        inj = espn.injuries()
    except Exception as e:
        print(f"injury report unavailable: {e}")
        inj = {}
    players = analyze(day, slate, logs, markets, inj, min_games=a.min_games)
    write_board(a.site, day, slate, markets, players)

    good = [r for r in fav if r["enough_sample"] and r["edge"] >= a.min_edge]
    lines = [f"# NBA points edges for {day}", "",
             f"{len(slate)} games, {len(markets)} Polymarket points markets, "
             f"{len(fav)} lines in bottom-10 matchups, {len(good)} with edge >= {a.min_edge*100:.0f}% "
             f"and at least {a.min_games} games of sample.", "",
             "| Player | Matchup | Line | Yes ask | Hit vs bottom-10 | Season hit | Edge | Liquidity |",
             "|---|---|---|---|---|---|---|---|"]
    for r in good:
        lines.append(f"| {r['player']} ({r['pos']}) | {r['team']} vs {r['opp']} (#{r['opp_rank']} worst vs {r['pos']}) "
                     f"| over {r['line']} | {r['yes_ask']:.2f} | {pct(r['hit_vs_weak'])} ({r['n_vs_weak']}g) "
                     f"| {pct(r['hit_season'])} ({r['n_season']}g) | **{r['edge']*100:+.0f}%** | ${r['liquidity']:,.0f} |")
    open(os.path.join(a.out, f"{day}.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
