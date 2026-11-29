"""Previously published pairs-trading results, as reported by the sources (read 2026-11-29).

Every number below was read in the cited paper or, where noted, a secondary
source. Return figures are mean *monthly excess* returns in percent unless
the ``basis`` column says otherwise. Sharpe ratios keep each paper's own
frequency. They are compared with this repository's backtest in RESULTS.md.
"""

from __future__ import annotations

import pandas as pd

STUDIES = [
    # study, sample, method, basis, gross, net, sharpe, note, url
    ("Gatev, Goetzmann & Rouwenhorst (2006), Table 1B", "US CRSP 1962-2002", "Distance, top 20, wait one day",
     "employed capital, monthly %", 0.895, None, "0.59 (monthly, Table 4)",
     "Committed capital: 0.520%. Costs ~162 bp per round trip leave 113-225 bp per 6 months.",
     "https://c.mql5.com/forextsd/forum/208/Pairs%20Trading%20-%20Performance%20of%20a%20Relative%20Value%20Arbitrage%20Rule.pdf"),
    ("Gatev et al. (2006), Table 8", "US CRSP 1989-2002", "Distance, top 20, wait one day",
     "monthly %", 0.375, None, None, "Down from 1.181% in 1963-1988: profits were already falling.",
     "https://c.mql5.com/forextsd/forum/208/Pairs%20Trading%20-%20Performance%20of%20a%20Relative%20Value%20Arbitrage%20Rule.pdf"),
    ("Rad, Low & Faff (2016), Table 3", "US CRSP 1962-2014", "Distance, top 20",
     "employed capital, monthly %", 0.91, 0.38, "0.75 gross / 0.35 net (monthly)",
     "Committed capital: 0.68% gross, 0.32% net. Opportunities fall sharply after 2009.",
     "https://randlow.github.io/2016_QF_PairsTrading.pdf"),
    ("Rad, Low & Faff (2016), Table 3", "US CRSP 1962-2014", "Cointegration (Engle-Granger), top 20",
     "employed capital, monthly %", 0.85, 0.33, "0.77 gross / 0.35 net (monthly)",
     "Committed capital: 0.68% gross, 0.30% net.", "https://randlow.github.io/2016_QF_PairsTrading.pdf"),
    ("Rad, Low & Faff (2016), Table 3", "US CRSP 1962-2014", "Copula, top 20",
     "employed capital, monthly %", 0.43, 0.05, "0.60 gross / 0.07 net (monthly)", "",
     "https://randlow.github.io/2016_QF_PairsTrading.pdf"),
    ("Do & Faff (2010), via Krauss (2017) Table 1", "US CRSP 1962-2009", "Distance (GGR)",
     "annual return", 7.0, None, None, "Abstract: a continuing downward trend in profitability.",
     "https://rpc.cfainstitute.org/research/financial-analysts-journal/2010/does-simple-pairs-trading-still-work"),
    ("Do & Faff (2012), abstract", "US 1963-2009", "Refined distance, net of costs",
     "risk-adjusted monthly %", None, 0.30, None, "\"Largely unprofitable in the period post 2002.\"",
     "https://strathprints.strath.ac.uk/41722/"),
    ("Gold Standard Pairs Trading Rules (arXiv 2010.01157), Table 2", "NYSE 2009-2020", "Distance (GGR), top 20",
     "monthly %", None, 0.05, "-1.6 (annual, net)", "Costs 26 bp one way + 0.6%/yr borrow. Market: 0.63%/month.",
     "https://arxiv.org/pdf/2010.01157"),
    ("Gold Standard Pairs Trading Rules (arXiv 2010.01157), Table 2", "NYSE 2009-2020", "Cointegration, top 20",
     "monthly %", None, 0.14, "-0.64 (annual, net)", "", "https://arxiv.org/pdf/2010.01157"),
    ("Avellaneda & Lee (2010)", "US large caps 1997-2007", "PCA residual mean reversion (OU s-score)",
     "annual Sharpe", None, None, "1.44 (1997-2007), 0.9 (2003-2007)", "5 bp per trade, one way.",
     "https://math.nyu.edu/~avellane/AvellanedaLeeStatArb071008.pdf"),
    ("Chan (2013), EWA/EWC Kalman, as reported by replicators", "EWA/EWC 2006-04 to 2012-04",
     "Kalman hedge ratio, single pair", "annual Sharpe", None, None, "2.4 (no costs; secondary source)",
     "Book text not checked: treat as weakly verified.",
     "https://jirong-huang.netlify.com/post/translating-ernest-chan-kalman-filter-strategy-matlab-and-python-code-into-r/"),
]

COLUMNS = ["study", "sample", "method", "basis", "gross", "net", "sharpe", "note", "url"]


def literature_table() -> pd.DataFrame:
    return pd.DataFrame(STUDIES, columns=COLUMNS)
