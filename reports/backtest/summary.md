# Backtest 2026-11-10 to 2026-12-16

Bets are $1 on the Over at Polymarket's price 90 minutes before tip, plus 2¢ slippage, only on markets with at least $100 traded. The model only saw games before each date. Minimum 5 games of sample.

## The video's method (good matchups only) by minimum edge

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| edge ≥ 0% | 374 | 49.5% | 53.3% | 34.0¢ | +57.3% | +214.4 |
| edge ≥ 5% | 324 | 52.2% | 56.6% | 34.7¢ | +58.1% | +188.2 |
| edge ≥ 10% | 262 | 54.2% | 60.0% | 34.7¢ | +64.9% | +170.1 |
| edge ≥ 15% | 210 | 56.2% | 63.7% | 35.1¢ | +65.9% | +138.3 |
| edge ≥ 20% | 155 | 57.4% | 69.3% | 36.7¢ | +57.1% | +88.6 |
| edge ≥ 30% | 87 | 69.0% | 76.7% | 37.8¢ | +88.1% | +76.6 |

## Old method for comparison: hit rate only from games vs bottom-10 defenses (5+ games), edge ≥ 5%

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| old method | 252 | 47.6% | 62.4% | 34.8¢ | +44.8% | +112.9 |

## Same edge ≥ 5% rule, by matchup tier

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| favorable | 324 | 52.2% | 56.6% | 34.7¢ | +58.1% | +188.2 |
| neutral | 332 | 54.8% | 57.2% | 35.6¢ | +69.3% | +230.2 |
| tough | 299 | 56.5% | 55.1% | 34.4¢ | +75.7% | +226.2 |

## Teammate-out adjustment (good matchups, edge ≥ 5%)

| Group | Bets | Actual win % | Model said | Avg price | ROI per $1 | Profit ($1 bets) |
|---|---|---|---|---|---|---|
| with adjustment | 324 | 52.2% | 56.6% | 34.7¢ | +58.1% | +188.2 |
| without adjustment | 324 | 52.2% | 56.6% | 34.7¢ | +58.1% | +188.2 |

## Calibration: when the model says X%, how often does it hit? (good matchups, all lines)

| Model hit rate | Lines | Actual hit % | Avg price |
|---|---|---|---|
| 0-10% | 44 | 16% | 14¢ |
| 10-20% | 47 | 21% | 19¢ |
| 20-30% | 59 | 27% | 24¢ |
| 30-40% | 62 | 55% | 34¢ |
| 40-50% | 104 | 49% | 39¢ |
| 50-60% | 92 | 47% | 39¢ |
| 60-70% | 58 | 60% | 44¢ |
| 70-80% | 34 | 65% | 47¢ |
| 80-90% | 27 | 74% | 48¢ |
| 90-100% | 25 | 84% | 55¢ |

## Market calibration: when Polymarket priced it at X, how often did it hit? (all lines)

| Price | Lines | Actual hit % |
|---|---|---|
| 0-10¢ | 157 | 14% |
| 10-20¢ | 242 | 32% |
| 20-30¢ | 405 | 46% |
| 30-40¢ | 265 | 53% |
| 40-50¢ | 331 | 62% |
| 50-60¢ | 234 | 63% |
| 60-70¢ | 69 | 71% |
| 70-80¢ | 28 | 82% |
| 80-90¢ | 3 | 100% |
| 90-100¢ | 2 | 100% |
