"""
Les 171 stratégies de l'usine, refaites avec les frais des contrats perpétuels au lieu de l'achat au comptant.
Mêmes prix 2018-2020, mêmes décisions, mêmes critères de tri. Aucun prix de 2021 ou après. Un tri, jamais une validation.

    python -m research.labo.tri_contrats          écrit research/labo/tri_contrats.csv
"""

import csv
import io
import sys
import urllib.request
from math import erfc
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RACINE / "societe" / "robot"))
import usine

COUT = 0.0007                                # par ordre : 0,05 % de frais et 0,02 % d'écart
FINANCEMENT = 0.15                           # par an, payé par l'acheteur : moyenne du bitcoin 2020-2024 dans l'étude lue
AUTRES = ((0.0007, 0.0), (0.0007, 0.30), (0.0014, 0.15))      # affichés, ne changent pas l'avis


def prix_du_depot() -> dict:
    heures, sortie = pd.date_range(usine.CHARGE, usine.FIN, freq="h", inclusive="left"), {}
    for m in usine.MONNAIES:
        d = pd.read_csv(RACINE / "resultats" / f"prix_tri_{m}.csv.gz", index_col=0)
        d.index = pd.to_datetime(d.index, unit="ms")
        d = d.sort_index().reindex(heures)
        c = d.c.ffill()
        sortie[m] = d.assign(c=c, o=d.o.fillna(c), h=d.h.fillna(c), l=d.l.fillna(c), v=d.v.fillna(0))
    return sortie


def preparer(decision, prix: dict) -> list:
    out = []
    for d in prix.values():
        pos = np.r_[0.0, np.nan_to_num(np.asarray(decision(d), float))[:-1]]
        o, garde = d.o.to_numpy(), d.index >= usine.DEBUT
        pos = np.where(garde, pos, 0.0)
        out.append((pos[garde], np.r_[o[1:] / o[:-1] - 1, 0.0][garde], np.abs(np.diff(pos, prepend=0.0))[garde], d.index[garde]))
    return out


def mesurer(series: list, cout: float, financement: float) -> dict:
    net, ecart, trades = [], [], 0
    for pos, r, ordres, index in series:
        r = r - financement / 8766
        n = pos * r - ordres * cout
        trades += int((np.diff(pos, prepend=0.0) > 0).sum())
        net.append(pd.Series(n, index=index))
        ecart.append(pd.Series(n - pos.mean() * r, index=index))
    net, ecart = (pd.concat(x, axis=1).mean(axis=1) for x in (net, ecart))
    s = ecart.resample("W").sum()
    t = s.mean() / s.std() * len(s) ** 0.5 if s.std() > 0 else 0.0
    m1, m2 = net[:pd.Timestamp(usine.MILIEU) - pd.Timedelta(hours=1)].sum(), net[usine.MILIEU:].sum()
    return {"trades": trades, "net_an_pct": net.sum() / (len(net) / 8766) * 100, "m1": m1 * 100, "m2": m2 * 100,
            "p": 0.5 * erfc(t / 2 ** 0.5)}


def candidate(x: dict) -> bool:
    return x["trades"] >= usine.TRADES_MIN and x["m1"] > 0 and x["m2"] > 0 and x["p"] < usine.P_MAX


def main() -> None:
    usine.VIVANT = Path("/tmp/tri_contrats") if sys.platform != "win32" else usine.VIVANT
    prix = usine.enrichir(prix_du_depot(), usine.charger_activite(), usine.charger_reseau())
    connus = {x["id"]: x for x in csv.DictReader((RACINE / "resultats" / "usine.csv").open(encoding="utf-8"))}
    lignes = []
    for f, p in usine.CATALOGUE:
        s = preparer(lambda d: f(d, *p), prix)
        ancien, x = mesurer(s, usine.COUT, 0.0), mesurer(s, COUT, FINANCEMENT)
        ref = connus[usine.nom(f, p)]
        assert ancien["trades"] == int(ref["trades"]) and abs(ancien["net_an_pct"] - float(ref["net_an_pct"])) < 0.5, usine.nom(f, p)
        lignes.append({"id": usine.nom(f, p), "trades": x["trades"], "net_comptant_an_pct": ref["net_an_pct"],
                       "net_an_pct": round(x["net_an_pct"], 1), "net_1re_moitie_pct": round(x["m1"], 1), "net_2e_moitie_pct": round(x["m2"], 1),
                       "p": round(x["p"], 5), "candidate": candidate(x),
                       **{f"net_{c:.2%}_fin_{g:.0%}": round(mesurer(s, c, g)["net_an_pct"], 1) for c, g in AUTRES}})
    lignes.sort(key=lambda x: x["p"])
    sortie = Path(__file__).with_suffix(".csv")
    with sortie.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(lignes[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    print(len(lignes), "refaites ;", sum(x["candidate"] for x in lignes), "candidates ;", sum(x["net_an_pct"] > 0 for x in lignes), "gagnent après frais")
    print(pd.DataFrame(lignes).head(16).to_string())


if __name__ == "__main__":
    main()
