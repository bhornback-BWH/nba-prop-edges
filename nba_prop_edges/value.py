"""Value finder: bets that pay more than the fair price.

Backtest (reports/backtest/kalshi.md): Kalshi's mid price was calibrated within about one point
on 63,654 settled props, and no stats model beat it. So the fair chance of each line is Kalshi's
mid (or the sportsbook consensus when Kalshi has no tight market), and a bet is value only when
another venue charges less than that after its fees.

Settlement differences matter:
  * Kalshi and sportsbooks void (or settle at fair) if the player doesn't play.
  * Polymarket settles "No" if he doesn't play, so Polymarket's Over is worth
    P(plays) x fair, and its Under is worth 1 - P(plays) x fair. Players on the injury
    report are skipped for Polymarket because P(plays) is unknown.
"""
import datetime as dt

from .books import implied, BOOK_NAMES
from .model import norm_name

PM_FEE, K_FEE = 0.05, 0.07
MIN_EV = 0.03          # after fees; leaves room for the fair price being a point off
MAX_K_SPREAD = 0.06    # Kalshi market must be tight enough that its mid means something
P_PLAYS_HEALTHY = 0.985
MIN_DEPTH = 20         # dollars available near the quoted price


def _cost(p, fee):
    return p + fee * p * (1 - p)


def find(props, markets_by_stat, kp, books_fresh=True):
    """props: {stat: [player dicts from analyze, with lines carrying kalshi/books fields]}."""
    out = []
    for stat, players in props.items():
        pm_by = {}
        for m in markets_by_stat.get(stat, []):
            pm_by[(norm_name(m["player"]), float(m["line"]))] = m
        for p in players:
            key = norm_name(p["player"])
            healthy = not p.get("injury")
            for l in p["lines"]:
                k = kp.get((stat, key, float(l["line"])))
                fair, src, unc = None, None, 0.0
                if k and k.get("ask") and k.get("bid") and k["ask"] - k["bid"] <= MAX_K_SPREAD:
                    fair, src, unc = (k["ask"] + k["bid"]) / 2, "Kalshi", (k["ask"] - k["bid"]) / 2
                elif books_fresh and l.get("fair") is not None and (l.get("n_books") or 0) >= 2:
                    fair, src, unc = l["fair"], "sportsbooks", 0.02
                if fair is None or not (0.04 <= fair <= 0.96):
                    continue
                offers = []
                m = pm_by.get((key, float(l["line"])))
                if m and m.get("book") and healthy:
                    pp = P_PLAYS_HEALTHY
                    if m.get("yes_ask") and (m.get("yes_depth") or 0) >= MIN_DEPTH:
                        offers.append(("Over", "Polymarket", m["yes_ask"], _cost(m["yes_ask"], PM_FEE), pp * fair,
                                       m["yes_depth"], f"https://polymarket.com/event/{m['slug']}"))
                    if m.get("no_ask") and (m.get("no_depth") or 0) >= MIN_DEPTH:
                        offers.append(("Under", "Polymarket", m["no_ask"], _cost(m["no_ask"], PM_FEE), 1 - pp * fair,
                                       m["no_depth"], f"https://polymarket.com/event/{m['slug']}"))
                if src != "Kalshi" and k and k.get("ask"):
                    url = f"https://kalshi.com/markets/{k['event'].split('-')[0].lower()}"
                    offers.append(("Over", "Kalshi", k["ask"], _cost(k["ask"], K_FEE), fair, k.get("volume"), url))
                    if k.get("bid"):
                        offers.append(("Under", "Kalshi", 1 - k["bid"], _cost(1 - k["bid"], K_FEE), 1 - fair, k.get("volume"), url))
                for book, odds in (l.get("books") or {}).items():
                    if src == "sportsbooks" or not books_fresh:
                        break  # consensus can't be value against itself; old book prices have moved
                    offers.append(("Over", BOOK_NAMES.get(book, book), implied(odds), implied(odds), fair, None, None))
                for side, venue, price, cost, fside, depth, url in offers:
                    if not (0.05 <= cost <= 0.95):
                        continue
                    ev = fside / cost - 1
                    # demand more when the fair price itself is fuzzy (wide Kalshi spread)
                    if ev < MIN_EV or ev - unc / cost < MIN_EV - 0.01:
                        continue
                    out.append({
                        "stat": stat, "player": p["player"], "player_id": p["player_id"], "team": p["team"],
                        "opp": p["opp"], "pos": p["pos"], "game_start": p["game_start"], "line": l["line"],
                        "side": side, "venue": venue, "price": round(price, 4), "cost": round(cost, 4),
                        "fair": round(fside, 4), "fair_src": src, "ev": round(ev, 4),
                        "depth": round(depth) if depth else None, "url": url, "verdict": p["verdict"],
                        "proj": p.get("proj"), "check": ev >= 0.25,
                    })
    # once a game tips, exchange prices are live in-game prices: not what this finder is for
    now = dt.datetime.now(dt.timezone.utc)
    out = [v for v in out if not v["game_start"] or _ts(v["game_start"]) > now + dt.timedelta(minutes=5)]
    out.sort(key=lambda v: -v["ev"])
    return out


def _ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
