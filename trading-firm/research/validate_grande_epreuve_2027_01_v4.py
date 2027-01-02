"""
Grande épreuve de janvier 2027, version 4 (essai 30) : la version 3 sans `heures_du_jour_12_12`, dont le jumeau 24 h était identique à elle-même.
6 stratégies, p < 0,01 pour les 6 ensemble. Versions 1 à 3 ABANDONNÉES sans avoir été passées : ne jamais les inscrire. Aucun ordre.
Usage: python research/validate_grande_epreuve_2027_01_v4.py
"""

import sys
from dataclasses import replace
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from research import validate_grande_epreuve_2027_01_v3 as v3
from research.labo import epreuve_groupee as eg

ID, ESSAIS, RETIREE = "grande_epreuve_2027_01_v4", v3.ESSAIS, "heures_du_jour_12_12"


def strategies() -> list:
    return [s for s in v3.strategies() if s.nom != RETIREE]


def build_hypothesis():
    h = v3.build_hypothesis()
    return replace(h, id=ID, nom=h.nom.replace("7 idées", "6 idées"), prediction=h.prediction.replace("les 7", "les 6"), criteres_echec=h.criteres_echec | {"strategies": 6})


def preparer() -> tuple[dict, list]:
    prix = eg.charger()
    sortie = eg.RACINE / "resultats" / f"{ID}_financement.csv"      # la sortie écran peut être coupée sur le PC
    sortie.parent.mkdir(exist_ok=True)
    sortie.write_text("monnaie,debut,fin,vrai_financement_pct\n" + "".join(
        f"{m},{d.index[0]:%Y-%m-%d},{d.index[-1]:%Y-%m-%d},{100 * (d.f != eg.TAUX_INCONNU).mean():.1f}\n" for m, d in prix.items()), encoding="utf-8")
    return prix, strategies()


if __name__ == "__main__":
    eg.passer(build_hypothesis(), preparer, ESSAIS)
