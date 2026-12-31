"""
Le tri de l'usine sur les 20 stratégies du 31/12/2026, avec des prix et des réseaux INVENTÉS (aucun vrai prix lu).
L'agitation des prix vient par vagues, comme en vrai. Un avantage est ajouté à la règle `periode_calme_7_50` : le tri le voit-il ?
    python research/labo/puissance_usine_2.py        (depuis trading-firm/, plusieurs minutes)
"""
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ICI / "tests"), str(ICI.parent / "societe" / "robot")]
import usine
from test_usine import reseau

HEURES = pd.date_range(usine.CHARGE, usine.FIN, freq="h", inclusive="left")
NOUVELLES = usine.CATALOGUE[151:171]


def vagues(rng, n):
    """Agitation qui dure : retour lent vers la normale, en environ 10 jours."""
    x, choc = np.zeros(n), rng.normal(0, 0.5 * (1 - 0.9959**2) ** 0.5, n)
    for i in range(1, n):
        x[i] = 0.9959 * x[i - 1] + choc[i]
    return np.exp(x - 0.125)


def monde(graine, effet, hausse):
    rng, n = np.random.default_rng(9000 + graine), len(HEURES)
    commun, agite = rng.standard_t(4, n) / 2**0.5 * 0.007, vagues(rng, n)
    prix = {}
    for m in usine.MONNAIES:
        a = agite * vagues(rng, n) ** 0.5
        r = a * (0.8 * commun + 0.6 * rng.standard_t(4, n) / 2**0.5 * 0.007) + hausse / 8766
        if effet:
            c = pd.DataFrame({"c": 100 * np.exp(np.cumsum(r))}, index=HEURES)
            pos = np.r_[0, np.asarray(usine.periode_calme(c, 7, 50), float)[:-1]]
            r = r + (pos - pos.mean()) * effet / 168
        c = 100 * np.exp(np.cumsum(r))
        o = np.r_[100, c[:-1]]
        prix[m] = pd.DataFrame({"o": o, "h": np.maximum(o, c), "l": np.minimum(o, c), "c": c, "v": a * rng.lognormal(0, 1, n)}, index=HEURES)
    res = {m: reseau(1000 * graine + k)[list(c)] for k, (m, c) in enumerate(usine.RESEAU.items())}
    return usine.enrichir(prix, None, res)


def un(cas):
    m = monde(*cas)
    return cas[1:], [usine.nom(f, p) for f, p in NOUVELLES if "CAND" in usine.essayer(f, p, m)["avis"]]


if __name__ == "__main__":
    cas = [(g, 0, h) for h in (0, 0.6) for g in range(100)] + [(g, e, 0) for e in (0.01, 0.02, 0.03, 0.04) for g in range(40)]
    trouve = defaultdict(list)
    with Pool() as p:
        for k, v in p.imap_unordered(un, cas):
            trouve[k].append(v)
    for (effet, hausse), v in sorted(trouve.items()):
        print(f"avantage {effet:.0%}/semaine, hausse {hausse:.0%}/an : {len(v)} mondes, {sum(map(bool, v))} avec une candidate, "
              f"bonne règle trouvée {sum('periode_calme_7_50' in x for x in v)}, noms {sorted({n for x in v for n in x})}")
