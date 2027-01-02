"""
L'épreuve `financement_negatif_v1` sait-elle dire non au hasard et oui à un vrai avantage ? Prix INVENTÉS seulement.
Monde sans avantage : le prix baisse en moyenne d'exactement ce que l'acheteur reçoit, donc personne n'est payé pour rien.

    python -m research.labo.puissance_financement_negatif 60
"""

import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from research import validate_financement_negatif as ep

# (nom, hausse du marché par an, avantage réel en 24 h après un signal)
CAS = (("hasard, marché plat", 0.0, 0.0), ("hasard, marché +60 %/an", 0.6, 0.0), ("hasard, marché -40 %/an", -0.4, 0.0), ("hasard, hausse par vagues", "vagues", 0.0),
       ("avantage 0,25 % en 24 h", 0.0, 0.0025), ("avantage 0,5 %", 0.0, 0.005), ("avantage 1 %", 0.0, 0.01))


def monde(graine: int, hausse=0.0, avantage: float = 0.0, nombre: int | None = None, mort: bool = True) -> dict:
    """Contrats de la vraie liste, prix et financements inventés : paiement toutes les 8 h, plus bas après une chute, qui dure."""
    rng = np.random.default_rng([graine, 9])
    index = pd.date_range(ep.CHARGE, ep.FIN, freq="h", inclusive="left")
    n, l = len(index), ep.liste()
    noms = sorted(l.contrat.unique())[:nombre]
    k = len(noms)
    jour, paie = np.arange(n) // 24, np.flatnonzero(index.hour % 8 == 0)
    nj = jour[-1] + 1
    vague = lambda m, demi: pd.DataFrame(rng.normal(size=(nj + 300, m))).ewm(halflife=demi).mean().to_numpy()[300:] * demi ** 0.5
    commun = np.exp(0.5 * vague(1, 15))[:, 0]
    derive = 0.6 / 365 * commun ** 2 / np.mean(commun ** 2) if hausse == "vagues" else np.full(nj, hausse / 365)
    marche = rng.standard_t(4, n) / 2 ** 0.5 * 0.007 * commun[jour] + derive[jour] / 24
    propre = np.exp(0.5 * vague(k, 6))
    r = marche[:, None] + rng.standard_t(4, (n, k)) / 2 ** 0.5 * 0.011 * propre[jour]
    # Financement : normal à +0,01 % toutes les 8 h, parfois très négatif, et plus bas après une chute de la monnaie
    chute = pd.DataFrame(r).rolling(168, min_periods=1).sum().to_numpy()[paie]
    etat = vague(k, 2)[jour[paie]]
    taux = 0.0001 + 0.0002 * etat + 0.0004 * np.minimum(chute, 0) - 0.0012 * np.maximum(etat - 2.2, 0)
    f = np.full((n, k), np.nan)
    f[paie] = taux
    r[paie] += taux                                            # sans avantage : le prix rend ce que le financement donne
    o = np.exp(np.vstack([np.zeros(k), np.cumsum(r, axis=0)[:-1]]))
    c = np.exp(np.cumsum(r, axis=0))
    x = {"o": o, "c": c, "q": np.full((n, k), 1e6), "f": f, "index": index, "noms": noms}
    if mort:                                                   # un contrat sur cinq s'arrête en route
        for j in range(0, k, 5):
            x["o"][(s := rng.integers(n // 4, n)):, j] = x["c"][s:, j] = x["q"][s:, j] = x["f"][s:, j] = np.nan
    if avantage:
        e, j = np.nonzero(ep.decisions(ep.preparer(x))["tenu"])
        plus = np.zeros((n, k))
        for h in range(24):
            plus[np.minimum(e * 24 + ep.HEURE + h, n - 1), j] += avantage / 24
        s = np.cumsum(plus, axis=0)
        x["c"] = x["c"] * np.exp(s)
        x["o"] = x["o"] * np.exp(np.vstack([np.zeros(k), s[:-1]]))
    return ep.preparer(x)


def un_monde(arg):
    r = ep.juger(monde(*arg))
    return not r["echecs"], r["p_gain"] < ep.P_MAX, r["p_contre_les_autres_monnaies"] < ep.P_MAX, r["net_an_pct"], r["trades"], r["argent_investi_pct"]


def main() -> None:
    nombre = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    with Pool() as pool:
        for nom, hausse, avantage in CAS:
            z = np.array(pool.map(un_monde, [(g, hausse, avantage) for g in range(nombre)], chunksize=1), float)
            print(f"{nom} : reçue {z[:, 0].sum():.0f}/{nombre} ; p du gain {z[:, 1].sum():.0f} ; p contre les autres {z[:, 2].sum():.0f} ; "
                  f"net {z[:, 3].mean():.1f} %/an ; {z[:, 4].mean():.0f} trades ; investi {z[:, 5].mean():.1f} %", flush=True)


if __name__ == "__main__":
    main()
