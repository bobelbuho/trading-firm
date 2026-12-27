"""
Épreuve unique de `tendance_crypto_v2`, avec une 2e source de prix (PROTOCOLE.md, vague 5 bis, reprise).

Le passage du 27/12/2026 à 19h29 s'est arrêté AVANT tout calcul : Yahoo n'a plus l'historique d'IOTA.
Ici, SEUL le chargement des prix change : Yahoo d'abord, sinon les prix publics de Binance (sans clé).
Règle, frais, critères et verdict sont importés tels quels de validate_tendance_crypto_v2.py.
Usage: python research/validate_tendance_crypto_v2_sources.py
"""

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from research import validate_tendance_crypto_v2 as epreuve

BINANCE = "https://data-api.binance.vision/api/v3/klines"
JOUR_MS = 86_400_000
DEBUT_MAX, FIN_MIN = pd.Timestamp("2018-06-30"), pd.Timestamp("2026-12-20")


def lire_url(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bacame"}), timeout=30) as r:
        return json.loads(r.read())


def serie(points: dict) -> pd.Series:
    if not points:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    return pd.Series(points, dtype=float).sort_index()[:epreuve.FIN]


def yahoo(ticker: str) -> pd.Series:
    from backtesting.data_loader import fetch_history

    return serie({pd.Timestamp(b["timestamp"].date()): b["close"] for b in fetch_history(ticker, "1d", "max")})


def binance(monnaie: str, lire=lire_url) -> pd.Series:
    """Clôtures journalières UTC, en USDT (très proche du dollar)."""
    points, debut = {}, int(pd.Timestamp("2017-11-01").timestamp() * 1000)
    while True:
        lot = lire(f"{BINANCE}?symbol={monnaie}USDT&interval=1d&limit=1000&startTime={debut}")
        for b in lot:
            points[pd.Timestamp(b[0], unit="ms").normalize()] = float(b[4])
        if len(lot) < 1000:
            return serie(points)
        debut = lot[-1][0] + JOUR_MS


def complete(s: pd.Series) -> bool:
    return len(s) > 0 and s.index[0] <= DEBUT_MAX and s.index[-1] >= FIN_MIN


def charger(lire_yahoo=yahoo, lire_binance=binance) -> pd.DataFrame:
    series, manquantes = {}, []
    for monnaie, tickers in epreuve.TICKERS.items():
        sources = [(f"Yahoo {t}", lire_yahoo, t) for t in tickers] + [("Binance", lire_binance, monnaie)]
        for nom, lire, code in sources:
            try:
                s = lire(code)
            except Exception as e:
                print(f"  {monnaie:5s} {nom} : {type(e).__name__}")
                continue
            if complete(s):
                series[monnaie] = s
                print(f"  {monnaie:5s} {nom} : {len(s)} jours, {s.index[0].date()} -> {s.index[-1].date()}, "
                      f"empreinte {epreuve.empreinte(s)}")
                break
            print(f"  {monnaie:5s} {nom} : incomplet ({len(s)} jours"
                  + (f", {s.index[0].date()} -> {s.index[-1].date()})" if len(s) else ")"))
        else:
            manquantes.append(monnaie)
    if manquantes:
        raise SystemExit(f"Manque {', '.join(manquantes)}. Épreuve annulée, rien n'a été consommé.")
    prix = pd.DataFrame(series)[epreuve.MONNAIES_V2]
    prix = prix.reindex(pd.date_range(prix.index[0], epreuve.FIN)).ffill(limit=3)
    trous = prix[epreuve.DEBUT:].isna().any()
    if trous.any():
        raise SystemExit(f"Trous de plus de 3 jours : {', '.join(trous[trous].index)}. Épreuve annulée, rien n'a été consommé.")
    return prix


if __name__ == "__main__":
    epreuve.charger = charger
    epreuve.main()
