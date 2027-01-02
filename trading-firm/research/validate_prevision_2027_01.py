"""
Épreuve unique de l'outil de prévision, sur 15 monnaies jamais lues (PROTOCOLE.md, vague 9). Deux versions jugées ensemble : 4 h et 12 h.
Il achète quand la chance de hausse atteint 60 %, vend à découvert quand elle tombe à 40 %, et sort quand elle repasse 50 %.
Il apprend chaque trimestre sur le passé seulement. Jamais plus que l'argent de la poche. Aucun ordre, aucun argent.
Usage: python research/validate_prevision_2027_01.py
"""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from research import validate_grande_epreuve_2027_01 as moteur
from research import validate_grande_epreuve_2027_01_v2 as v2
from research.hypotheses.hypothesis import Hypothesis
from research.labo import prevision
from research.labo.prevision_tenir import position

base = moteur.base
ID, OUVERTURE = "prevision_2027_01", date(2027, 1, 2)
HORIZONS, SEUIL, P_MAX = (4, 12), 0.60, 0.01


def tenir_l_avis(d, h):
    return d[f"avis_{h}"]


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="L'outil de prévision à 4 h et 12 h gagne après frais sur 15 monnaies jamais lues, à l'achat et à la vente",
        raison="Les monnaies réagissent lentement aux mouvements du bitcoin et aux excès des dernières heures ; peu de capitaux corrigent ces retards sur les petites.",
        prediction="Une version au moins gagne après frais et financement en 2021-2025, mieux que le hasard pris sur les deux, puis encore de décembre 2025 à novembre 2026.",
        criteres_echec={"versions": 2, "seuil": SEUIL, "p_des_deux_ensemble_max": P_MAX, "trades_min": moteur.TRADES_MIN, "net_frais_doubles_min": 0.0,
                        "net_sans_la_meilleure_monnaie_min": 0.0, "net_une_heure_plus_tard_min": 0.0, "net_sans_les_3_meilleures_semaines_min": 0.0,
                        "pire_baisse_max_pct_apres_reduction": moteur.BAISSE_MAX, "gain_an_min_pct_apres_reduction": moteur.GAIN_MIN, "annee_cachee_net_min": 0.0,
                        "annee_cachee_contre_exposition_constante_min": 0.0, "annee_cachee_frais_doubles_min": 0.0},
        donnees_test=f"{', '.join(base.MONNAIES)} : contrats USDT de Binance heure par heure. Examen 01/2021-11/2025, année cachée 12/2025-11/2026. "
                     "Bitcoin lu comme simple indice, jamais échangé (ses prix horaires récents ont déjà servi). Réglages choisis parmi 18 essais sur 2018-2020.",
    )


def prevoir(prix: dict, btc: pd.DataFrame, ancien: dict, h: int) -> dict:
    """{monnaie: chance de hausse}, trimestre par trimestre. Départ : les 5 monnaies de 2018-2020, puis le passé des 15."""
    def tableau(p):
        x = prevision.indices(p)
        return {m: x[m].assign(gain=prevision.suite(d.o, h)) for m, d in p.items()}
    neuf = tableau(prix | {"BTC": btc})
    del neuf["BTC"]
    socle = pd.concat(tableau(ancien).values()).dropna()
    socle = socle[socle.index < pd.Timestamp(base.DEBUT) - pd.Timedelta(hours=h + 2)]
    tout = pd.concat(neuf.values()).dropna()
    cols = [c for c in socle if c != "gain"]
    out = {m: pd.Series(0.5, index=d.index) for m, d in prix.items()}
    for a in pd.date_range(base.DEBUT, base.FIN, freq="QS", inclusive="left"):
        b = a + pd.DateOffset(months=3)
        passe = pd.concat([socle, tout[tout.index < a - pd.Timedelta(hours=h + 2)]])    # réponse connue avant la prévision
        mod = prevision.modeles()["arbres"].fit(passe[cols], passe.gain > 0)
        for m, x in neuf.items():
            x = x.loc[(x.index >= a) & (x.index < b), cols].dropna()
            if len(x):
                out[m].loc[x.index] = mod.predict_proba(x)[:, 1]
    return out


def ajouter_avis(prix: dict, btc: pd.DataFrame, ancien: dict) -> dict:
    sortie = {m: d.copy() for m, d in prix.items()}
    for h in HORIZONS:
        for m, c in prevoir(prix, btc, ancien, h).items():
            sortie[m][f"avis_{h}"] = position(c.to_numpy(), SEUIL, True)
    return sortie


def gains(pos: dict, prix: dict, cout: float) -> pd.DataFrame:
    """Comme le moteur, mais une position vendue à découvert paie aussi ses frais si le contrat est retiré."""
    index, out = pd.date_range(base.DEBUT, base.FIN, freq="h", inclusive="left"), {}
    for m, d in prix.items():
        o = d.o.to_numpy()
        r = np.r_[o[1:], d.c.iloc[-1]] / o - 1 - d.f.to_numpy()
        ordres = np.abs(np.diff(pos[m], prepend=0.0))
        ordres[-1] += abs(pos[m][-1])
        out[m] = pd.Series(pos[m] * r - ordres * cout, index=d.index).reindex(index, fill_value=0.0) / len(base.MONNAIES)
    return pd.DataFrame(out)


charger_base = base.charger_tout


def charger_tout() -> tuple[str, dict]:
    source, prix = charger_base()
    charger = base.charger_contrat if source == "contrats" else base.charger_comptant
    btc = base.verifier("BTC", charger("BTC")[0])
    if btc.index[-1] < pd.Timestamp(base.FIN) - pd.Timedelta(hours=1):
        raise base.Panne(f"bitcoin arrêté au {btc.index[-1]}")
    return source, ajouter_avis(prix, btc, prevision.prix_du_depot())


def reglages() -> list[tuple]:
    """Ce qui change dans le moteur de la grande épreuve. Le calcul, la correction du hasard et les critères sont les siens."""
    g = [x for x in v2.reglages() if x[1] in ("ANNEE", "FIN", "dernier_mois_complet", "garder")]
    return g + [(moteur, "ID", ID), (moteur, "OUVERTURE", OUVERTURE), (moteur, "P_MAX", P_MAX), (moteur, "NOMBRE", len(HORIZONS)),
                (moteur, "choisies", lambda: [(tenir_l_avis, (h,)) for h in HORIZONS]), (moteur, "gains", gains), (moteur, "build_hypothesis", build_hypothesis),
                (base, "charger_tout", charger_tout), (moteur, "GARDES", moteur.RACINE / "journal" / ID), (moteur, "SORTIE", moteur.RACINE / "resultats" / f"{ID}.csv")]


def main() -> None:
    for module, nom, valeur in reglages():
        setattr(module, nom, valeur)
    moteur.main()


if __name__ == "__main__":
    main()
