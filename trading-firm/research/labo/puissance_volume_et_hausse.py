"""
L'épreuve `validate_volume_et_hausse_6_72.py` sait-elle dire non au hasard et oui à un vrai avantage ? Prix INVENTÉS seulement.
11 monnaies liées à un même marché, agitation par vagues, grosses secousses, volume qui suit l'agitation. 2021 à 2026.

    python -m research.labo.puissance_volume_et_hausse 100
"""

import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from research import validate_volume_et_hausse_6_72 as ep

NOMS = [m for m in ep.MONNAIES if m not in ep.SANS_CONTRAT_POSSIBLE]
# (nom, hausse du marché par an, avantage total sur les 72 h d'après)
CAS = (("hasard, marché plat", 0.0, 0.0), ("hasard, marché +60 %/an", 0.6, 0.0), ("hasard, hausse par vagues", "vagues", 0.0),
       ("avantage 1 %", 0.0, 0.01), ("avantage 2 %", 0.0, 0.02), ("avantage 3 %", 0.0, 0.03), ("avantage 5 %", 0.0, 0.05))


def un_monde(arg):
    graine, hausse, bonus = arg
    rng = np.random.default_rng([graine, 7])
    index = pd.date_range(ep.CHARGE, ep.FIN, freq="h", inclusive="left")
    n = len(index)
    vague = lambda demi, force: np.exp(force * pd.Series(rng.normal(size=n + 3000)).ewm(halflife=demi).mean().to_numpy()[3000:] * demi ** 0.5)
    commun = vague(300, 0.5)
    marche = rng.standard_t(4, n) / 2 ** 0.5 * 0.007 * commun
    if hausse == "vagues":                                     # le marché monte quand il est agité
        marche += 0.6 / 8766 * commun ** 2 / np.mean(commun ** 2)
    else:
        marche += hausse / 8766
    prix = {}
    for m in NOMS:
        propre = vague(100, 0.4)
        r = marche + rng.standard_t(4, n) / 2 ** 0.5 * 0.008 * propre
        # Volume : suit l'agitation, la taille de l'heure, et reste haut quelques heures après un pic.
        v = propre * commun * (1 + 60 * np.abs(r)) * rng.lognormal(0, 0.5, n)
        pics = np.where(rng.random(n) < 1 / 1200, rng.uniform(5, 20, n), 0.0)
        v *= 1 + pics
        r = r * np.where(pics > 0, 3, 1)
        if bonus:
            c, o = np.cumsum(r), np.r_[0, np.cumsum(r)[:-1]]
            s = pd.Series(v)
            for i in np.flatnonzero((v > 6 * s.rolling(168).mean().shift(1).to_numpy()) & (c > o)):
                r[i + 2:i + 2 + ep.DUREE] += bonus / ep.DUREE
        c = np.exp(np.cumsum(r))
        o = np.r_[1.0, c[:-1]]
        prix[m] = pd.DataFrame({"o": o, "h": np.maximum(o, c), "l": np.minimum(o, c), "c": c, "v": v, "f": ep.FINANCEMENT / 8766}, index=index)
    x = ep.juger(prix)
    return not x["echecs"], x["trades"], x.get("net_par_trade_pct"), x.get("p"), x.get("pire_baisse_pct"), x["echecs"]


def main() -> None:
    nombre = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    with Pool() as pool:
        for nom, hausse, bonus in CAS:
            z = pool.map(un_monde, [(g, hausse, bonus) for g in range(nombre)], chunksize=1)
            causes = pd.Series(["sans la meilleure monnaie" if "plus sans " in e and "(" in e else e.split(" (")[0].split(" = ")[0] for x in z for e in x[5]]).value_counts()
            print(f"{nom} : {sum(x[0] for x in z)} réussites sur {nombre} ; p < 0,05 seule {sum(x[3] < 0.05 for x in z)} ; "
                  f"trades {np.median([x[1] for x in z]):.0f} ; net/trade {np.median([x[2] for x in z]):.2f} % ; "
                  f"pire baisse {np.median([x[4] for x in z]):.0f} % ; échecs {causes.head(4).to_dict()}", flush=True)


if __name__ == "__main__":
    main()
