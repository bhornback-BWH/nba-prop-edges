"""Walk-forward backtest on finished Polymarket points markets.

For each past slate date D:
  * the model only sees box scores from before D;
  * "injury report" = key players who did not play in that game (a proxy, since past
    ESPN injury reports aren't archived);
  * the price is Polymarket's Yes price 90 minutes before tip-off, plus 2 cents of
    slippage to approximate paying the ask instead of the mid;
  * a bet is $1 on Yes (Over). Win pays (1 - price) / price, loss costs $1.

python -m nba_prop_edges.backtest [--start 2026-11-10] [--end 2026-12-16]
"""
import argparse
import collections
import concurrent.futures as cf
import datetime as dt
import json
import os
from zoneinfo import ZoneInfo

from . import espn
from .analysis import analyze
from .http import get_json
from .model import norm_name
from .polymarket import Q_RE

ET = ZoneInfo("America/New_York")
SEASON_START = dt.date(2026, 10, 20)
SLIP = 0.02
MIN_VOLUME = 100  # dollars traded over the market's life
CACHE = os.path.join(espn.CACHE, "pm")


def closed_markets(day):
    path = os.path.join(CACHE, f"markets-{day}.json")
    if os.path.exists(path):
        return json.load(open(path))
    lo = dt.datetime.combine(day, dt.time(10), ET).astimezone(dt.timezone.utc)
    hi = lo + dt.timedelta(days=1)
    out, offset = [], 0
    while True:
        page = get_json("https://gamma-api.polymarket.com/markets?sports_market_types=points&closed=true"
                        f"&limit=100&offset={offset}&end_date_min={lo:%Y-%m-%dT%H:%M:%SZ}&end_date_max={hi:%Y-%m-%dT%H:%M:%SZ}")
        if not isinstance(page, list) or not page:
            break
        for m in page:
            q = Q_RE.match(m.get("question", ""))
            if not q or not m.get("gameStartTime"):
                continue
            out.append({
                "player": q["name"].strip(), "line": float(m.get("line") or q["line"]),
                "token": json.loads(m["clobTokenIds"])[0], "game_start": m["gameStartTime"],
                "slug": (m.get("events") or [{}])[0].get("slug"),
                "volume": float(m.get("volumeNum") or m.get("volume") or 0),
            })
        if len(page) < 100 or offset >= 2000:
            break
        offset += 100
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(path, "w"))
    return out


def pregame_price(token, game_start):
    path = os.path.join(CACHE, "px", f"{token[-24:]}.json")
    if os.path.exists(path):
        return json.load(open(path))["p"]
    t = dt.datetime.fromisoformat(game_start.replace(" ", "T").replace("+00", "+00:00"))
    ts = int(t.timestamp()) - 90 * 60
    try:
        d = get_json(f"https://data-api.polymarket.com/v2/prices-history?token_id={token}&as_of={ts}", pause=0)
        p = d["data"][-1]["price"] if d.get("data") else None
    except Exception:
        p = None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump({"p": p}, open(path, "w"))
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-11-10")
    ap.add_argument("--end", default=None)
    ap.add_argument("--out", default="reports/backtest")
    a = ap.parse_args()
    start = dt.date.fromisoformat(a.start)
    end = dt.date.fromisoformat(a.end) if a.end else dt.datetime.now(ET).date() - dt.timedelta(days=1)

    logs = espn.season_logs(SEASON_START, end, log=lambda *_: None)
    bets = []
    day = start
    while day <= end:
        before = [r for r in logs if r["date"] < day.isoformat()]
        today = [r for r in logs if r["date"] == day.isoformat()]
        slate = [g for g in espn.scoreboard(day) if g["final"] and g["regular_season"]]
        if not slate or not today:
            day += dt.timedelta(days=1)
            continue
        pts_today = {norm_name(r["name"]): r["pts"] for r in today}
        played_today = {r["player_id"] for r in today}
        # proxy injury report: anyone with a recent game who didn't play today is "Out"
        recent = {r["player_id"] for r in before if r["date"] >= (day - dt.timedelta(days=10)).isoformat()}
        inj = {pid: {"status": "Out", "note": ""} for pid in recent - played_today}

        mk = [dict(m, yes_ask=None, yes_bid=None, liquidity=0.0) for m in closed_markets(day)]
        players = analyze(day, slate, before, mk, inj, min_games=5)
        cands = []
        for p in players:
            actual = pts_today.get(norm_name(p["player"]))
            if actual is None:
                continue
            for l in p["lines"]:
                if l["hit"] is None or l["n"] < 10:
                    continue
                m = next(m for m in mk if norm_name(m["player"]) == norm_name(p["player"]) and m["line"] == l["line"])
                if m.get("volume", 0) < MIN_VOLUME:
                    continue  # no real trading: its "price" is a placeholder, not something you could buy at
                cands.append({"date": day.isoformat(), "player": p["player"], "team": p["team"], "opp": p["opp"],
                              "verdict": p["verdict"], "opp_rank": p["opp_rank"], "line": l["line"],
                              "hit": l["hit"], "hit_tier": l["hit_tier"], "n_tier": l["n_tier"], "hit_raw": l.get("hit_raw", l["hit"]), "adjusted": bool(l.get("adjusted")),
                              "n": l["n"], "actual": actual, "won": actual > l["line"],
                              "token": m["token"], "game_start": m["game_start"]})
        with cf.ThreadPoolExecutor(8) as ex:
            prices = list(ex.map(lambda c: pregame_price(c["token"], c["game_start"]), cands))
        for c, px in zip(cands, prices):
            if px is None or not (0.03 <= px <= 0.97):
                continue
            c["price"] = round(min(px + SLIP, 0.99), 3)
            c["edge"] = c["hit"] - c["price"]
            c["edge_raw"] = c["hit_raw"] - c["price"]
            c["profit"] = (1 - c["price"]) / c["price"] if c["won"] else -1.0
            bets.append(c)
        print(f"{day}: {len(slate)} games, {len(mk)} markets, {len(cands)} priced candidates", flush=True)
        day += dt.timedelta(days=1)

    os.makedirs(a.out, exist_ok=True)
    json.dump(bets, open(os.path.join(a.out, "bets.json"), "w"))
    report(bets, a.out, start, end)


def summarize(rows):
    n = len(rows)
    if not n:
        return None
    wins = sum(r["won"] for r in rows)
    profit = sum(r["profit"] for r in rows)
    return {"n": n, "win": wins / n, "pred": sum(r["hit"] for r in rows) / n,
            "price": sum(r["price"] for r in rows) / n, "roi": profit / n, "profit": profit}


def fmt(label, s):
    if not s:
        return f"| {label} | 0 | | | | | |"
    return (f"| {label} | {s['n']} | {s['win']*100:.1f}% | {s['pred']*100:.1f}% | {s['price']*100:.1f}¢ "
            f"| {s['roi']*100:+.1f}% | {s['profit']:+.1f} |")


def report(bets, out, start, end):
    H = ["| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |",
         "|---|---|---|---|---|---|---|"]
    L = [f"# Backtest {start} to {end}", "",
         "Bets are $1 on the Over at Polymarket's price 90 minutes before tip, plus 2¢ slippage, "
         f"only on markets with at least ${MIN_VOLUME} traded. "
         "The model only saw games before each date. Minimum 5 games of sample.", ""]

    L += ["## The video's method (good matchups only) by minimum edge", ""] + H
    fav = [b for b in bets if b["verdict"] == "favorable"]
    for th in (0, 0.05, 0.10, 0.15, 0.20, 0.30):
        L.append(fmt(f"edge ≥ {th*100:.0f}%", summarize([b for b in fav if b["edge"] >= th])))

    L += ["", "## Old method for comparison: hit rate only from games vs bottom-10 defenses (5+ games), edge ≥ 5%", ""] + H
    old = [dict(b, hit=b["hit_tier"]) for b in fav if b.get("hit_tier") is not None and b.get("n_tier", 0) >= 5
           and b["hit_tier"] - b["price"] >= 0.05]
    L.append(fmt("old method", summarize(old)))

    L += ["", "## Same edge ≥ 5% rule, by matchup tier", ""] + H
    for v in ("favorable", "neutral", "tough"):
        L.append(fmt(v, summarize([b for b in bets if b["verdict"] == v and b["edge"] >= 0.05])))

    L += ["", "## Teammate-out adjustment (good matchups, edge ≥ 5%)", ""] + H
    L.append(fmt("with adjustment", summarize([b for b in fav if b["edge"] >= 0.05])))
    L.append(fmt("without adjustment", summarize([b for b in fav if b["edge_raw"] >= 0.05])))

    L += ["", "## Calibration: when the model says X%, how often does it hit? (good matchups, all lines)", "",
          "| Model hit rate | Lines | Actual hit % | Avg price |", "|---|---|---|---|"]
    buckets = collections.defaultdict(list)
    for b in fav:
        buckets[min(int(b["hit"] * 10), 9)].append(b)
    for k in sorted(buckets):
        rs = buckets[k]
        L.append(f"| {k*10}-{k*10+10}% | {len(rs)} | {sum(r['won'] for r in rs)/len(rs)*100:.0f}% "
                 f"| {sum(r['price'] for r in rs)/len(rs)*100:.0f}¢ |")

    L += ["", "## Market calibration: when Polymarket priced it at X, how often did it hit? (all lines)", "",
          "| Price | Lines | Actual hit % |", "|---|---|---|"]
    pb = collections.defaultdict(list)
    for b in bets:
        pb[min(int((b["price"] - SLIP) * 10), 9)].append(b)
    for k in sorted(pb):
        rs = pb[k]
        L.append(f"| {k*10}-{k*10+10}¢ | {len(rs)} | {sum(r['won'] for r in rs)/len(rs)*100:.0f}% |")
    open(os.path.join(out, "summary.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
