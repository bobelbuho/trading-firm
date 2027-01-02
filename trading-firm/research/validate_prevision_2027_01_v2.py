"""
Épreuve unique de l'outil de prévision à 4 heures, version 2 (essai 31), sur 15 monnaies jamais lues. Règles : PROTOCOLE.md, vague 9 version 2.
Il achète à 60 % de chance de hausse, vend à découvert à 40 %, sort à 50 %. Il apprend chaque trimestre, sur le passé seulement.
Version 1 ABANDONNÉE sans avoir été passée : ne jamais l'inscrire. Aucun ordre, aucun argent, aucun levier.
Usage: python research/validate_prevision_2027_01_v2.py
"""

import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import sklearn

from research import validate_prevision_2027_01 as v1
from research.hypotheses.hypothesis import Hypothesis
from research.labo import epreuve_groupee as eg
from research.labo import prevision
from research.labo.prevision_tenir import position

ID, ESSAIS, HEURES, SEUIL = "prevision_2027_01_v2", 32, 4, 0.60


def strategies() -> list:
    return [eg.Strategie(f"prevision_{HEURES}h_{SEUIL:.2f}", lambda d: d.avis)]


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="L'outil de prévision à 4 heures gagne après frais sur 15 monnaies jamais lues, à l'achat et à la vente",
        raison="Les monnaies réagissent lentement aux mouvements du bitcoin et aux excès des dernières heures ; peu de capitaux corrigent ces retards sur les petites.",
        prediction="La règle gagne après frais et financement de 2021 à novembre 2025, mieux que la même position constante, puis encore l'année suivante.",
        criteres_echec={"heures": HEURES, "seuil": SEUIL} | eg.CRITERES,
        donnees_test=f"{', '.join(eg.base.MONNAIES)} : contrats USDT de Binance heure par heure. Examen 01/2021-11/2025, année cachée 12/2025-11/2026. "
                     "Bitcoin lu comme simple indice, jamais échangé (ses prix récents ont déjà servi). Réglage choisi parmi 18 essais sur 2018-2020. Prix partagés avec les essais 29 et 30.",
    )


def ajouter_avis(prix: dict, btc: pd.DataFrame, ancien: dict) -> dict:
    avant, eg.base.FIN = eg.base.FIN, eg.FIN                   # la version 1 lit la date de fin dans ce module
    try:
        chances = v1.prevoir(prix, btc, ancien, HEURES)
    finally:
        eg.base.FIN = avant
    return {m: d.assign(avis=position(chances[m].to_numpy(), SEUIL, True)) for m, d in prix.items()}


def preparer() -> tuple[dict, list]:
    print(f"  scikit-learn {sklearn.__version__}")
    tout = eg.charger(("BTC", *eg.base.MONNAIES))
    btc = tout.pop("BTC")
    if btc.index[-1] < pd.Timestamp(eg.FIN) - pd.Timedelta(hours=1):
        raise eg.base.Panne(f"bitcoin arrêté au {btc.index[-1]}")
    return ajouter_avis(tout, btc, prevision.prix_du_depot()), strategies()


if __name__ == "__main__":
    eg.passer(build_hypothesis(), preparer, ESSAIS)
