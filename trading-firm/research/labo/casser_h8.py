"""
Essais pour CASSER H8. Diagnostic après coup : il peut affaiblir le verdict,
jamais le renforcer. Usage: python -m research.labo.casser_h8
"""

import numpy as np
import pandas as pd

from research.labo import stats
from research.labo import strategies as s
from research.labo.donnees import actions_us_journalier, taux_court_journalier


def position(prix, baisses=3, garde=5, mm=200, sortie_hausse=True):
    down = prix.diff() < 0
    signal = (down.rolling(baisses).sum() == baisses)
    if mm:
        signal &= prix > prix.rolling(mm).mean()
    signal, up = signal.to_numpy(), (prix.diff() > 0).to_numpy()
    out, held = np.zeros(len(prix)), 0
    for i in range(len(prix)):
        if held:
            held = 0 if (sortie_hausse and up[i]) or held >= garde else held + 1
        if not held and signal[i]:
            held = 1
        out[i] = held > 0
    return pd.Series(out, index=prix.index)


def ligne(nom, x):
    x = x[x.index >= x.index[0]]
    print(f"{nom:52s} gain {stats.cagr(x)*100:+6.2f}%/an  Sharpe {stats.sharpe(x, 0*x):+.2f}  baisse {stats.max_drawdown(x)*100:5.1f}%")


def cfd_couts(d, e, frais, marge):
    jours = pd.Series(d.index, index=d.index).diff().dt.days.fillna(1)
    return e * (d["r"] - d["rf"] - marge * jours / 365) - e.diff().abs().fillna(e) * frais


def ouverture(d, pos):
    """Décision à la clôture, exécution à l'OUVERTURE suivante, entrée et sortie."""
    p = pos.shift().fillna(0.0)                       # position après l'ouverture du jour
    avant = p.shift().fillna(0.0)                     # position pendant la nuit
    nuit, jour = d["open"] / d["prix"].shift() - 1, d["prix"] / d["open"] - 1
    jours = pd.Series(d.index, index=d.index).diff().dt.days.fillna(1)
    return (avant * (nuit - d["rf"] - s.MARGE_CFD * jours / 365) + p * jour - (p - avant).abs() * s.FRAIS_CFD).fillna(0.0)


def main():
    d = actions_us_journalier()["1990":]
    e = position(d["prix"]).shift().fillna(0.0)
    assert np.allclose(s.h8_trois_baisses(d), s.cfd(d, e))
    for a, b in (("1990", "2008"), ("2009", "2022")):
        x = d[a:b]
        print(f"\n--- {a}-{b} ---")
        ligne("H8 telle quelle", s.cfd(d, e)[a:b])
        ligne("frais doublés (0,06 %)", cfd_couts(d, e, 0.0006, 0.03)[a:b])
        ligne("frais x4 (0,12 %)", cfd_couts(d, e, 0.0012, 0.03)[a:b])
        ligne("exécution un jour trop tard", s.cfd(d, e.shift().fillna(0.0))[a:b])
        for kw in ({"baisses": 2}, {"baisses": 4}, {"garde": 3}, {"garde": 10}, {"mm": 100}, {"mm": 0}, {"sortie_hausse": False}):
            ligne(f"variante {kw}", s.cfd(d, position(d["prix"], **kw).shift().fillna(0.0))[a:b])
        # Même nombre de jours investis, dates tirées au hasard parmi les jours au-dessus de la MM200.
        rng, pos = np.random.default_rng(stats.SEED), e[a:b].to_numpy()
        haut = (d["prix"] > d["prix"].rolling(200).mean()).shift(fill_value=False)[a:b].to_numpy()
        net = (x["r"] - x["rf"]).to_numpy()
        obs, pool = net[pos > 0].mean(), net[haut]
        rand = np.array([rng.choice(pool, int(pos.sum()), replace=False).mean() for _ in range(5000)])
        print(f"gain moyen par jour investi : {obs*1e4:.1f} pb contre {pool.mean()*1e4:.1f} pb un jour quelconque ; bat {(obs>rand).mean()*100:.1f}% des tirages")
        yearly = s.cfd(d, e)[a:b].groupby(x.index.year).sum() * 100
        print("années positives :", int((yearly > 0).sum()), "/", len(yearly), "| pires :", yearly.nsmallest(2).round(1).to_dict())

    import arch.data.nasdaq as nq
    import arch.data.sp500 as sp
    for nom, mod in (("S&P 500", sp), ("Nasdaq (marché jamais utilisé)", nq)):
        t = mod.load()
        k = pd.DataFrame({"prix": t["Adj Close"], "open": t["Open"], "r": t["Adj Close"].pct_change().fillna(0)})
        k["rf"] = taux_court_journalier(k.index)
        pos = position(k["prix"])
        print(f"\n--- {nom}, 1999-2018, avec prix d'ouverture ---")
        ligne("exécution à la clôture du signal", s.cfd(k, pos.shift().fillna(0.0)))
        ligne("exécution à l'ouverture du lendemain", ouverture(k, pos))
        print("p (clôture) :", round(stats.p_moyenne_positive(s.cfd(k, pos.shift().fillna(0.0))), 4))


if __name__ == "__main__":
    main()
