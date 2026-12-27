"""
Lance les 6 hypothèses de PROTOCOLE.md et écrit research/labo/resultats.json.
Usage: python -m research.labo.lancer
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.labo import stats
from research.labo import strategies as s
from research.labo.donnees import actions_us_journalier, devises_journalier

SORTIE = Path(__file__).resolve().parent / "resultats.json"
PERIODES = {
    "H1": (("1951-01-01", "2006-12-31"), ("2007-01-01", "2022-12-31")),
    "H2": (("1951-01-01", "2015-10-31"), ("2015-11-01", "2022-12-31")),
    "H3": (("1951-01-01", "2016-12-31"), ("2017-01-01", "2022-12-31")),
    "H4": (("1951-01-01", "1988-12-31"), ("1989-01-01", "2022-12-31")),
    "H5": (("1975-01-01", "1999-12-31"), ("2000-01-01", "2026-12-31")),
    "H6": (("1951-01-01", "1990-12-31"), ("1991-01-01", "2022-12-31")),
}


def mesurer(r, garder, rf) -> dict:
    out = {"rendement": stats.cagr(r) * 100, "sharpe": stats.sharpe(r, rf), "baisse": stats.max_drawdown(r) * 100,
           "garder_rendement": stats.cagr(garder) * 100, "garder_sharpe": stats.sharpe(garder, rf),
           "garder_baisse": stats.max_drawdown(garder) * 100,
           "p": stats.p_sharpe_superieur(r, garder, rf)}
    return {k: round(v, 4) for k, v in out.items()}


def conditions(nom: str, m: dict) -> bool:
    if nom in ("H1", "H3"):
        return (m["sharpe"] > m["garder_sharpe"] and m["baisse"] <= 0.75 * m["garder_baisse"]
                and m["rendement"] >= m["garder_rendement"] - 1.0)
    if nom in ("H2", "H4"):
        return m["rendement"] > m["garder_rendement"] and m["sharpe"] > m["garder_sharpe"]
    if nom == "H5":
        return m["rendement"] > 0 and m["sharpe"] >= 0.30
    return m["victoires"] >= 60.0 and m["mediane"] > 0


def preparer() -> dict:
    """Pour chaque hypothèse, une fonction (debut, fin) -> mesures."""
    d, fx = actions_us_journalier(), devises_journalier()
    series = {"H1": s.h1_filtre(d), "H2": s.h2_levier_filtre(d), "H3": s.h3_volatilite(d), "H4": s.h4_fin_de_mois(d)}
    r5 = s.h5_devises(fx)

    def actions(nom):
        return lambda a, b: mesurer(series[nom][a:b], d["r"][a:b], d["rf"][a:b])

    def devises(a, b):
        x = r5[a:b]
        return {"rendement": round(stats.cagr(x) * 100, 4), "sharpe": round(stats.sharpe(x, 0 * x), 4),
                "baisse": round(stats.max_drawdown(x) * 100, 4), "p": round(stats.p_moyenne_positive(x), 4)}

    def reserve(a, b):
        w = s.h6_reserve(d[a:b])
        gain = (w["reserve"] / w["tout_de_suite"] - 1) * 100
        return {"fenetres": len(w), "victoires": round(float((gain > 0).mean() * 100), 2),
                "mediane": round(float(gain.median()), 2), "pire": round(float(gain.min()), 2),
                "meilleur": round(float(gain.max()), 2)}

    return {**{n: actions(n) for n in ("H1", "H2", "H3", "H4")}, "H5": devises, "H6": reserve}


def main() -> None:
    if SORTIE.exists():
        raise SystemExit("Déjà lancé : les périodes réservées ne s'ouvrent qu'une fois. Voir resultats.json")
    out = {}
    for nom, mesure in preparer().items():
        dev, reserve = PERIODES[nom]
        m = mesure(*dev)
        ok = conditions(nom, m) and m.get("p", 0.0) < 0.10
        out[nom] = {"mise_au_point": m, "reussie": ok, "reserve": None, "verdict": "REJETÉE"}
        if ok:
            out[nom]["reserve"] = mesure(*reserve)
    p = {n: v["reserve"]["p"] for n, v in out.items() if v["reserve"] and "p" in v["reserve"]}
    corrigees = stats.holm(p, essais=len(PERIODES))
    for nom, v in out.items():
        if v["reserve"] and conditions(nom, v["reserve"]):
            v["p_corrigee"] = corrigees.get(nom)
            v["verdict"] = "PROUVÉE" if corrigees.get(nom, 1.0) < 0.05 else "PROMETTEUSE"
    SORTIE.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=lambda x: x.item()), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False, default=lambda x: x.item()))


if __name__ == "__main__":
    main()
