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
            # two independent exchanges: their average mid price is a free "market says" number
            pm, pmb = l.get("ask"), l.get("bid")
            mids = [x for x in ((k["ask"] + k["bid"]) / 2 if k["bid"] else None,
                                (pm + pmb) / 2 if pm and pmb and pm - pmb <= 0.1 else None) if x]
            if mids:
                l["market_p"] = round(sum(mids) / len(mids), 3)
            l["kalshi_volume"] = k["volume"]



# Taker fees as of Dec 2026: Kalshi ~7% x p x (1-p); Polymarket sports 5% x p x (1-p).
K_FEE, PM_FEE = 0.07, 0.05


def eff(price, rate):
    return round(price + rate * price * (1 - price), 4) if price else None


def choose_venue(players):
    """Pick where to buy each Over and say why. Edge uses the price after fees at that venue."""
    for p in players:
        for l in p["lines"]:
            pm = eff(l.get("ask"), PM_FEE)
            ks = eff(l.get("kalshi_ask"), K_FEE)
            # Polymarket settles a prop "No" if the player doesn't play; Kalshi settles it at a fair
            # price. So for anyone on the injury report Polymarket's Over is cheaper for a real reason
            # (no-show risk), and comparing the two prices would be misleading.
            if pm is not None and p.get("injury"):
                l["pm_dnp_risk"], l["pm_ask"] = True, l["ask"]
                pm = None
            pm_thin = pm is not None and ((l["depth"] < 50) if l.get("depth") is not None
                                           else ((l.get("bid") or 0) <= 0.02 or l.get("liquidity", 0) < 250))
            k_thin = ks is not None and (l.get("kalshi_volume") or 0) < 250
            opts = [(v, name, thin) for v, name, thin in ((pm, "Polymarket", pm_thin), (ks, "Kalshi", k_thin)) if v]
            if not opts:
                continue
            stale = (f" Polymarket's Over is {l['pm_ask']*100:.0f}¢ there, but Polymarket counts a no-show as a loss "
                     f"and he's {p['injury']['status'].lower()}, so it isn't comparable.") if l.get("pm_dnp_risk") else ""
            opts.sort(key=lambda o: o[0])
            best, other = opts[0], (opts[1] if len(opts) > 1 else None)
            # a cheaper price on a thin book often isn't really there; prefer the deep one if within 1c
            if other and best[2] and not other[2] and other[0] - best[0] < 0.01:
                best, other = other, best
            l["best_venue"], l["best_ask"] = best[1], best[0]
            l["pm_eff"], l["kalshi_eff"] = pm, ks
            if other:
                gap = other[0] - best[0]
                l["venue_gap"] = round(gap, 4)
                more = (1 / best[0]) / (1 / other[0]) - 1
                if gap < 0.005:
                    l["venue_note"] = f"Same price on both after fees ({round(best[0]*100)}¢); {best[1]} has the deeper market." if not best[2] else f"Same price on both after fees ({round(best[0]*100)}¢)."
                else:
                    l["venue_note"] = (f"Buy on {best[1]}: {best[0]*100:.1f}¢ vs {other[0]*100:.1f}¢ on {other[1]} after fees, "
                                       f"{more*100:.0f}% more payout.")
                if best[2]:
                    l["venue_note"] += f" {best[1]}'s order book is thin here, so check the price before you buy."
            else:
                l["venue_note"] = f"Only on {best[1]} ({best[0]*100:.1f}¢ after fees)."
            l["venue_note"] += stale
            if l.get("p") is not None:
                l["edge_pm"] = round(l["p"] - pm, 4) if pm else None
                l["edge"] = round(l["p"] - best[0], 4)
        # venue prices can change which line is best, so rewrite the summary with them
        from .analysis import summarize
        p["best"] = max((l for l in p["lines"] if l.get("edge") is not None), key=lambda l: l["edge"], default=None)
        p["summary"] = summarize(p, p.get("stat", "pts"))
