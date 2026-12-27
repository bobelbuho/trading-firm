"""
Tendance sur 10 cryptos au comptant, achat seulement, sans levier.

Règle reprise de « Catching Crypto Trends » (Zarattini, Pagani, Barbon, avril 2025),
SANS le levier de 200 % des auteurs. Pour chaque monnaie et chaque durée n :
entrée quand la clôture est la plus haute des n derniers jours ; sortie quand elle
passe sous un stop qui ne fait que monter (milieu du plus haut et du plus bas sur n jours).
Taille : moyenne des signaux x (25 % / volatilité 90 jours), au plus 100 %, divisée par
le nombre de monnaies. On ne retouche la taille que si elle s'écarte de plus de 20 %.

Monnaies : les 10 plus grosses au 31/12/2017 (rapport annuel CoinGecko), GAGNANTES ET
PERDANTES. Choisir celles d'aujourd'hui fausserait le résultat (biais du survivant).
"""

import numpy as np
import pandas as pd

MONNAIES = ["BTC", "XRP", "ETH", "BCH", "ADA", "LTC", "IOTA", "XEM", "DASH", "XLM"]
DUREES_ETUDE = (5, 10, 20, 30, 60, 90, 150, 250, 360)
DUREES_LENTES = (20, 30, 60, 90, 150, 250, 360)
VOL_CIBLE, VOL_JOURS, SEUIL = 0.25, 90, 0.20
FRAIS = 0.005          # par achat ou vente : 0,40 % (Kraken Pro, ordre limite, petit compte) + 0,10 % d'écart
FRAIS_FORTS = 0.009    # ordre immédiat : 0,80 % + 0,10 %


def signal(prix: pd.Series, n: int) -> np.ndarray:
    """1 si la position est voulue après la clôture du jour, sinon 0."""
    p = prix.to_numpy(float)
    haut, bas = prix.rolling(n).max().to_numpy(), prix.rolling(n).min().to_numpy()
    out, dedans, stop = np.zeros(len(p)), False, 0.0
    for i in range(len(p)):
        if np.isnan(haut[i]):
            continue
        milieu = (haut[i] + bas[i]) / 2
        if dedans:
            if p[i] < stop:
                dedans = False
            else:
                stop = max(stop, milieu)
        elif p[i] >= haut[i]:
            dedans, stop = True, milieu
        out[i] = dedans
    return out


def poids(prix: pd.Series, durees=DUREES_ETUDE) -> pd.Series:
    """Part du budget de la monnaie (0 à 1), décidée à la clôture, seuil de 20 % compris."""
    s = np.mean([signal(prix, n) for n in durees], axis=0)
    vol = prix.pct_change().rolling(VOL_JOURS, min_periods=30).std().to_numpy() * np.sqrt(365)
    vise = np.nan_to_num(s * np.minimum(1.0, VOL_CIBLE / np.where(vol > 0, vol, np.nan)))
    out, tenu = np.zeros(len(vise)), 0.0
    for i, v in enumerate(vise):
        if (v == 0) or (tenu == 0) or abs(v / tenu - 1) > SEUIL:
            tenu = v
        out[i] = tenu
    return pd.Series(out, index=prix.index)


def portefeuille(prix: pd.DataFrame, durees=DUREES_ETUDE, frais: float = FRAIS, debut=None) -> pd.DataFrame:
    """net = résultat journalier ; reference = même exposition moyenne, mais constante et sans frais ;
    expose = part investie ; echange = part du capital achetée ou vendue."""
    nombre = prix.shape[1]
    w = pd.DataFrame({c: poids(prix[c].dropna(), durees) for c in prix}).reindex(prix.index).fillna(0.0) / nombre
    r = prix.pct_change(fill_method=None).fillna(0.0)
    tenu = w.shift().fillna(0.0)               # décidé la veille, gagné aujourd'hui
    if debut is not None:
        w, r, tenu = w[debut:], r[debut:], tenu[debut:].copy()
        tenu.iloc[0] = 0.0                     # on part de liquidités
    echange = tenu.diff().abs().fillna(tenu).sum(axis=1)
    net = (tenu * r).sum(axis=1) - echange * frais
    reference = (tenu.mean() * r).sum(axis=1)
    return pd.DataFrame({"net": net, "reference": reference, "expose": tenu.sum(axis=1), "echange": echange})


def mesures(d: pd.DataFrame) -> dict:
    n, jours = d["net"], 365
    courbe = (1 + n).cumprod()
    return {"rendement_an": courbe.iloc[-1] ** (jours / len(n)) - 1,
            "sharpe": n.mean() / n.std() * np.sqrt(jours) if n.std() > 0 else 0.0,
            "volatilite": n.std() * np.sqrt(jours),
            "baisse": (1 - courbe / courbe.cummax().clip(lower=1)).max(),
            "sharpe_reference": d["reference"].mean() / d["reference"].std() * np.sqrt(jours) if d["reference"].std() > 0 else 0.0,
            "exposition": d["expose"].mean(), "echange_an": d["echange"].mean() * jours}
