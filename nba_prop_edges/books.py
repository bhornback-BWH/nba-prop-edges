"""Sportsbook prices for player points via The Odds API (FanDuel, DraftKings, BetMGM, ...).

Needs ODDS_API_KEY. Costs (markets returned x regions) credits per game, so it only runs
when ODDS_FETCH=1 (the 2 PM workflow run) to fit the free 500-credit plan.

For each player and line we keep every book's Over price and a consensus "fair" chance:
books' Over/Under pairs are de-vigged; one-sided alternate lines get a typical 4.5% margin
removed. The consensus is the median across books.
"""
import datetime as dt
import json
import os
import statistics
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

from .model import norm_name

BASE = "https://api.the-odds-api.com/v4/sports/basketball_nba"
ET = ZoneInfo("America/New_York")
# Points only by default to fit the free 500-credit plan (~2 credits a game). Set ODDS_ALL_PROPS=1
# (e.g. on the $30 plan) to add rebounds, assists and threes (~5 credits a game).
MARKETS = ("player_points,player_points_alternate,player_rebounds,player_assists,player_threes"
           if os.environ.get("ODDS_ALL_PROPS") == "1" else "player_points,player_points_alternate")
MARKET_STAT = {"player_points": "pts", "player_points_alternate": "pts", "player_rebounds": "reb",
               "player_rebounds_alternate": "reb", "player_assists": "ast", "player_assists_alternate": "ast",
               "player_threes": "threes", "player_threes_alternate": "threes"}
ONE_SIDED_MARGIN = 1.045
BOOK_NAMES = {"fanduel": "FanDuel", "draftkings": "DraftKings", "betmgm": "BetMGM", "betrivers": "BetRivers",
              "williamhill_us": "Caesars", "fanatics": "Fanatics", "espnbet": "theScore", "bovada": "Bovada",
              "betonlineag": "BetOnline", "ballybet": "Bally", "hardrockbet": "Hard Rock"}


def _get(path, **params):
    params["apiKey"] = os.environ["ODDS_API_KEY"]
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "nba-prop-edges"}), timeout=30) as r:
        left = r.headers.get("x-requests-remaining")
        return json.load(r), left


def implied(american):
    return 100 / (american + 100) if american > 0 else -american / (-american + 100)


def fetch(day, cache_dir="site/data"):
    """Return {(norm_player, line): {"books": {key: odds}, "fair": p}} or {} when disabled."""
    path = os.path.join(cache_dir, "books.json")
    if not os.environ.get("ODDS_API_KEY") or os.environ.get("ODDS_FETCH") != "1":
        # reuse today's earlier pull if there is one
        if os.path.exists(path):
            d = json.load(open(path))
            if d.get("date") == day.isoformat():
                out = {}
                for k, v in d["lines"].items():
                    parts = k.split("|")
                    if len(parts) == 2:
                        parts = ["pts"] + parts  # older cache format
                    out[(parts[0], parts[1], float(parts[2]))] = v
                return out
        return {}
    events, _ = _get("/events")
    todays = [e for e in events
              if dt.datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")).astimezone(ET).date() == day]
    raw = {}   # (player, line) -> {book: {"over": odds, "under": odds}}
    left = None
    for e in todays:
        d, left = _get(f"/events/{e['id']}/odds", regions="us", markets=MARKETS, oddsFormat="american")
        for b in d.get("bookmakers", []):
            for m in b.get("markets", []):
                stat = MARKET_STAT.get(m["key"])
                if not stat:
                    continue
                for o in m.get("outcomes", []):
                    if o.get("point") is None or not o.get("description"):
                        continue
                    k = (stat, norm_name(o["description"]), float(o["point"]))
                    side = "over" if o["name"].lower() == "over" else "under"
                    raw.setdefault(k, {}).setdefault(b["key"], {})[side] = o["price"]
    lines = {}
    for k, books in raw.items():
        fairs, overs = [], {}
        for book, s in books.items():
            if "over" not in s:
                continue
            overs[book] = s["over"]
            po = implied(s["over"])
            if "under" in s:
                pu = implied(s["under"])
                fairs.append(po / (po + pu))
            else:
                fairs.append(po / ONE_SIDED_MARGIN)
        if overs:
            lines[k] = {"books": overs, "fair": round(statistics.median(fairs), 4), "n_books": len(fairs)}
    os.makedirs(cache_dir, exist_ok=True)
    json.dump({"date": day.isoformat(), "credits_left": left,
               "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "lines": {f"{st}|{p}|{ln}": v for (st, p, ln), v in lines.items()}}, open(path, "w"))
    print(f"Odds API: {len(todays)} games, {len(lines)} player lines, credits left {left}")
    return lines


def attach(players, lines, stat="pts"):
    """Add book prices and value flags to each Polymarket line."""
    for p in players:
        key = norm_name(p["player"])
        for l in p["lines"]:
            b = lines.get((stat, key, float(l["line"])))
            if not b:
                continue
            l["books"] = b["books"]
            l["fair"] = b["fair"]
            l["n_books"] = b["n_books"]
            if "fanduel" in b["books"]:
                l["fd_odds"] = b["books"]["fanduel"]
                l["fd_value"] = round(b["fair"] - implied(b["books"]["fanduel"]), 4)
            best = max(b["books"].items(), key=lambda kv: -implied(kv[1]))
            l["best_book"] = {"book": BOOK_NAMES.get(best[0], best[0]), "odds": best[1],
                              "value": round(b["fair"] - implied(best[1]), 4)}
            if l.get("ask"):
                l["pm_value"] = round(b["fair"] - l["ask"], 4)


def fresh(cache_dir="site/data", max_age_min=75):
    """True if the sportsbook pull is recent enough to bet against (book prices move)."""
    path = os.path.join(cache_dir, "books.json")
    try:
        t = dt.datetime.fromisoformat(json.load(open(path))["fetched_at"])
    except Exception:
        return False
    return dt.datetime.now(dt.timezone.utc) - t <= dt.timedelta(minutes=max_age_min)
