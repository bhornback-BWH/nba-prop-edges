"""Open NBA player points markets from Polymarket's public Gamma API (no key)."""
import re

from .http import get_json

BASE = "https://gamma-api.polymarket.com"
Q_RE = re.compile(r"^(?P<name>.+?):\s*Points O/U\s*(?P<line>[\d.]+)\s*$")
ANY_RE = re.compile(r"^(?P<name>.+?):\s*(?P<label>[A-Za-z0-9 -]+?)\s*O/U\s*(?P<line>[\d.]+)\s*$")
# our stat key -> Polymarket sports_market_type
TYPES = {"pts": "points", "reb": "rebounds", "ast": "assists", "threes": "threes", "stl": "steals", "blk": "blocks"}


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def points_markets():
    return markets("pts")


def markets(stat="pts"):
    out, offset = [], 0
    while True:
        page = get_json(f"{BASE}/markets?sports_market_types={TYPES[stat]}&closed=false&limit=100&offset={offset}")
        if not isinstance(page, list) or not page:
            break
        for m in page:
            mt = ANY_RE.match(m.get("question", ""))
            if not mt:
                continue
            ev = (m.get("events") or [{}])[0]
            out.append({
                "player": mt["name"].strip(),
                "line": _f(m.get("line")) or float(mt["line"]),
                "yes_ask": _f(m.get("bestAsk")),   # price you pay to buy Yes (Over)
                "yes_bid": _f(m.get("bestBid")),
                "liquidity": _f(m.get("liquidity")) or 0.0,
                "game_start": m.get("gameStartTime"),
                "event": ev.get("title"),
                "slug": ev.get("slug") or m.get("slug"),
            })
        if len(page) < 100 or offset >= 1900:
            break
        offset += 100
    return out
