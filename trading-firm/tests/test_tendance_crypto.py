import numpy as np
import pandas as pd

from research.labo.tendance_crypto import DUREES_LENTES, MONNAIES, mesures, poids, portefeuille, signal
from research.validate_tendance_crypto import DEBUT, build_hypothesis, juger


def prix(graine, tendance=0.0, n=3280):
    rng = np.random.default_rng(graine)
    commun = rng.normal(0, 0.03, n)
    out = {}
    for m in MONNAIES:
        choc, r = rng.normal(0, 0.03, n), np.zeros(n)
        derive = 0.0
        for i in range(n):
            derive = 0.985 * derive + tendance * rng.normal()
            r[i] = derive + commun[i] + choc[i]
        out[m] = 100 * np.exp(np.cumsum(r - 0.0009))
    return pd.DataFrame(out, index=pd.date_range("2018-01-01", periods=n))


def test_signal_a_la_main():
    p = pd.Series([1, 2, 3, 4, 3.6, 3.4, 2.9, 5.0])
    # n=3 : entrée à 3 (stop 2) ; 4 (stop 3) ; 3,6 (stop 3,5) ; 3,4 passe dessous : sortie ; 5 : nouvelle entrée
    assert signal(p, 3).tolist() == [0, 0, 1, 1, 1, 0, 0, 1]


def test_aucune_donnee_du_futur():
    p = prix(1)["BTC"]
    entier = poids(p, DUREES_LENTES)
    for fin in (500, 900, 1500):
        assert np.allclose(poids(p[:fin], DUREES_LENTES), entier[:fin])


def test_position_gagnee_le_lendemain_et_frais_payes():
    p = prix(2)
    sans, avec = portefeuille(p, DUREES_LENTES, 0.0), portefeuille(p, DUREES_LENTES, 0.01)
    assert np.allclose(sans["net"] - avec["net"], sans["echange"] * 0.01)
    w = pd.DataFrame({c: poids(p[c], DUREES_LENTES) for c in p}) / 10
    assert np.allclose(sans["net"], (w.shift().fillna(0) * p.pct_change().fillna(0)).sum(axis=1))
    assert sans["expose"].max() <= 1.0


def test_le_hasard_echoue_presque_toujours():
    assert build_hypothesis().is_complete()
    reussites = sum(not juger(prix(g))["echecs"] for g in range(12))
    assert reussites <= 1


def test_une_vraie_tendance_est_reconnue():
    r = juger(prix(5, tendance=0.004))
    assert not r["echecs"] and mesures(portefeuille(prix(5, 0.004), DUREES_LENTES, debut=DEBUT))["sharpe"] > 1
