"""Open NBA player prop markets from Polymarket's public Gamma API, priced from the real
CLOB order books (no key).

Gamma's bestAsk/bestBid summary can lag the book, so prices come from clob.polymarket.com
/books when it's reachable; Gamma's numbers are only a fallback.
"""
import json
import re
import urllib.request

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
                "tokens": json.loads(m.get("clobTokenIds") or "[]"),
            })
        if len(page) < 100 or offset >= 1900:
            break
        offset += 100
    return out


CLOB = "https://clob.polymarket.com"
BUDGET = 50.0  # dollars: quote the average price to buy this much, not just the top tick


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "User-Agent": "nba-prop-edges/0.1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fill(asks, budget=BUDGET):
    """Average price to spend `budget` walking up the asks, and dollars available within 3c of the best."""
    asks = sorted(((float(a["price"]), float(a["size"])) for a in asks), key=lambda x: x[0])
    asks = [a for a in asks if a[0] < 0.99]
    if not asks:
        return None, 0.0
    spent = shares = 0.0
    for px, sz in asks:
        take = min(sz, (budget - spent) / px)
        spent += take * px
        shares += take
        if spent >= budget - 1e-9:
            break
    depth = sum(px * sz for px, sz in asks if px <= asks[0][0] + 0.03)
    return (spent / shares if shares else None), round(depth)


def books(tokens):
    """{token: {"ask": avg fill price for $50, "best": top ask, "bid": best bid, "depth": $ near best}}"""
    out = {}
    for i in range(0, len(tokens), 200):
        chunk = tokens[i:i + 200]
        for b in _post(f"{CLOB}/books", [{"token_id": t} for t in chunk]):
            bids = [float(x["price"]) for x in b.get("bids", []) if float(x["price"]) > 0.01]
            avg, depth = fill(b.get("asks", []))
            best = min((float(a["price"]) for a in b.get("asks", []) if float(a["price"]) < 0.99), default=None)
            out[b["asset_id"]] = {"ask": avg, "best": best, "bid": max(bids) if bids else None, "depth": depth}
    return out


def price_from_books(mkts):
    """Replace Gamma's summary prices with the order book's. Adds no_ask/no_bid for the Under."""
    toks = [t for m in mkts for t in m.get("tokens", [])[:2]]
    try:
        bk = books(toks)
    except Exception as e:  # CLOB unreachable: keep Gamma's numbers
        print(f"Polymarket order books unavailable, using Gamma prices: {e}")
        return mkts
    for m in mkts:
        if len(m.get("tokens", [])) < 2:
            continue
        y, n = bk.get(m["tokens"][0]), bk.get(m["tokens"][1])
        if not y or not n:
            continue
        m["yes_ask"], m["yes_bid"], m["yes_depth"] = y["ask"], y["bid"], y["depth"]
        m["no_ask"], m["no_bid"], m["no_depth"] = n["ask"], n["bid"], n["depth"]
        m["book"] = True
    return mkts
