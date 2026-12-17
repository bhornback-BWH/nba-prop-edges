"""Season box scores from ESPN's public NBA feed, cached on disk."""
import datetime as dt
import json
import os

from .http import get_json

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
CACHE = os.environ.get("NBA_CACHE_DIR", "data/cache")


def _cache_path(*parts):
    p = os.path.join(CACHE, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def scoreboard(day: dt.date, use_cache=True):
    """Games on a US date. Past dates are cached; today/future are always fetched."""
    path = _cache_path("scoreboard", f"{day:%Y%m%d}.json")
    today = dt.date.today()
    if use_cache and day < today - dt.timedelta(days=1) and os.path.exists(path):
        return json.load(open(path))
    d = get_json(f"{BASE}/scoreboard?dates={day:%Y%m%d}")
    games = []
    for e in d.get("events", []):
        comp = e["competitions"][0]
        teams = {c["homeAway"]: c["team"]["abbreviation"] for c in comp["competitors"]}
        games.append({
            "id": e["id"],
            "date": day.isoformat(),
            "start": e["date"],
            "home": teams.get("home"),
            "away": teams.get("away"),
            "final": e["status"]["type"]["name"] == "STATUS_FINAL",
            "regular_season": e.get("season", {}).get("type") == 2,
        })
    if day < today - dt.timedelta(days=1):
        json.dump(games, open(path, "w"))
    return games


def boxscore(game_id):
    """Compact per-player lines for a finished game (cached forever)."""
    path = _cache_path("box2", f"{game_id}.json")
    if os.path.exists(path):
        return json.load(open(path))
    d = get_json(f"{BASE}/summary?event={game_id}")
    teams = [t["team"]["abbreviation"] for t in d["boxscore"]["players"]]
    rows = []
    for i, side in enumerate(d["boxscore"]["players"]):
        team, opp = teams[i], teams[1 - i]
        st = side["statistics"][0]
        keys = st["keys"]
        for a in st["athletes"]:
            if a.get("didNotPlay") or not a.get("stats"):
                continue
            s = dict(zip(keys, a["stats"]))
            try:
                minutes = int(s.get("minutes") or 0)
            except ValueError:
                minutes = 0
            if minutes <= 0:
                continue
            rows.append({
                "player_id": a["athlete"]["id"],
                "name": a["athlete"]["displayName"],
                "pos": (a["athlete"].get("position") or {}).get("abbreviation", "?"),
                "team": team,
                "opp": opp,
                "starter": bool(a.get("starter")),
                "min": minutes,
                "pts": int(s.get("points") or 0),
                "reb": int(s.get("rebounds") or 0),
                "ast": int(s.get("assists") or 0),
                "threes": int((s.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted") or "0-0").split("-")[0] or 0),
                "stl": int(s.get("steals") or 0),
                "blk": int(s.get("blocks") or 0),
            })
    json.dump(rows, open(path, "w"))
    return rows


def season_logs(start: dt.date, end: dt.date, log=print):
    """All player game lines for regular-season games from start to end (inclusive)."""
    out = []
    day = start
    while day <= end:
        for g in scoreboard(day):
            if g["final"] and g["regular_season"]:
                for r in boxscore(g["id"]):
                    r = dict(r, game_id=g["id"], date=g["date"])
                    out.append(r)
        day += dt.timedelta(days=1)
    log(f"Loaded {len(out)} player-games from {start} to {end}")
    return out


def injuries():
    """{player_id: {"status": "Out"/"Day-To-Day"/..., "note": str}} from ESPN's injury report."""
    import re as _re
    d = get_json(f"{BASE}/injuries")
    out = {}
    for team in d.get("injuries", []):
        for i in team.get("injuries", []):
            a = i.get("athlete", {})
            href = (a.get("links") or [{}])[0].get("href", "")
            m = _re.search(r"/id/(\d+)", href)
            if m:
                out[m.group(1)] = {"status": i.get("status", ""), "note": i.get("shortComment", "")}
    return out
