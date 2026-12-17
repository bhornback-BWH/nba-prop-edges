"""Kalshi NBA player prop prices (free public market data, no account).

Kalshi lists "Player: 15+ points" style contracts (floor_strike 14.5, strike_type
"greater"), which line up with Polymarket's "O/U 14.5" lines.
"""
import datetime as dt

from .http import get_json
from .model import norm_name

BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = {"pts": "KXNBAPTS", "reb": "KXNBAREB", "ast": "KXNBAAST", "threes": "KXNBA3PT",
          "stl": "KXNBASTL", "blk": "KXNBABLK"}


def _f(x):
    try:
        v = float(x)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def prices(day: dt.date):
    """{(stat, norm_player, line): {"ask", "bid", "volume", "ticker"}} for games on `day`."""
    code = day.strftime("%y%b%d").upper()  # 26DEC17
    out = {}
    for stat, series in SERIES.items():
        cursor = ""
        for _ in range(20):
            d = get_json(f"{BASE}/markets?series_ticker={series}&status=open&limit=1000"
                         + (f"&cursor={cursor}" if cursor else ""))
            for m in d.get("markets", []):
                if f"-{code}" not in m.get("event_ticker", "") or m.get("strike_type") != "greater":
                    continue
                name = (m.get("title") or "").split(":")[0].strip()
                line = m.get("floor_strike")
                if not name or line is None:
                    continue
                out[(stat, norm_name(name), float(line))] = {
                    "ask": _f(m.get("yes_ask_dollars")), "bid": _f(m.get("yes_bid_dollars")),
                    "volume": round(_f(m.get("volume_fp")) or 0), "ticker": m.get("ticker"),
                    "event": m.get("event_ticker"),
                }
            cursor = d.get("cursor") or ""
            if not cursor:
                break
    return out


def attach(players, kp, stat):
    for p in players:
        key = norm_name(p["player"])
        for l in p["lines"]:
            k = kp.get((stat, key, float(l["line"])))
            if not k or not k["ask"]:
                continue
            l["kalshi_ask"], l["kalshi_bid"] = k["ask"], k["bid"]
            l["kalshi_url"] = f"https://kalshi.com/markets/{k['event'].split('-')[0].lower()}"
            # Kalshi charges a trading fee of about 7% x p x (1 - p) per contract
            eff = round(k["ask"] + 0.07 * k["ask"] * (1 - k["ask"]), 3)
            l["kalshi_eff"] = eff
            pm = l.get("ask")
            if pm is None or eff < pm:
                l["best_venue"], l["best_ask"] = "Kalshi", eff
            else:
                l["best_venue"], l["best_ask"] = "Polymarket", pm
            # two independent exchanges: their average mid price is a free "market says" number
            mids = [x for x in ((k["ask"] + k["bid"]) / 2 if k["bid"] else None,
                                (pm + l["bid"]) / 2 if pm and l.get("bid") and pm - l["bid"] <= 0.1 else None) if x]
            if mids:
                l["market_p"] = round(sum(mids) / len(mids), 3)
            if l.get("hit") is not None:
                l["edge_pm"] = l.get("edge")
                l["edge"] = round(l["hit"] - l["best_ask"], 4)
