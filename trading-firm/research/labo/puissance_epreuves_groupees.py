"""
Les essais 30 et 31 corrigés disent-ils non au hasard ? Agitation et volumes RÉELS de 2018-2020 répétés, sens de chaque heure tiré au sort.

    python -m research.labo.puissance_epreuves_groupees 60 4       (mondes pour l'essai 30, puis pour l'essai 31)
"""

import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from research import validate_grande_epreuve_2027_01_v3 as grande
from research import validate_prevision_2027_01_v2 as outil
from research.labo import epreuve_groupee as eg
from research.labo import prevision

NOMS = [m for m in eg.base.MONNAIES if m not in eg.base.SANS_CONTRAT_POSSIBLE]
REEL = prevision.prix_du_depot()
# (nom, hausse par an, hausse concentrée dans les moments agités, vraie tendance de quelques jours)
CAS = (("plat", 0.0, False, 0.0), ("+60 % par an, régulier", 0.6, False, 0.0), ("+60 %, surtout agité", 0.6, True, 0.0),
       ("+120 %, surtout agité", 1.2, True, 0.0), ("vraie tendance moyenne", 0.0, False, 0.05), ("vraie tendance forte", 0.0, False, 0.08))


def monde(graine: int, hausse: float, agite: bool, tendance: float, noms) -> dict:
    """Chaque monnaie reprend l'agitation d'une des 5 vraies, à la même date pour toutes. Le sens est commun à 60 %."""
    rng = np.random.default_rng([graine, 30])
    index = pd.date_range(eg.base.CHARGE, eg.FIN, freq="h", inclusive="left")
    n = len(index)
    base = {m: d.dropna() for m, d in REEL.items()}
    long = min(len(d) for d in base.values())
    k = (np.arange(n) + rng.integers(0, long)) % long
    commun, prix = rng.choice([-1, 1], n), {}
    for m in noms:
        d = base[rng.choice(list(base))].iloc[-long:]
        corps, haut, bas = (np.log(d[x] / d.o).to_numpy()[k] for x in "chl")
        sens = np.where(rng.random(n) < 0.6, commun, rng.choice([-1, 1], n))
        r = corps * sens
        v2 = corps ** 2
        r = r + hausse / 8766 * (v2 / v2.mean() if agite else 1.0)
        if tendance:
            x = pd.Series(rng.normal(size=n)).ewm(halflife=72).mean().to_numpy()
            r = r + tendance * corps.std() * x / x.std()
        h = np.maximum(np.where(sens > 0, haut, -bas), np.maximum(r, 0))
        l = np.minimum(np.where(sens > 0, bas, -haut), np.minimum(r, 0))
        o = np.exp(np.r_[0.0, np.cumsum(r)[:-1]])
        prix[m] = pd.DataFrame({"o": o, "h": o * np.exp(h), "l": o * np.exp(l), "c": o * np.exp(r), "v": d.v.to_numpy()[k], "f": 0.0}, index)
    return prix


def essai_30(a):
    x = eg.examiner(monde(*a, NOMS), grande.strategies(), 32)
    return min(y["p_ensemble"] for y in x), [y["id"] for y in x if y["avis"] == "REÇUE"]


def essai_31(a):
    prix = monde(*a, ["BTC", *NOMS])
    btc = prix.pop("BTC")
    x = eg.examiner(outil.ajouter_avis(prix, btc, REEL), outil.strategies(), 32)
    return x[0]["p_ensemble"], [y["id"] for y in x if y["avis"] == "REÇUE"]


def main() -> None:
    nombres = [int(x) for x in sys.argv[1:]] or [60, 4]
    with Pool() as pool:
        for essai, n in zip((essai_30, essai_31), nombres):
            for nom, *reste in CAS:
                z = pool.map(essai, [(g, *reste) for g in range(n)], chunksize=1)
                print(f"{essai.__name__} | {nom} : reçue {sum(bool(x[1]) for x in z)}/{n} ; p < 0,05 {sum(x[0] < 0.05 for x in z)} ; p < 0,01 {sum(x[0] < 0.01 for x in z)}", flush=True)


if __name__ == "__main__":
    main()
