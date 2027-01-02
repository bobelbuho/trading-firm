"""
Grande épreuve de janvier 2027, version 3 (essai 30) : une seule stratégie par idée, 7 en tout, p < 0,01 pour les 7 ensemble.
Versions 1 et 2 ABANDONNÉES sans avoir été passées : ne jamais les inscrire. Règles : PROTOCOLE.md, vague 8 version 3. Aucun ordre.
Usage: python research/validate_grande_epreuve_2027_01_v3.py
"""

import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from research.hypotheses.hypothesis import Hypothesis
from research.labo import epreuve_groupee as eg

ID, ESSAIS = "grande_epreuve_2027_01_v3", 32
usine = eg.v1.usine
# La plus petite p de 2018-2020 dans chaque idée (tri_contrats.csv). `cassure` représente toute la tendance (elan, moyennes, macd).
CHOIX = ((usine.cassure, (168, 72), False), (usine.hausse_brutale, (4, 24), False), (usine.heures_du_jour, (12, 12), True), (usine.jour_de_semaine, (4,), True),
         (usine.volume_et_baisse, (3, 24), False), (usine.creux_en_hausse, (72, 14, 40), False), (usine.meche_basse, (2, 24), False))


def strategies() -> list:
    return [eg.Strategie(usine.nom(f, p), lambda d, f=f, p=p: f(d, *p), c) for f, p, c in CHOIX]


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Au moins une des 7 idées gagnantes de 2018-2020 gagne encore sur 15 monnaies jamais lues",
        raison="Les acheteurs de cryptomonnaies réagissent lentement et se suivent : certaines habitudes de prix peuvent durer et passer d'une monnaie à l'autre.",
        prediction="Au moins une règle gagne après frais et financement de 2021 à novembre 2025, mieux que le hasard pris sur les 7, puis encore l'année suivante.",
        criteres_echec={"strategies": len(CHOIX)} | eg.CRITERES,
        donnees_test=f"{', '.join(eg.base.MONNAIES)} : contrats USDT de Binance heure par heure. Examen 01/2021-11/2025, année cachée 12/2025-11/2026. "
                     "Monnaies neuves, marché connu : bitcoin et éther ont déjà été lus jusqu'à fin décembre 2026. Prix partagés avec les essais 29 et 31.",
    )


if __name__ == "__main__":
    eg.passer(build_hypothesis(), lambda: (eg.charger(), strategies()), ESSAIS)
