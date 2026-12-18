# Kalshi backtest, Nov 3 - Dec 17 2026

63,654 settled Kalshi player props with a real two-sided book (spread <= 10c), priced 30-90 min before tip. Fees 7%*p*(1-p). Model = projection.py (minutes x per-minute rate, negative binomial). Players who didn't play are excluded.

## Findings
- Kalshi's mid price is almost perfectly calibrated in every price bucket and every stat (within ~1 point).
- Log loss: market 0.485, new model 0.495-0.505, old hit-rate model 0.513-0.541. Blending the model into the market price doesn't improve it.
- No model-edge betting rule is profitable on both months after fees; buying at the ask loses 1-28% depending on price, least on heavy favorites (YES >= 75c, about -1%) and NO on longshots (about -1.5%).

```
63654 priced lines; 41516 train (Nov), 22138 test (Dec)

== train: log loss (lower is better)
  market mid 0.4859
  old model  0.5412
  blend w=0.0 0.4859
  blend w=0.1 0.4863
  blend w=0.2 0.4869
  blend w=0.3 0.4880
  blend w=0.4 0.4894
  blend w=0.5 0.4912
  blend w=0.7 0.4957
  blend w=1.0 0.5047

== test: log loss (lower is better)
  market mid 0.4851
  old model  0.5129
  blend w=0.0 0.4851
  blend w=0.1 0.4850
  blend w=0.2 0.4851
  blend w=0.3 0.4855
  blend w=0.4 0.4862
  blend w=0.5 0.4871
  blend w=0.7 0.4895
  blend w=1.0 0.4948
w=0.2 th=0.02 yes  train    93 bets  win  59.1%  model  58.8%  avg cost 56.2c  ROI  +3.9% (+-9.8)  ||  test    65 bets  win  61.5%  model  66.1%  avg cost 63.5c  ROI  +2.6% (+-12.6)
w=0.2 th=0.02 no   train   752 bets  win  53.9%  model  63.9%  avg cost 60.3c  ROI -11.6% (+-3.5)  ||  test   184 bets  win  57.1%  model  64.4%  avg cost 61.1c  ROI  -5.4% (+-7.0)
w=0.2 th=0.04 yes  train     4 bets  win  50.0%  model  61.6%  avg cost 57.4c  ROI -16.5% (+-48.5)  ||  test     1 bets  win 100.0%  model  76.0%  avg cost 71.5c  ROI +39.9% (+-0.0)
w=0.2 th=0.04 no   train   187 bets  win  49.7%  model  64.7%  avg cost 58.8c  ROI -19.2% (+-6.5)  ||  test    36 bets  win  61.1%  model  66.3%  avg cost 60.6c  ROI  +0.3% (+-14.6)
w=0.2 th=0.06 yes  train 0 bets  ||  test 0 bets
w=0.2 th=0.06 no   train    60 bets  win  48.3%  model  66.0%  avg cost 57.6c  ROI -19.3% (+-11.7)  ||  test    12 bets  win  58.3%  model  70.0%  avg cost 62.5c  ROI  -5.9% (+-24.9)
w=0.2 th=0.08 yes  train 0 bets  ||  test 0 bets
w=0.2 th=0.08 no   train    29 bets  win  58.6%  model  68.3%  avg cost 58.2c  ROI  -4.1% (+-16.2)  ||  test     3 bets  win  66.7%  model  64.6%  avg cost 55.7c  ROI +26.9% (+-65.5)
w=0.2 th=0.10 yes  train 0 bets  ||  test 0 bets
w=0.2 th=0.10 no   train    14 bets  win  57.1%  model  64.9%  avg cost 53.3c  ROI  +4.6% (+-26.7)  ||  test 0 bets
w=0.3 th=0.02 yes  train   691 bets  win  49.1%  model  53.8%  avg cost 50.8c  ROI  -2.5% (+-4.6)  ||  test   443 bets  win  59.1%  model  59.2%  avg cost 56.2c  ROI +17.0% (+-6.7)
w=0.3 th=0.02 no   train  2309 bets  win  52.5%  model  62.0%  avg cost 58.0c  ROI -12.3% (+-2.1)  ||  test   642 bets  win  53.1%  model  61.2%  avg cost 57.6c  ROI -10.7% (+-4.1)
w=0.3 th=0.04 yes  train   105 bets  win  60.0%  model  59.3%  avg cost 54.5c  ROI  +9.4% (+-9.6)  ||  test    61 bets  win  50.8%  model  62.3%  avg cost 57.5c  ROI  -7.0% (+-14.0)
w=0.3 th=0.04 no   train   737 bets  win  50.6%  model  63.7%  avg cost 57.5c  ROI -13.4% (+-3.6)  ||  test   179 bets  win  54.7%  model  64.3%  avg cost 58.3c  ROI  -3.3% (+-7.5)
w=0.3 th=0.06 yes  train    12 bets  win  58.3%  model  61.0%  avg cost 54.3c  ROI +11.2% (+-31.9)  ||  test     5 bets  win  60.0%  model  55.4%  avg cost 48.8c  ROI +35.4% (+-64.2)
w=0.3 th=0.06 no   train   286 bets  win  49.3%  model  64.7%  avg cost 56.2c  ROI -14.6% (+-5.7)  ||  test    63 bets  win  58.7%  model  65.7%  avg cost 57.6c  ROI  +2.4% (+-12.1)
w=0.3 th=0.08 yes  train     1 bets  win   0.0%  model  44.7%  avg cost 36.6c  ROI -100.0% (+-0.0)  ||  test 0 bets
w=0.3 th=0.08 no   train   109 bets  win  46.8%  model  66.9%  avg cost 55.7c  ROI -20.3% (+-8.7)  ||  test    24 bets  win  58.3%  model  68.3%  avg cost 58.0c  ROI  -3.5% (+-17.8)
w=0.3 th=0.10 yes  train 0 bets  ||  test 0 bets
w=0.3 th=0.10 no   train    58 bets  win  46.6%  model  69.5%  avg cost 56.1c  ROI -18.2% (+-12.5)  ||  test    12 bets  win  58.3%  model  71.7%  avg cost 59.8c  ROI  +1.7% (+-26.9)
w=0.5 th=0.02 yes  train  2974 bets  win  43.3%  model  49.4%  avg cost 45.5c  ROI  -8.0% (+-2.5)  ||  test  1772 bets  win  46.6%  model  50.8%  avg cost 47.0c  ROI  +5.9% (+-4.1)
w=0.5 th=0.02 no   train  6072 bets  win  54.0%  model  62.3%  avg cost 57.4c  ROI  -7.8% (+-1.4)  ||  test  2048 bets  win  56.5%  model  61.4%  avg cost 57.0c  ROI  -1.6% (+-2.4)
w=0.5 th=0.04 yes  train  1038 bets  win  46.2%  model  53.5%  avg cost 47.7c  ROI  -2.0% (+-4.1)  ||  test   614 bets  win  53.3%  model  58.2%  avg cost 52.4c  ROI  +7.9% (+-5.5)
w=0.5 th=0.04 no   train  2950 bets  win  51.4%  model  62.7%  avg cost 55.7c  ROI  -9.5% (+-2.0)  ||  test   815 bets  win  52.4%  model  61.6%  avg cost 55.0c  ROI  -6.8% (+-3.8)
w=0.5 th=0.06 yes  train   342 bets  win  48.8%  model  56.9%  avg cost 49.3c  ROI  -2.0% (+-6.2)  ||  test   219 bets  win  55.7%  model  61.6%  avg cost 54.2c  ROI +11.1% (+-8.8)
w=0.5 th=0.06 no   train  1474 bets  win  48.1%  model  63.7%  avg cost 54.6c  ROI -15.5% (+-2.6)  ||  test   359 bets  win  48.7%  model  62.7%  avg cost 53.9c  ROI -11.5% (+-5.7)
w=0.5 th=0.08 yes  train   115 bets  win  52.2%  model  61.3%  avg cost 52.0c  ROI  -2.0% (+-9.5)  ||  test    59 bets  win  47.5%  model  63.6%  avg cost 54.3c  ROI  -6.8% (+-14.8)
w=0.5 th=0.08 no   train   722 bets  win  46.4%  model  65.0%  avg cost 53.5c  ROI -14.6% (+-3.9)  ||  test   166 bets  win  51.2%  model  65.7%  avg cost 54.6c  ROI  -4.7% (+-8.1)
w=0.5 th=0.10 yes  train    22 bets  win  50.0%  model  60.8%  avg cost 49.3c  ROI  -5.8% (+-22.0)  ||  test    10 bets  win  50.0%  model  65.1%  avg cost 53.7c  ROI  +8.5% (+-39.6)
w=0.5 th=0.10 no   train   378 bets  win  46.0%  model  67.0%  avg cost 53.1c  ROI -12.9% (+-5.7)  ||  test    91 bets  win  56.0%  model  66.9%  avg cost 53.9c  ROI  +7.4% (+-11.5)
w=1.0 th=0.02 yes  train  8046 bets  win  40.9%  model  49.0%  avg cost 42.8c  ROI  -9.3% (+-1.7)  ||  test  4886 bets  win  41.6%  model  48.9%  avg cost 43.0c  ROI  -2.5% (+-2.6)
w=1.0 th=0.02 no   train 12097 bets  win  55.5%  model  65.6%  avg cost 58.2c  ROI  -5.9% (+-1.0)  ||  test  4779 bets  win  55.5%  model  63.5%  avg cost 57.1c  ROI  -3.8% (+-1.7)
w=1.0 th=0.04 yes  train  5204 bets  win  40.6%  model  50.5%  avg cost 42.5c  ROI  -9.4% (+-2.1)  ||  test  2908 bets  win  41.1%  model  51.1%  avg cost 43.2c  ROI  -2.3% (+-3.2)
w=1.0 th=0.04 no   train  8413 bets  win  52.3%  model  65.1%  avg cost 55.6c  ROI  -7.5% (+-1.2)  ||  test  3015 bets  win  53.9%  model  63.2%  avg cost 54.7c  ROI  -3.1% (+-2.0)
w=1.0 th=0.06 yes  train  3291 bets  win  40.2%  model  52.4%  avg cost 42.6c  ROI -10.0% (+-2.4)  ||  test  1816 bets  win  43.5%  model  53.8%  avg cost 44.2c  ROI  +6.0% (+-4.3)
w=1.0 th=0.06 no   train  5869 bets  win  50.0%  model  65.0%  avg cost 53.6c  ROI  -8.4% (+-1.5)  ||  test  1905 bets  win  51.9%  model  63.5%  avg cost 53.0c  ROI  -3.1% (+-2.6)
w=1.0 th=0.08 yes  train  2001 bets  win  40.0%  model  54.0%  avg cost 42.4c  ROI  -7.6% (+-3.2)  ||  test  1092 bets  win  46.2%  model  57.1%  avg cost 45.8c  ROI  +7.3% (+-4.8)
w=1.0 th=0.08 no   train  4069 bets  win  47.5%  model  65.3%  avg cost 51.8c  ROI -10.5% (+-1.8)  ||  test  1179 bets  win  50.9%  model  63.8%  avg cost 51.2c  ROI  -0.9% (+-3.5)
w=1.0 th=0.10 yes  train  1181 bets  win  39.5%  model  55.7%  avg cost 42.2c  ROI  -7.1% (+-4.1)  ||  test   637 bets  win  44.9%  model  59.1%  avg cost 46.0c  ROI  +5.6% (+-6.2)
w=1.0 th=0.10 no   train  2800 bets  win  45.6%  model  66.2%  avg cost 50.7c  ROI -12.7% (+-2.2)  ||  test   732 bets  win  46.4%  model  64.9%  avg cost 50.0c  ROI  -9.1% (+-4.3)


## by mid price
Nov 0       mid  5.9c actual  5.7%  YES n= 6617 ROI -27.9% (+- 3.8)  NO n= 6617 ROI  -1.5% (+- 0.3)
Nov 1       mid 14.4c actual 14.0%  YES n= 7240 ROI -16.6% (+- 2.5)  NO n= 7240 ROI  -1.8% (+- 0.5)
Nov 2       mid 24.6c actual 23.5%  YES n= 4852 ROI -13.2% (+- 2.3)  NO n= 4852 ROI  -1.7% (+- 0.8)
Nov 3       mid 34.7c actual 34.4%  YES n= 3896 ROI  -7.4% (+- 2.1)  NO n= 3896 ROI  -3.3% (+- 1.1)
Nov 4       mid 44.7c actual 44.5%  YES n= 3330 ROI  -5.6% (+- 1.8)  NO n= 3330 ROI  -4.0% (+- 1.5)
Nov 5       mid 55.1c actual 55.7%  YES n= 3459 ROI  -3.5% (+- 1.5)  NO n= 3459 ROI  -6.6% (+- 1.8)
Nov 6       mid 64.6c actual 64.5%  YES n= 3739 ROI  -4.3% (+- 1.2)  NO n= 3739 ROI  -7.2% (+- 2.1)
Nov 7       mid 74.8c actual 75.8%  YES n= 3322 ROI  -1.9% (+- 1.0)  NO n= 3322 ROI -13.0% (+- 2.7)
Nov 8       mid 84.8c actual 85.7%  YES n= 3477 ROI  -1.4% (+- 0.7)  NO n= 3477 ROI -17.6% (+- 3.5)
Nov 9       mid 92.8c actual 93.4%  YES n= 1584 ROI  -1.1% (+- 0.7)  NO n= 1584 ROI -25.0% (+- 7.4)
Dec 0       mid  5.6c actual  5.7%  YES n= 3686 ROI -19.1% (+- 5.9)  NO n= 3686 ROI  -1.4% (+- 0.4)
Dec 1       mid 14.4c actual 14.6%  YES n= 3739 ROI -10.5% (+- 3.6)  NO n= 3739 ROI  -2.2% (+- 0.7)
Dec 2       mid 24.8c actual 23.8%  YES n= 2626 ROI -11.5% (+- 3.1)  NO n= 2626 ROI  -1.4% (+- 1.1)
Dec 3       mid 34.6c actual 34.9%  YES n= 2052 ROI  -5.6% (+- 2.9)  NO n= 2052 ROI  -3.7% (+- 1.6)
Dec 4       mid 44.7c actual 43.9%  YES n= 1625 ROI  -6.6% (+- 2.6)  NO n= 1625 ROI  -2.8% (+- 2.1)
Dec 5       mid 55.3c actual 55.0%  YES n= 1892 ROI  -4.8% (+- 2.0)  NO n= 1892 ROI  -4.6% (+- 2.4)
Dec 6       mid 64.6c actual 64.2%  YES n= 2021 ROI  -4.2% (+- 1.6)  NO n= 2021 ROI  -5.3% (+- 2.8)
Dec 7       mid 74.9c actual 76.7%  YES n= 1771 ROI  -0.3% (+- 1.3)  NO n= 1771 ROI -14.7% (+- 3.7)
Dec 8       mid 85.1c actual 86.3%  YES n= 1851 ROI  -0.6% (+- 0.9)  NO n= 1851 ROI -18.8% (+- 4.8)
Dec 9       mid 92.9c actual 92.0%  YES n=  875 ROI  -2.3% (+- 1.0)  NO n=  875 ROI  -1.2% (+-11.9)

## by stat
Nov ast     mid 39.2c actual 40.0%  YES n= 7287 ROI  -9.9% (+- 2.2)  NO n= 7287 ROI  -7.4% (+- 1.4)
Nov blk     mid 38.0c actual 36.8%  YES n= 1403 ROI -14.9% (+- 3.7)  NO n= 1403 ROI  -4.0% (+- 2.3)
Nov pts     mid 40.4c actual 40.2%  YES n= 9116 ROI -10.2% (+- 1.8)  NO n= 9116 ROI  -5.6% (+- 1.1)
Nov reb     mid 45.6c actual 45.2%  YES n= 9892 ROI -12.0% (+- 1.5)  NO n= 9892 ROI  -6.5% (+- 1.4)
Nov stl     mid 38.7c actual 36.7%  YES n= 3577 ROI -17.6% (+- 2.3)  NO n= 3577 ROI  -2.7% (+- 1.5)
Nov threes  mid 36.3c actual 37.0%  YES n=10241 ROI  -8.9% (+- 2.0)  NO n=10241 ROI  -6.5% (+- 1.0)
Dec ast     mid 38.5c actual 38.9%  YES n= 3908 ROI  -9.8% (+- 3.5)  NO n= 3908 ROI  -6.9% (+- 1.9)
Dec blk     mid 36.2c actual 35.3%  YES n=  896 ROI -11.0% (+- 5.5)  NO n=  896 ROI  -2.6% (+- 2.8)
Dec pts     mid 41.9c actual 42.6%  YES n= 4696 ROI  -5.5% (+- 2.5)  NO n= 4696 ROI  -6.4% (+- 1.7)
Dec reb     mid 46.2c actual 45.8%  YES n= 5134 ROI  -7.5% (+- 2.5)  NO n= 5134 ROI  -3.3% (+- 2.2)
Dec stl     mid 37.7c actual 36.4%  YES n= 2244 ROI -12.7% (+- 3.2)  NO n= 2244 ROI  -1.8% (+- 1.9)
Dec threes  mid 35.7c actual 36.3%  YES n= 5260 ROI  -8.1% (+- 3.0)  NO n= 5260 ROI  -5.8% (+- 1.4)
```
