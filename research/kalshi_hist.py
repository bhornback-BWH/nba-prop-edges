"""Download settled Kalshi NBA prop markets and their pre-game prices (cached).

python -m research.kalshi_hist  -> data/cache/kalshi/hist.json
Each row: stat, player, line, result, ticker, event, date, tip, ask, bid, volume (pre-tip)
"""
import datetime as dt, json, os, time, collections
from nba_prop_edges import espn
from nba_prop_edges.http import get_json
from nba_prop_edges.kalshi import BASE, SERIES
from nba_prop_edges.model import norm_name

K = {"WSH": "WAS", "GS": "GSW", "SA": "SAS", "NO": "NOP", "NY": "NYK", "UTAH": "UTA"}
OUT = os.path.join(espn.CACHE, "kalshi")
START, END = dt.date(2026, 10, 21), dt.date(2026, 12, 17)


def settled(series):
    path = os.path.join(OUT, f"settled-{series}.json")
    if os.path.exists(path):
        return json.load(open(path))
    lo = int(dt.datetime.combine(START, dt.time(0), dt.timezone.utc).timestamp())
    hi = int(dt.datetime.combine(END + dt.timedelta(days=2), dt.time(0), dt.timezone.utc).timestamp())
    out, cursor = [], ""
    while True:
        d = get_json(f"{BASE}/markets?series_ticker={series}&status=settled&limit=1000&min_close_ts={lo}&max_close_ts={hi}"
                     + (f"&cursor={cursor}" if cursor else ""))
        for m in d.get("markets", []):
            if m.get("strike_type") != "greater" or m.get("floor_strike") is None:
                continue
            out.append({"ticker": m["ticker"], "event": m["event_ticker"], "title": m.get("title", ""),
                        "line": float(m["floor_strike"]), "result": m.get("result"),
                        "volume": float(m.get("volume_fp") or 0)})
        cursor = d.get("cursor") or ""
        time.sleep(0.3)
        if not cursor:
            break
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(path, "w"))
    return out


def tip_times():
    """{(date_code, team_pair) : tip datetime utc}. date_code like 26DEC17 is the US date."""
    out = {}
    day = START
    while day <= END:
        for g in espn.scoreboard(day):
            code = day.strftime("%y%b%d").upper()
            out[(code, g["away"], g["home"])] = g["start"]
            out[(code, "pair", frozenset((g["away"], g["home"])))] = g["start"]
        day += dt.timedelta(days=1)
    return out


def main():
    rows = []
    for stat, series in SERIES.items():
        ms = settled(series)
        print(stat, len(ms), "settled markets", flush=True)
        for m in ms:
            m["stat"] = stat
        rows += ms
    tips = tip_times()
    # event ticker: KXNBAPTS-26DEC17ATLDEN  -> date 26DEC17, teams ATL / DEN (Kalshi codes may differ from ESPN)
    by_code = collections.defaultdict(list)
    for k, v in tips.items():
        if k[1] == "pair":
            by_code[k[0]].append((k[2], v))
    def tip_for(ev):
        part = ev.split("-")[1]
        code, teams = part[:7], part[7:]
        for pair, start in by_code.get(code, []):
            if any(K.get(t, t) in teams for t in pair):
                return code, start
        return code, None
    cpath = os.path.join(OUT, "candles.json")
    cache = json.load(open(cpath)) if os.path.exists(cpath) else {}
    todo = []
    for r in rows:
        code, start = tip_for(r["event"])
        r["date"] = dt.datetime.strptime(code, "%y%b%d").date().isoformat()
        r["tip"] = start
        r["player"] = r["title"].split(":")[0].strip()
        if start and r["ticker"] not in cache:
            todo.append(r)
    print(len(rows), "rows;", sum(1 for r in rows if not r["tip"]), "without tip;", len(todo), "to fetch", flush=True)
    by_tip = collections.defaultdict(list)
    for r in todo:
        by_tip[r["tip"]].append(r["ticker"])
    n = 0
    for tip, tickers in by_tip.items():
        t = int(dt.datetime.fromisoformat(tip.replace("Z", "+00:00")).timestamp())
        for i in range(0, len(tickers), 100):
            chunk = tickers[i:i + 100]
            for attempt in range(5):
                try:
                    d = get_json(f"{BASE}/markets/candlesticks?market_tickers={','.join(chunk)}"
                                 f"&start_ts={t - 4*3600}&end_ts={t}&period_interval=60")
                    break
                except Exception as e:
                    time.sleep(2 * (attempt + 1))
            else:
                continue
            for m in d.get("markets", []):
                cache[m["market_ticker"]] = [
                    {"ts": c["end_period_ts"], "ask": c["yes_ask"].get("close_dollars"), "bid": c["yes_bid"].get("close_dollars"),
                     "vol": c.get("volume_fp")} for c in m.get("candlesticks", [])]
            for tk in chunk:
                cache.setdefault(tk, [])
            n += 1
            time.sleep(0.25)
            if n % 20 == 0:
                json.dump(cache, open(cpath, "w")); print("batches", n, flush=True)
    json.dump(cache, open(cpath, "w"))
    out = []
    for r in rows:
        cs = cache.get(r["ticker"]) or []
        if not r["tip"] or not cs:
            continue
        t = int(dt.datetime.fromisoformat(r["tip"].replace("Z", "+00:00")).timestamp())
        pre = [c for c in cs if c["ts"] <= t - 30 * 60 and c["ask"]]
        if not pre:
            continue
        c = pre[-1]
        out.append(dict(r, ask=float(c["ask"]), bid=float(c["bid"] or 0), vol_pre=sum(float(x["vol"] or 0) for x in cs)))
    json.dump(out, open(os.path.join(OUT, "hist.json"), "w"))
    print("priced rows", len(out))


if __name__ == "__main__":
    main()
