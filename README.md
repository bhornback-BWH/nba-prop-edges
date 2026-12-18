# nba-prop-edges

Finds NBA player **points** props where the matchup is favorable and the market price looks too low.

Method (based on Linemaker Sports' "Easiest Way to Predict an NBA Players Points"):

1. Rank every defense by points allowed per game to each position (G / F / C, from ESPN).
2. Keep players whose opponent tonight is **bottom 10** at defending their position.
3. True probability = how often the player scored over the line in games vs bottom-10 defenses at his position.
4. Edge = true probability − Polymarket "Yes" ask price (the price is the implied probability).

Data: ESPN public NBA feed (box scores, positions) and Polymarket's public Gamma API (no keys needed).

## The app

`site/` is a static web app (no build step) that reads `site/data/board.json`. It has two views:

- **Best bets**: lines in good matchups (opponent bottom 10 vs the player's position), ranked by edge.
- **All matchups**: every rotation player on tonight's slate with a Good / Average / Tough verdict and a written summary.

GitHub Actions (`.github/workflows/nightly.yml`) rebuilds it at 12 AM (midnight) and 2 PM Pacific and publishes it with GitHub Pages. Run it by hand from the Actions tab with "Run workflow".

Preview locally: `python3 -m http.server -d site` then open http://localhost:8000.

## Run

```
python3 -m nba_prop_edges.run                 # tonight (US Eastern date)
python3 -m nba_prop_edges.run --date 2026-12-17 --min-games 5 --min-edge 0.05
```

Writes `reports/<date>.md` (ranked edges), `reports/<date>.csv` (all bottom-10 lines) and `site/data/board.json` (every player, for the app). The first run caches the season's box scores in `data/cache/` (about 3 minutes); later runs are fast.

Python 3.9+ and the standard library only.

## Known limits

- ESPN only labels positions G / F / C, not PG/SG/SF/PF.
- Early-season samples vs bottom-10 defenses are small (often 5 to 10 games), so edges are noisy until backtested.
- Polymarket liquidity is thin on many lines; check the order book before betting size.

## Backtest

`python3 -m nba_prop_edges.backtest --start 2026-11-10` replays each past slate using only earlier games, prices from Polymarket's price history 90 minutes before tip (+2¢ slippage), and markets with $100+ traded. Results go to `reports/backtest/summary.md`.

Caveat: historical Polymarket prices are last-trade/mid prices on thin books, not the ask you could actually buy at, and they look systematically low (20-30¢ lines hit 48%). Treat backtest ROI as unreliable; the calibration tables are the useful part.
