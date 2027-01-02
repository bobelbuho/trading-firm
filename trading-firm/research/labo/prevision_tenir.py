"""
L'outil de prévision, en gardant la position tant que l'avis ne change pas de camp, pour payer moins de frais.
Prix 2018-2020 seulement. 12 essais écrits d'avance : 3 horizons x 2 seuils x (achat seul, achat et vente). Un laboratoire, jamais une validation.

    python -m research.labo.prevision_tenir        écrit research/labo/prevision_tenir.csv
"""

from math import erfc
from pathlib import Path

import numpy as np
import pandas as pd

from research.labo import prevision as pv

HORIZONS, SEUILS = (1, 4, 12), (0.55, 0.60)


def position(chance: np.ndarray, seuil: float, vente: bool) -> np.ndarray:
    """Entre quand l'outil est sûr, sort quand la chance repasse de l'autre côté de 50 %."""
    pos, p = np.zeros(len(chance)), 0.0
    for i, c in enumerate(chance):
        if c >= seuil:
            p = 1.0
        elif c <= 1 - seuil:
            p = -1.0 if vente else 0.0
        elif (p > 0 and c < 0.5) or (p < 0 and c > 0.5):
            p = 0.0
        pos[i] = p
    return pos


def mesurer(prevu: pd.DataFrame, prix: dict, seuil: float, vente: bool, cout: float, retard: int = 0) -> dict:
    net, ecart, ordres = [], [], 0.0
    for m, d in prix.items():
        q = prevu[prevu.monnaie == m].chance.reindex(d.index)
        garde = d.index >= pv.TRIMESTRES[0]
        pos = position(q.fillna(0.5).to_numpy(), seuil, vente)
        k = 1 + retard
        pos = np.where(garde, np.r_[np.zeros(k), pos[:-k]], 0.0)
        o = d.o.to_numpy()
        r = np.nan_to_num(np.r_[o[1:] / o[:-1] - 1, 0.0])
        change = np.abs(np.diff(pos, prepend=0.0))
        n = pos * r - change * cout - np.maximum(pos, 0) * pv.FINANCEMENT / 8766      # la vente ne reçoit rien : prudent
        ordres += change.sum()
        net.append(pd.Series(n[garde], d.index[garde]))
        ecart.append(pd.Series((n - pos[garde].mean() * r)[garde], d.index[garde]))
    net, ecart = (pd.concat(x, axis=1).mean(axis=1) for x in (net, ecart))
    s, cumul = ecart.resample("W").sum(), net.cumsum()
    return {"ordres_par_monnaie_an": round(ordres / len(prix) / (len(net) / 8766)), "net_2019_pct": round(net["2019"].sum() * 100, 1), "net_2020_pct": round(net["2020"].sum() * 100, 1),
            "pire_baisse_pct": round((cumul.cummax().clip(lower=0) - cumul).max() * 100, 1), "p": round(0.5 * erfc(s.mean() / s.std() * len(s) ** 0.5 / 2 ** 0.5), 5)}


def main() -> None:
    prix, lignes = pv.prix_du_depot(), []
    for h in HORIZONS:
        prevu = pv.prevoir(prix, h, "arbres")
        for seuil in SEUILS:
            for vente in (False, True):
                x = mesurer(prevu, prix, seuil, vente, pv.COUT)
                lent = mesurer(prevu, prix, seuil, vente, pv.COUT, 1)
                double = mesurer(prevu, prix, seuil, vente, 2 * pv.COUT)
                lignes.append({"heures": h, "seuil": seuil, "sens": "achat et vente" if vente else "achat"} | x | {
                    "une_heure_plus_tard_pct": round(lent["net_2019_pct"] + lent["net_2020_pct"], 1), "frais_doubles_pct": round(double["net_2019_pct"] + double["net_2020_pct"], 1)})
    t = pd.DataFrame(lignes)
    t.to_csv(Path(__file__).with_suffix(".csv"), index=False, lineterminator="\n")
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
