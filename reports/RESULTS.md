# Results

Rules: 252-day formation, 126-day trading, a new portfolio each month (six overlap), up to 20 pairs, open at 2 sd, close at the mean, trade one day after the signal. Returns are long-short excess returns on committed capital. 'Net' uses each universe's flat base cost per leg per side (stocks 5 bp, ETFs 3 bp, futures, FX and Treasuries 1 bp) plus borrow fees on short stocks and ETFs; 'spread model' charges commission plus half the Abdi-Ranaldo spread estimated from daily highs and lows. Pass rate: share of selected pair windows that made money out of sample, net of costs. Holdout: 2015-01-01 onward. p vs placebo: share of 20 random-pair portfolios with a higher net Sharpe. DSR: deflated Sharpe ratio across every universe and method run.

## US stocks (1999-04-01 to 2026-11-27)

| Method | Gross Sharpe | Net Sharpe | Net Sharpe, spread model | Holdout net Sharpe | Net / yr | Pass rate | p vs placebo | Break-even (bp) | DSR |
|---|---|---|---|---|---|---|---|---|---|
| Distance (GGR) | 0.37 | 0.09 | -0.36 | -0.16 | +0.23% | 53% | 1.00 | 7.4 | 0.00 |
| Cointegration (Engle-Granger) | 0.42 | 0.18 | -0.22 | 0.03 | +0.69% | 54% | 1.00 | 10.5 | 0.00 |
| Johansen | 0.40 | 0.19 | -0.15 | 0.13 | +0.72% | 54% | 1.00 | 12.1 | 0.00 |
| Kalman hedge | 0.59 | 0.42 | -0.22 | 0.12 | +0.68% | 55% | 0.05 | 17.4 | 0.00 |
| Scanner (FDR + forward check) | 0.27 | 0.21 | 0.07 | 0.21 | +0.33% | 57% | 0.95 | 32.5 | 0.00 |
| Random pairs (placebo) | 0.35 | 0.20 | -0.06 | -0.36 | +0.50% | 51% |  | 15.1 | 0.00 |
| Residual reversion (Avellaneda-Lee) | 0.95 | -0.24 | -3.32 | -0.53 | -0.39% |  | 1.00 | 3.8 | 0.00 |

## ETFs (1999-04-01 to 2026-11-27)

| Method | Gross Sharpe | Net Sharpe | Net Sharpe, spread model | Holdout net Sharpe | Net / yr | Pass rate | p vs placebo | Break-even (bp) | DSR |
|---|---|---|---|---|---|---|---|---|---|
| Distance (GGR) | 0.31 | 0.05 | -0.50 | -0.18 | +0.08% | 50% | 0.65 | 4.0 | 0.00 |
| Cointegration (Engle-Granger) | 0.15 | 0.01 | -0.37 | -0.19 | +0.03% | 51% | 0.95 | 3.2 | 0.00 |
| Johansen | 0.09 | -0.04 | -0.38 | -0.38 | -0.14% | 51% | 1.00 | 1.3 | 0.00 |
| Kalman hedge | 0.53 | 0.44 | -0.26 | 0.21 | +0.51% | 61% | 0.00 | 19.1 | 0.00 |
| Scanner (FDR + forward check) | 0.13 | 0.07 | -0.14 | 0.16 | +0.05% | 51% | 0.40 | 9.1 | 0.00 |
| Random pairs (placebo) | 0.16 | 0.06 | -0.23 | 0.07 | +0.14% | 52% |  | 5.9 | 0.00 |
| Residual reversion (Avellaneda-Lee) | 0.54 | -1.07 | -7.17 | -1.30 | -1.58% |  | 1.00 | 0.4 | 0.00 |

## Futures (2000-06-07 to 2026-11-27)

| Method | Gross Sharpe | Net Sharpe | Net Sharpe, spread model | Holdout net Sharpe | Net / yr | Pass rate | p vs placebo | Break-even (bp) | DSR |
|---|---|---|---|---|---|---|---|---|---|
| Distance (GGR) | 0.14 | 0.13 | 0.13 | 0.34 | +0.39% | 52% | 0.60 | 14.6 | 0.00 |
| Cointegration (Engle-Granger) | -0.20 | -0.20 | -0.20 | -0.35 | -0.30% | 59% | 1.00 | loses before costs | 0.00 |
| Johansen | -0.09 | -0.10 | -0.10 | -0.25 | -0.14% | 59% | 1.00 | loses before costs | 0.00 |
| Kalman hedge | 0.13 | 0.12 | 0.12 | 0.14 | +0.03% | 67% | 0.85 | 14.0 | 0.00 |
| Scanner (FDR + forward check) | 0.41 | 0.40 | 0.40 | 0.41 | +0.09% | 86% | 0.00 | 70.1 | 0.01 |
| Random pairs (placebo) | 0.13 | 0.12 | 0.12 | 0.32 | +0.37% | 51% |  | 14.2 | 0.00 |
| Residual reversion (Avellaneda-Lee) | 0.37 | 0.08 | 0.08 | 0.46 | +0.17% |  | 1.00 | 1.4 | 0.00 |

## FX (2004-02-24 to 2026-11-27)

| Method | Gross Sharpe | Net Sharpe | Net Sharpe, spread model | Holdout net Sharpe | Net / yr | Pass rate | p vs placebo | Break-even (bp) | DSR |
|---|---|---|---|---|---|---|---|---|---|
| Distance (GGR) | 0.07 | 0.05 | 0.05 | 0.25 | +0.12% | 54% | 0.90 | 2.7 | 0.00 |
| Cointegration (Engle-Granger) | -0.07 | -0.08 | -0.08 | -0.00 | -0.26% | 49% | 1.00 | loses before costs | 0.00 |
| Johansen | -0.01 | -0.02 | -0.02 | 0.03 | -0.08% | 50% | 1.00 | loses before costs | 0.00 |
| Kalman hedge | -0.19 | -0.21 | -0.21 | -0.35 | -0.21% | 46% | 1.00 | loses before costs | 0.00 |
| Scanner (FDR + forward check) | -0.15 | -0.16 | -0.16 | -0.21 | -0.02% | 38% | 1.00 | loses before costs | 0.00 |
| Random pairs (placebo) | 0.08 | 0.06 | 0.06 | 0.17 | +0.17% | 54% |  | 4.2 | 0.00 |
| Residual reversion (Avellaneda-Lee) | 0.16 | -0.11 | -0.11 | -0.27 | -0.19% |  | 1.00 | 0.7 | 0.00 |

## Treasury curve (1999-04-01 to 2026-11-25)

| Method | Gross Sharpe | Net Sharpe | Net Sharpe, spread model | Holdout net Sharpe | Net / yr | Pass rate | p vs placebo | Break-even (bp) | DSR |
|---|---|---|---|---|---|---|---|---|---|
| Distance (GGR) | 0.03 | -0.00 | -0.00 | 0.02 | -0.00% | 49% | 0.95 | 0.9 | 0.00 |
| Cointegration (Engle-Granger) | -0.25 | -0.29 | -0.29 | -0.44 | -0.14% | 40% | 1.00 | loses before costs | 0.00 |
| Johansen | -0.21 | -0.24 | -0.24 | -0.43 | -0.17% | 39% | 1.00 | loses before costs | 0.00 |
| Kalman hedge | -0.07 | -0.09 | -0.09 | -0.14 | -0.00% | 0% | 1.00 | loses before costs | 0.00 |
| Scanner (FDR + forward check) | 0.04 | 0.01 | 0.01 | -0.20 | +0.00% | 49% | 0.70 | 1.3 | 0.00 |
| Random pairs (placebo) | 0.03 | 0.01 | 0.01 | 0.10 | +0.03% | 49% |  | 1.5 | 0.00 |
| Residual reversion (Avellaneda-Lee) | 0.62 | -2.10 | -2.10 | -2.36 | -0.66% |  | 1.00 | 0.2 | 0.00 |

## Net Sharpe ratio by period

| universe | method | 2000-2009 | 2010-2019 | 2020-now | holdout |
|---|---|---|---|---|---|
| etf | Cointegration (Engle-Granger) | 0.34 | -0.19 | -0.33 | -0.19 |
| etf | Distance (GGR) | 0.35 | -0.26 | -0.25 | -0.18 |
| etf | Johansen | 0.24 | -0.16 | -0.51 | -0.38 |
| etf | Kalman hedge | 0.84 | 0.24 | 0.07 | 0.21 |
| etf | Random pairs (placebo) | 0.17 | -0.04 | 0.02 | 0.07 |
| etf | Residual reversion (Avellaneda-Lee) | -0.5 | -1.82 | -1.25 | -1.3 |
| etf | Scanner (FDR + forward check) | 0.06 | 0.18 | 0.01 | 0.16 |
| futures | Cointegration (Engle-Granger) | 0.09 | -0.19 | -0.35 | -0.35 |
| futures | Distance (GGR) | -0.21 | 0.09 | 0.31 | 0.34 |
| futures | Johansen | 0.12 | 0.08 | -0.27 | -0.25 |
| futures | Kalman hedge | 0.37 | 0.23 | 0.1 | 0.14 |
| futures | Random pairs (placebo) | -0.21 | 0.09 | 0.28 | 0.32 |
| futures | Residual reversion (Avellaneda-Lee) | -0.26 | -0.05 | 0.55 | 0.46 |
| futures | Scanner (FDR + forward check) | nan | 0.77 | 0.51 | 0.41 |
| fx | Cointegration (Engle-Granger) | -0.15 | -0.08 | -0.1 | -0.0 |
| fx | Distance (GGR) | -0.48 | 0.57 | 0.0 | 0.25 |
| fx | Johansen | -0.15 | 0.2 | -0.1 | 0.03 |
| fx | Kalman hedge | 0.25 | 0.21 | -0.48 | -0.35 |
| fx | Random pairs (placebo) | -0.26 | 0.47 | 0.0 | 0.17 |
| fx | Residual reversion (Avellaneda-Lee) | 0.2 | -0.23 | -0.27 | -0.27 |
| fx | Scanner (FDR + forward check) | -0.03 | -0.21 | -0.22 | -0.21 |
| rates | Cointegration (Engle-Granger) | -0.21 | -0.13 | -0.57 | -0.44 |
| rates | Distance (GGR) | 0.17 | -0.2 | 0.03 | 0.02 |
| rates | Johansen | -0.09 | -0.19 | -0.66 | -0.43 |
| rates | Kalman hedge | nan | nan | -0.18 | -0.14 |
| rates | Random pairs (placebo) | 0.18 | -0.22 | 0.12 | 0.1 |
| rates | Residual reversion (Avellaneda-Lee) | -1.9 | -2.21 | -2.25 | -2.36 |
| rates | Scanner (FDR + forward check) | 0.15 | 0.18 | -0.21 | -0.2 |
| us | Cointegration (Engle-Granger) | 0.53 | -0.19 | -0.0 | 0.03 |
| us | Distance (GGR) | 0.27 | -0.19 | 0.09 | -0.16 |
| us | Johansen | 0.47 | -0.27 | 0.17 | 0.13 |
| us | Kalman hedge | 0.8 | -0.05 | 0.17 | 0.12 |
| us | Random pairs (placebo) | 0.68 | 0.23 | -0.36 | -0.36 |
| us | Residual reversion (Avellaneda-Lee) | 0.25 | -0.89 | -0.46 | -0.53 |
| us | Scanner (FDR + forward check) | 0.29 | -0.01 | 0.26 | 0.21 |

## Why pairs die: in-sample vs out-of-sample

Average net P&L per selected pair window (per $1 per leg) when the rule is run on the formation window it was fitted on, against the next six months; and the share of pairs still cointegrated (Engle-Granger p < 0.05) in the trading window.

| universe | method | pair_windows | in_sample_net | out_of_sample_net | still_cointegrated | median_half_life |
|---|---|---|---|---|---|---|
| us | Distance (GGR) | 6460 | 0.1188 | 0.0016 | 0.1203 | nan |
| us | Cointegration (Engle-Granger) | 6460 | 0.2016 | 0.0046 | 0.1124 | 6.2191 |
| us | Johansen | 5530 | 0.1793 | 0.0052 | 0.1157 | 6.5425 |
| us | Kalman hedge | 6460 | 0.2016 | 0.0037 | 0.1124 | 6.2191 |
| us | Scanner (FDR + forward check) | 585 | 0.5469 | 0.0168 | 0.1128 | 3.5772 |
| etf | Distance (GGR) | 6460 | 0.0581 | 0.0006 | 0.1084 | nan |
| etf | Cointegration (Engle-Granger) | 6343 | 0.1425 | 0.0006 | 0.1127 | 6.0195 |
| etf | Johansen | 4730 | 0.1129 | 0.0001 | 0.1108 | 6.3469 |
| etf | Kalman hedge | 6343 | 0.1425 | 0.0028 | 0.1127 | 6.0195 |
| etf | Scanner (FDR + forward check) | 381 | 0.2284 | 0.0054 | 0.1286 | 3.1282 |
| futures | Distance (GGR) | 3702 | 0.1125 | 0.0038 | 0.1105 | nan |
| futures | Cointegration (Engle-Granger) | 539 | 0.1674 | -0.0147 | 0.1484 | 6.7005 |
| futures | Johansen | 659 | 0.1294 | -0.0054 | 0.1305 | 8.0444 |
| futures | Kalman hedge | 539 | 0.1674 | 0.0035 | 0.1484 | 6.7005 |
| futures | Scanner (FDR + forward check) | 44 | 0.2177 | 0.0629 | 0.1136 | 4.0063 |
| fx | Distance (GGR) | 5460 | 0.0668 | 0.0007 | 0.0934 | nan |
| fx | Cointegration (Engle-Granger) | 1759 | 0.0982 | -0.004 | 0.1433 | 6.4734 |
| fx | Johansen | 1985 | 0.0888 | -0.001 | 0.136 | 7.3402 |
| fx | Kalman hedge | 1759 | 0.0982 | -0.0031 | 0.1433 | 6.4734 |
| fx | Scanner (FDR + forward check) | 60 | 0.0836 | -0.0096 | 0.2167 | 3.3129 |
| rates | Distance (GGR) | 6420 | 0.0151 | 0.0 | 0.1173 | nan |
| rates | Cointegration (Engle-Granger) | 1149 | 0.0297 | -0.004 | 0.1453 | 6.4231 |
| rates | Johansen | 1281 | 0.0246 | -0.004 | 0.139 | 7.2267 |
| rates | Kalman hedge | 1149 | 0.0297 | -0.0 | 0.1453 | 6.4231 |
| rates | Scanner (FDR + forward check) | 60 | 0.0326 | 0.0002 | 0.2 | 4.7646 |

## Reversion probability: predicted at entry vs realised

| universe | bin | trades | predicted | realised | method |
|---|---|---|---|---|---|
| us | (-0.001, 0.5] | 490 | 0.195 | 0.055 | cointegration |
| us | (0.5, 0.7] | 205 | 0.618 | 0.142 | cointegration |
| us | (0.7, 0.8] | 170 | 0.753 | 0.224 | cointegration |
| us | (0.8, 0.9] | 293 | 0.856 | 0.236 | cointegration |
| us | (0.9, 0.95] | 286 | 0.927 | 0.308 | cointegration |
| us | (0.95, 1.0] | 8476 | 0.997 | 0.541 | cointegration |
| etf | (-0.001, 0.5] | 429 | 0.202 | 0.068 | cointegration |
| etf | (0.5, 0.7] | 200 | 0.61 | 0.135 | cointegration |
| etf | (0.7, 0.8] | 154 | 0.754 | 0.169 | cointegration |
| etf | (0.8, 0.9] | 260 | 0.855 | 0.258 | cointegration |
| etf | (0.9, 0.95] | 289 | 0.928 | 0.301 | cointegration |
| etf | (0.95, 1.0] | 8029 | 0.997 | 0.518 | cointegration |
| futures | (-0.001, 0.5] | 45 | 0.204 | 0.111 | cointegration |
| futures | (0.5, 0.7] | 22 | 0.603 | 0.182 | cointegration |
| futures | (0.7, 0.8] | 22 | 0.763 | 0.273 | cointegration |
| futures | (0.8, 0.9] | 35 | 0.85 | 0.371 | cointegration |
| futures | (0.9, 0.95] | 29 | 0.928 | 0.31 | cointegration |
| futures | (0.95, 1.0] | 639 | 0.996 | 0.568 | cointegration |
| fx | (-0.001, 0.5] | 95 | 0.163 | 0.074 | cointegration |
| fx | (0.5, 0.7] | 29 | 0.575 | 0.103 | cointegration |
| fx | (0.7, 0.8] | 39 | 0.753 | 0.103 | cointegration |
| fx | (0.8, 0.9] | 72 | 0.856 | 0.194 | cointegration |
| fx | (0.9, 0.95] | 82 | 0.927 | 0.22 | cointegration |
| fx | (0.95, 1.0] | 1854 | 0.997 | 0.433 | cointegration |
| rates | (-0.001, 0.5] | 53 | 0.184 | 0.076 | cointegration |
| rates | (0.5, 0.7] | 28 | 0.629 | 0.143 | cointegration |
| rates | (0.7, 0.8] | 30 | 0.759 | 0.467 | cointegration |
| rates | (0.8, 0.9] | 54 | 0.86 | 0.148 | cointegration |
| rates | (0.9, 0.95] | 55 | 0.932 | 0.364 | cointegration |
| rates | (0.95, 1.0] | 1341 | 0.997 | 0.458 | cointegration |
| us | (-0.001, 0.5] | 13 | 0.101 | 0.0 | scanner |
| us | (0.5, 0.7] | 9 | 0.599 | 0.111 | scanner |
| us | (0.7, 0.8] | 12 | 0.761 | 0.083 | scanner |
| us | (0.8, 0.9] | 16 | 0.849 | 0.125 | scanner |
| us | (0.9, 0.95] | 14 | 0.928 | 0.143 | scanner |
| us | (0.95, 1.0] | 870 | 0.999 | 0.545 | scanner |
| etf | (-0.001, 0.5] | 13 | 0.268 | 0.077 | scanner |
| etf | (0.5, 0.7] | 8 | 0.631 | 0.0 | scanner |
| etf | (0.7, 0.8] | 6 | 0.747 | 0.167 | scanner |
| etf | (0.8, 0.9] | 13 | 0.845 | 0.077 | scanner |
| etf | (0.9, 0.95] | 14 | 0.931 | 0.286 | scanner |
| etf | (0.95, 1.0] | 610 | 0.999 | 0.557 | scanner |
| futures | (-0.001, 0.5] | 6 | 0.051 | 0.0 | scanner |
| futures | (0.7, 0.8] | 1 | 0.795 | 0.0 | scanner |
| futures | (0.8, 0.9] | 1 | 0.838 | 1.0 | scanner |
| futures | (0.9, 0.95] | 6 | 0.921 | 0.167 | scanner |
| futures | (0.95, 1.0] | 85 | 0.998 | 0.8 | scanner |
| fx | (0.8, 0.9] | 2 | 0.871 | 0.5 | scanner |
| fx | (0.9, 0.95] | 1 | 0.941 | 0.0 | scanner |
| fx | (0.95, 1.0] | 83 | 1.0 | 0.518 | scanner |
| rates | (-0.001, 0.5] | 2 | 0.05 | 0.0 | scanner |
| rates | (0.7, 0.8] | 4 | 0.752 | 0.75 | scanner |
| rates | (0.8, 0.9] | 4 | 0.856 | 0.25 | scanner |
| rates | (0.9, 0.95] | 4 | 0.934 | 0.5 | scanner |
| rates | (0.95, 1.0] | 79 | 0.998 | 0.532 | scanner |

## Replication: Chan (2013) EWA/EWC Kalman pair

| window | costs | start | end | ann_return | sharpe | max_drawdown |
|---|---|---|---|---|---|---|
| published window | gross | 2006-04-26 | 2012-04-09 | 0.145 | 1.868 | -0.062 |
| published window | net | 2006-04-26 | 2012-04-09 | 0.125 | 1.638 | -0.063 |
| after publication | gross | 2012-04-09 | 2026-11-27 | 0.035 | 0.898 | -0.078 |
| after publication | net | 2012-04-09 | 2026-11-27 | 0.022 | 0.57 | -0.098 |

## Published results for comparison

| study | sample | method | basis | gross | net | sharpe |
|---|---|---|---|---|---|---|
| Gatev, Goetzmann & Rouwenhorst (2006), Table 1B | US CRSP 1962-2002 | Distance, top 20, wait one day | employed capital, monthly % | 0.895 |  | 0.59 (monthly, Table 4) |
| Gatev et al. (2006), Table 8 | US CRSP 1989-2002 | Distance, top 20, wait one day | monthly % | 0.375 |  |  |
| Rad, Low & Faff (2016), Table 3 | US CRSP 1962-2014 | Distance, top 20 | employed capital, monthly % | 0.91 | 0.38 | 0.75 gross / 0.35 net (monthly) |
| Rad, Low & Faff (2016), Table 3 | US CRSP 1962-2014 | Cointegration (Engle-Granger), top 20 | employed capital, monthly % | 0.85 | 0.33 | 0.77 gross / 0.35 net (monthly) |
| Rad, Low & Faff (2016), Table 3 | US CRSP 1962-2014 | Copula, top 20 | employed capital, monthly % | 0.43 | 0.05 | 0.60 gross / 0.07 net (monthly) |
| Do & Faff (2010), via Krauss (2017) Table 1 | US CRSP 1962-2009 | Distance (GGR) | annual return | 7.0 |  |  |
| Do & Faff (2012), abstract | US 1963-2009 | Refined distance, net of costs | risk-adjusted monthly % |  | 0.3 |  |
| Gold Standard Pairs Trading Rules (arXiv 2010.01157), Table 2 | NYSE 2009-2020 | Distance (GGR), top 20 | monthly % |  | 0.05 | -1.6 (annual, net) |
| Gold Standard Pairs Trading Rules (arXiv 2010.01157), Table 2 | NYSE 2009-2020 | Cointegration, top 20 | monthly % |  | 0.14 | -0.64 (annual, net) |
| Avellaneda & Lee (2010) | US large caps 1997-2007 | PCA residual mean reversion (OU s-score) | annual Sharpe |  |  | 1.44 (1997-2007), 0.9 (2003-2007) |
| Chan (2013), EWA/EWC Kalman, as reported by replicators | EWA/EWC 2006-04 to 2012-04 | Kalman hedge ratio, single pair | annual Sharpe |  |  | 2.4 (no costs; secondary source) |
