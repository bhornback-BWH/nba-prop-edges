"""Nightly run: python -m nba_prop_edges.run [--date YYYY-MM-DD]"""
import argparse
import csv
import json
import datetime as dt
import os
from zoneinfo import ZoneInfo

from . import espn, polymarket
from .analysis import analyze
from . import record, parlays, books, kalshi, value

ET = ZoneInfo("America/New_York")
SEASON_START = dt.date(2026, 10, 20)


def et_date(ts):
    if not ts:
        return None
    t = dt.datetime.fromisoformat(ts.replace(" ", "T").replace("+00", "+00:00").replace("Z", "+00:00"))
    return t.astimezone(ET).date()


def pct(x):
    return "-" if x is None else f"{x*100:.0f}%"


STATS = ("pts", "reb", "ast", "threes", "stl", "blk")


def write_board(site_dir, day, slate, by_stat, props, rec=None, vals=None, vrec=None):
    """JSON the web app reads: every rotation player on tonight's slate."""
    os.makedirs(site_dir, exist_ok=True)
    board = {
        "date": day.isoformat(),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "games": [{"home": g["home"], "away": g["away"], "start": g["start"]} for g in slate],
        "market_count": sum(len(v) for v in by_stat.values()),
        "market_counts": {st: len(v) for st, v in by_stat.items()},
        "props": props,
        "players": props["pts"],
        "record": rec,
        "value": vals or [],
        "value_record": vrec,
        "parlays": parlays.build(parlays.legs_from(props)),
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
    by_stat = {st: polymarket.price_from_books([m for m in polymarket.markets(st) if et_date(m["game_start"]) == day])
               for st in STATS}
    markets = by_stat["pts"]
    print(f"{len(slate)} games; Polymarket lines for {day}: " + ", ".join(f"{st} {len(v)}" for st, v in by_stat.items()))

    try:
        inj = espn.injuries()
    except Exception as e:
        print(f"injury report unavailable: {e}")
        inj = {}
    props = {st: analyze(day, slate, logs, by_stat[st], inj, min_games=a.min_games, stat=st) for st in STATS}
    players = props["pts"]
    try:
        book_lines = books.fetch(day, a.site)
        for st, ps in props.items():
            books.attach(ps, book_lines, st)
    except Exception as e:  # never let the odds feed break the board
        print(f"book prices unavailable: {e}")
    kp = {}
    try:
        kp = kalshi.prices(day)
        for st, ps in props.items():
            kalshi.attach(ps, kp, st)
        print(f"Kalshi: {len(kp)} lines")
    except Exception as e:
        print(f"Kalshi prices unavailable: {e}")
    for ps in props.values():
        kalshi.choose_venue(ps)
    vals = value.find(props, by_stat, kp, books_fresh=books.fresh(a.site))
    print(f"value bets: {len(vals)}")
    record.save_picks(day, props)
    record.save_values(day, vals)
    rec = record.grade(logs, day)
    vrec = record.grade_values(logs, day)
    write_board(a.site, day, slate, by_stat, props, rec, vals, vrec)

    # flat list of good-matchup lines (same numbers the app shows)
    rows = []
    for p in players:
        if p["verdict"] != "favorable":
            continue
        for l in p["lines"]:
            if l["edge"] is not None:
                rows.append({**p, **l})
    rows.sort(key=lambda r: -r["edge"])

    os.makedirs(a.out, exist_ok=True)
    cols = ["player", "team", "opp", "pos", "opp_rank", "opp_allowed", "line", "ask", "bid", "hit", "n",
            "hit_season", "edge", "adj", "liquidity", "url"]
    with open(os.path.join(a.out, f"{day}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    good = [r for r in rows if r["n"] >= 10 and r["edge"] >= a.min_edge]
    lines = [f"# NBA points edges for {day}", "",
             f"{len(slate)} games, {len(markets)} Polymarket points markets, {len(players)} rotation players "
             f"(ruled-out players excluded), {len(good)} good-matchup lines with edge >= {a.min_edge*100:.0f}% "
             f"and at least 10 games of sample.", "",
             "| Player | Matchup | Line | Yes ask | Est. hit (sample) | Season hit | Edge | Liquidity |",
             "|---|---|---|---|---|---|---|---|"]
    for r in good:
        adj = f" (adj {r['adj']:+})" if r.get("adjusted") else ""
        lines.append(f"| {r['player']} ({r['pos']}) | {r['team']} vs {r['opp']} (#{r['opp_rank']} worst vs {r['pos']}) "
                     f"| over {r['line']} | {r['ask']:.2f} | {pct(r['hit'])} ({r['n']}g){adj} "
                     f"| {pct(r['hit_season'])} | **{r['edge']*100:+.0f}%** | ${r['liquidity']:,.0f} |")
    open(os.path.join(a.out, f"{day}.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
