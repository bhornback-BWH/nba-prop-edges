"""Two-leg parlays priced -110 to -200, ranked by the calibrated chance both legs hit.

Legs are Overs from any matchup. Legs are treated as independent, so by default the two
legs must come from different games. Polymarket prices stand in for the book's prices;
each parlay also carries "fair odds" so you can compare with what FanDuel offers.
"""
import itertools

from .calibration import calibrate

LO_Q, HI_Q = 110 / 210, 200 / 300   # -110 -> 52.4%, -200 -> 66.7% implied


def american(q):
    if q is None or q <= 0 or q >= 1:
        return None
    return round(-100 * q / (1 - q)) if q >= 0.5 else round(100 * (1 - q) / q)


def legs_from(players, min_games=10, min_liq=100):
    legs = []
    if isinstance(players, dict):
        players = [p for ps in players.values() for p in ps]
    for p in players:
        for l in p["lines"]:
            if l["ask"] is None or l["hit"] is None or l["n"] < min_games or l["liquidity"] < min_liq:
                continue
            if not (0.55 <= l["ask"] <= 0.95):
                continue
            legs.append({"stat": p.get("stat", "pts"), "player": p["player"], "player_id": p["player_id"], "team": p["team"], "opp": p["opp"],
                         "game": "-".join(sorted([p["team"], p["opp"]])), "verdict": p["verdict"],
                         "line": l["line"], "ask": l["ask"], "hit": l["hit"], "p": l["p"] if l.get("p") is not None else calibrate(l["hit"]),
                         "n": l["n"], "liquidity": l["liquidity"], "url": l.get("url")})
    return legs


def build(legs, top=25, same_game=False):
    out = []
    for a, b in itertools.combinations(legs, 2):
        if a["player_id"] == b["player_id"]:
            continue
        if not same_game and a["game"] == b["game"]:
            continue
        q = a["ask"] * b["ask"]
        if not (LO_Q <= q <= HI_Q):
            continue
        p = a["p"] * b["p"]
        out.append({"legs": sorted([a, b], key=lambda x: -x["p"]), "price": round(q, 4), "odds": american(q),
                    "prob": round(p, 4), "fair_odds": american(p), "ev": round(p / q - 1, 4)})
    out.sort(key=lambda x: (-x["prob"], -x["ev"]))
    # don't let one star leg fill the whole list: at most 3 parlays per leg
    used, picked = {}, []
    for x in out:
        keys = [(l["player_id"], l["stat"], l["line"]) for l in x["legs"]]
        if any(used.get(k, 0) >= 3 for k in keys):
            continue
        for k in keys:
            used[k] = used.get(k, 0) + 1
        picked.append(x)
        if len(picked) >= top:
            break
    return picked
