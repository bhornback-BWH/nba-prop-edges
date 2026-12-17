# Backtest 2026-11-10 to 2026-12-16

Bets are $1 on the Over at Polymarket's price 90 minutes before tip, plus 2¢ slippage, only on markets with at least $100 traded. The model only saw games before each date. Minimum 5 games of sample.

## The video's method (good matchups only) by minimum edge

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| edge ≥ 0% | 315 | 49.5% | 58.8% | 34.9¢ | +54.0% | +170.2 |
| edge ≥ 5% | 267 | 49.8% | 62.6% | 34.8¢ | +52.5% | +140.2 |
| edge ≥ 10% | 230 | 52.2% | 66.7% | 35.6¢ | +54.5% | +125.3 |
| edge ≥ 15% | 196 | 55.1% | 70.6% | 36.2¢ | +60.0% | +117.5 |
| edge ≥ 20% | 164 | 56.7% | 73.2% | 35.6¢ | +69.5% | +113.9 |
| edge ≥ 30% | 111 | 60.4% | 79.4% | 35.6¢ | +81.3% | +90.2 |

## Same edge ≥ 5% rule, by matchup tier

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| favorable | 267 | 49.8% | 62.6% | 34.8¢ | +52.5% | +140.2 |
| neutral | 237 | 47.7% | 61.2% | 34.9¢ | +45.4% | +107.6 |
| tough | 210 | 56.7% | 58.5% | 33.3¢ | +81.2% | +170.5 |

## Teammate-out adjustment (good matchups, edge ≥ 5%)

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| with adjustment | 267 | 49.8% | 62.6% | 34.8¢ | +52.5% | +140.2 |
| without adjustment | 261 | 49.0% | 62.7% | 34.7¢ | +50.9% | +132.8 |

## Calibration: when the model says X%, how often does it hit? (good matchups, all lines)

| Model hit rate | Lines | Actual hit % | Avg price |
|---|---|---|---|
| 0-10% | 32 | 22% | 17¢ |
| 10-20% | 41 | 24% | 17¢ |
| 20-30% | 44 | 34% | 26¢ |
| 30-40% | 37 | 43% | 33¢ |
| 40-50% | 45 | 42% | 32¢ |
| 50-60% | 55 | 47% | 41¢ |
| 60-70% | 69 | 48% | 42¢ |
| 70-80% | 32 | 62% | 43¢ |
| 80-90% | 50 | 72% | 42¢ |
| 90-100% | 27 | 70% | 51¢ |

## Market calibration: when Polymarket priced it at X, how often did it hit? (all lines)

| Price | Lines | Actual hit % |
|---|---|---|
| 0-10¢ | 119 | 15% |
| 10-20¢ | 174 | 35% |
| 20-30¢ | 287 | 48% |
| 30-40¢ | 176 | 53% |
| 40-50¢ | 211 | 59% |
| 50-60¢ | 142 | 63% |
| 60-70¢ | 36 | 75% |
| 70-80¢ | 16 | 88% |
| 80-90¢ | 1 | 100% |
| 90-100¢ | 1 | 100% |
