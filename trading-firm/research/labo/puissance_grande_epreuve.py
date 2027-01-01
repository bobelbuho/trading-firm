"""
La grande épreuve sait-elle dire non au hasard et oui à un vrai avantage ? Prix INVENTÉS seulement, 11 monnaies liées.

    python -m research.labo.puissance_grande_epreuve 40
"""

import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from research import validate_grande_epreuve_2027_01 as ge
from research import validate_volume_et_hausse_6_72 as base

NOMS = [m for m in base.MONNAIES if m not in base.SANS_CONTRAT_POSSIBLE]
# (nom, hausse du marché par an, force d'une vraie tendance de quelques jours, en part de l'agitation horaire)
CAS = (("hasard, marché plat", 0.0, 0.0), ("hasard, marché +60 %/an", 0.6, 0.0), ("hasard, hausse par vagues", "vagues", 0.0),
       ("vraie tendance faible", 0.0, 0.03), ("vraie tendance moyenne", 0.0, 0.05), ("vraie tendance forte", 0.0, 0.08))


def prix_inventes(graine: int, hausse=0.0, tendance: float = 0.0, noms=NOMS) -> dict:
    rng = np.random.default_rng([graine, 8])
    index = pd.date_range(base.CHARGE, base.FIN, freq="h", inclusive="left")
    n = len(index)
    lisse = lambda demi: pd.Series(rng.normal(size=n + 3000)).ewm(halflife=demi).mean().to_numpy()[3000:] * demi ** 0.5
    commun = np.exp(0.5 * lisse(300))
    marche = rng.standard_t(4, n) / 2 ** 0.5 * 0.007 * commun
    marche += 0.6 / 8766 * commun ** 2 / np.mean(commun ** 2) if hausse == "vagues" else hausse / 8766
    prix = {}
    for m in noms:
        propre = np.exp(0.4 * lisse(100))
        r = marche + rng.standard_t(4, n) / 2 ** 0.5 * 0.008 * propre
        if tendance:
            x = lisse(72)
            r = r + tendance * 0.008 * x / x.std()
        v = propre * commun * (1 + 60 * np.abs(r)) * rng.lognormal(0, 0.5, n)
        c = np.exp(np.cumsum(r))
        o = np.r_[1.0, c[:-1]]
        bruit = np.abs(rng.normal(0, 0.003, (2, n)))
        prix[m] = pd.DataFrame({"o": o, "h": np.maximum(o, c) * (1 + bruit[0]), "l": np.minimum(o, c) * (1 - bruit[1]), "c": c, "v": v,
                                "f": base.FINANCEMENT / 8766}, index=index)
    return prix


def un_monde(arg):
    x = ge.examiner(prix_inventes(*arg), ge.choisies())
    return min(y["p_ensemble"] for y in x) < ge.P_MAX, sum(y["avis"] == "REÇUE" for y in x)


def main() -> None:
    nombre = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    with Pool() as pool:
        for nom, hausse, tendance in CAS:
            z = pool.map(un_monde, [(g, hausse, tendance) for g in range(nombre)], chunksize=1)
            print(f"{nom} : au moins une reçue {sum(x[1] > 0 for x in z)}/{nombre} ; p seule {sum(x[0] for x in z)}/{nombre} ; "
                  f"reçues en moyenne {np.mean([x[1] for x in z]):.1f}", flush=True)


if __name__ == "__main__":
    main()
