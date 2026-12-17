# nba-prop-edges

Finds NBA player **points** props where the matchup is favorable and the market price looks too low.

Method (based on Linemaker Sports' "Easiest Way to Predict an NBA Players Points"):

1. Rank every defense by points allowed per game to each position (G / F / C, from ESPN).
2. Keep players whose opponent tonight is **bottom 10** at defending their position.
3. True probability = how often the player scored over the line in games vs bottom-10 defenses at his position.
4. Edge = true probability − Polymarket "Yes" ask price (the price is the implied probability).

Data: ESPN public NBA feed (box scores, positions) and Polymarket's public Gamma API (no keys needed).

## Run

```
python3 -m nba_prop_edges.run                 # tonight (US Eastern date)
python3 -m nba_prop_edges.run --date 2026-12-17 --min-games 5 --min-edge 0.05
```

Writes `reports/<date>.md` (ranked edges) and `reports/<date>.csv` (all bottom-10 lines). The first run caches the season's box scores in `data/cache/` (about 3 minutes); later runs are fast.

Python 3.9+ and the standard library only.

## Known limits

- ESPN only labels positions G / F / C, not PG/SG/SF/PF.
- Early-season samples vs bottom-10 defenses are small (often 5 to 10 games), so edges are noisy until backtested.
- Polymarket liquidity is thin on many lines; check the order book before betting size.
