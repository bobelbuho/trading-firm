"""
Séries longues du labo, sans Yahoo ni compte : téléchargées une fois, gardées
dans research/data/cache/ (jamais envoyé sur GitHub).

Sources : github.com/datasets (Shiller, taux 10 ans, or, devises de la Fed),
github.com/vijinho/sp500 (S&P 500 journalier 1950-2018), paquets Python `arch`
(facteurs Fama-French) et `skfolio` (S&P 500 jusqu'à 2022).
"""

import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

CACHE = Path(__file__).resolve().parent.parent / "data" / "cache"
URLS = {
    "shiller": "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv",
    "or": "https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly-processed.csv",
    "devises": "https://raw.githubusercontent.com/datasets/exchange-rates/main/data/daily.csv",
    "taux10ans": "https://raw.githubusercontent.com/datasets/bond-yields-us-10y/main/data/monthly.csv",
    "vix": "https://raw.githubusercontent.com/datasets/finance-vix/main/data/vix-daily.csv",
    "sp500": "https://raw.githubusercontent.com/vijinho/sp500/master/csv/sp500.csv",
}
# Taux courts américains après la fin de la série Fama-French : moyennes annuelles APPROCHÉES.
TAUX_COURTS_APPROCHES = {2018: 0.023, 2019: 0.021, 2020: 0.004, 2021: 0.0005, 2022: 0.020}
DEVISES = ["Australia", "Canada", "Japan", "New Zealand", "Norway", "Sweden", "Switzerland", "United Kingdom"]


def _csv(nom: str, **kw) -> pd.DataFrame:
    path = CACHE / f"{nom}.csv"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URLS[nom], timeout=60) as r:
            path.write_bytes(r.read())
    return pd.read_csv(path, **kw)


def taux_court_journalier(index: pd.DatetimeIndex) -> pd.Series:
    import arch.data.frenchdata as french

    rf = french.load()["RF"] / 100
    monthly = {(d.year, d.month): v for d, v in rf.items()}
    days = pd.Series(1, index=index).groupby([index.year, index.month]).transform("size")
    out = [
        (1 + monthly[(d.year, d.month)]) ** (1 / n) - 1 if (d.year, d.month) in monthly
        else (1 + TAUX_COURTS_APPROCHES[d.year]) ** (1 / 252) - 1
        for d, n in zip(index, days)
    ]
    return pd.Series(out, index=index)


def actions_us_journalier() -> pd.DataFrame:
    """prix = indice ; r = rendement dividendes compris ; rf = taux court. 1950-2022."""
    import skfolio.datasets as sk

    old = _csv("sp500")
    old.index = pd.to_datetime(old["Date"])
    recent = sk.load_sp500_index().iloc[:, 0]
    recent.index = pd.to_datetime(recent.index)
    price = pd.concat([old["Close"][old.index < recent.index[0]], recent]).sort_index()
    price = price[~price.index.duplicated()]

    sh = _csv("shiller", parse_dates=["Date"]).set_index("Date")
    yearly_yield = (sh["Dividend"] / sh["SP500"]).ffill()
    dividend = yearly_yield.reindex(price.index, method="ffill") / 252
    out = pd.DataFrame({"prix": price, "r": price.pct_change() + dividend, "rf": taux_court_journalier(price.index)})
    return out.dropna()


def mensuel_reel() -> pd.DataFrame:
    """Rendements mensuels APRÈS inflation : actions US, obligations 10 ans, or."""
    sh = _csv("shiller", parse_dates=["Date"]).set_index("Date")
    sh = sh[sh["Dividend"].notna()]
    inflation = sh["Consumer Price Index"].pct_change()
    actions = (sh["SP500"] + sh["Dividend"] / 12) / sh["SP500"].shift() - 1
    y = sh["Long Interest Rate"] / 100
    # Obligation à 10 ans achetée au taux y(t-1), revendue un mois plus tard au taux y(t).
    coupon, rate, left = y.shift(), y, 10 - 1 / 12
    value = coupon * (1 - (1 + rate) ** -left) / rate + (1 + rate) ** -left
    obligations = value + coupon / 12 - 1
    gold = _csv("or", parse_dates=["Date"]).set_index("Date")["Price"].reindex(sh.index)
    nominal = pd.DataFrame({"actions": actions, "obligations": obligations, "or": gold.pct_change()})
    return nominal.add(1).div(1 + inflation, axis=0).sub(1).iloc[1:]


def devises_journalier() -> pd.DataFrame:
    """Valeur en dollars d'une unité de chaque devise."""
    d = _csv("devises", parse_dates=["Date"])
    value_col = [c for c in d.columns if c not in ("Date", "Country")][0]
    t = d.pivot(index="Date", columns="Country", values=value_col)[DEVISES].astype(float)
    # La source donne TOUTES les devises en unités locales par dollar
    # (contrôle : ~0,77 livre et ~1,53 dollar australien pour 1 USD fin 2026).
    if not (0.5 < t["United Kingdom"].dropna().iloc[-1] < 1.0 < t["Australia"].dropna().iloc[-1]):
        raise ValueError("Le sens de cotation des devises a changé chez la source")
    return 1 / t


def vix_journalier() -> pd.Series:
    v = _csv("vix")
    return pd.Series(v["CLOSE"].to_numpy(dtype=float), index=pd.to_datetime(v["DATE"]))
