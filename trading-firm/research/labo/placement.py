"""
Où placer 50 € au départ puis 50 €/mois ? Étude DESCRIPTIVE : toutes les dates
de départ possibles depuis 1871 (or : depuis 1971). Montants en euros
d'aujourd'hui (inflation retirée).
Usage: python -m research.labo.placement
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.labo import stats
from research.labo.donnees import actions_us_journalier, mensuel_reel
from research.labo.strategies import fonds_x2

FRAIS_FONDS = 0.0020      # ETF monde PEA
DUREES = (3, 5, 10, 15, 20)


def resume(g, annees: int) -> dict:
    mois = annees * 12
    v, verse = stats.versements(g, mois), 50 + 50 * mois
    return {"departs": len(v), "perte_pct": round(float((v < verse).mean() * 100), 1), "verse": verse,
            "pire": round(float(v.min())), "bas_10": round(float(np.percentile(v, 10))),
            "mediane": round(float(np.median(v))), "haut_10": round(float(np.percentile(v, 90)))}


def placements() -> dict[str, np.ndarray]:
    q = mensuel_reel()
    frais = FRAIS_FONDS / 12
    recent = q["1971":].dropna()
    melange = lambda t, w: sum(t[k] * x for k, x in w.items()).to_numpy() - frais
    return {
        "100 % actions (1871-2026)": melange(q, {"actions": 1.0}),
        "100 % actions, gains futurs réduits de 2 points/an": melange(q, {"actions": 1.0}) - 0.02 / 12,
        "60 % actions, 40 % obligations (1871-2026)": melange(q, {"actions": 0.6, "obligations": 0.4}),
        "100 % actions (1971-2026)": melange(recent, {"actions": 1.0}),
        "80 % actions, 20 % or (1971-2026)": melange(recent, {"actions": 0.8, "or": 0.2}),
        "100 % or (1971-2026)": melange(recent, {"or": 1.0}),
    }


def levier() -> dict:
    """Fonds x1 contre fonds x2 quotidien, 1951-2022, inflation non retirée."""
    d = actions_us_journalier()
    monthly = lambda r: ((1 + r).resample("ME").prod() - 1).to_numpy()
    one, two = monthly(d["r"] - FRAIS_FONDS / 252), monthly(fonds_x2(d))
    out = {}
    for a in (5, 10, 15, 20):
        v1, v2 = stats.versements(one, a * 12), stats.versements(two, a * 12)
        out[a] = {"x1": resume(one, a), "x2": resume(two, a), "x2_gagne_pct": round(float((v2 > v1).mean() * 100), 1)}
    out["pire_baisse_pct"] = {"x1": round(stats.max_drawdown(d["r"]) * 100, 1), "x2": round(stats.max_drawdown(fonds_x2(d)) * 100, 1)}
    return out


def main() -> None:
    table = {n: {a: resume(g, a) for a in DUREES} for n, g in placements().items()}
    result = {"placements_reels": table, "levier_nominal": levier()}
    Path(__file__).with_name("placement.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    for n, t in table.items():
        print("\n" + n)
        print(pd.DataFrame(t).T.to_string())
    print("\nLEVIER"); print(json.dumps(result["levier_nominal"], ensure_ascii=False))


if __name__ == "__main__":
    main()
