"""
Conditions fixées d'avance, calculées UNE fois et seulement pour une stratégie REÇUE (PROTOCOLE.md, 02/01/2027). Une condition manquée = veto.
Lit les prix gardés sur le PC dans journal/<épreuve>/ et ne publie aucun prix. Lancé par societe/robot/conditions_pc.py.

Essais 30 et 31 : battre, sur l'examen, une exposition constante calculée à part dans les heures calmes et dans les heures agitées.
Essai 31 : gagner aussi, examen et année cachée réunis, sur les 8 premières monnaies de la liste qui ont un contrat Kraken en Europe.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from research.labo import epreuve_groupee as eg

MEDIANE, MINIMUM = 90 * 24, 30 * 24                             # heures : médiane des 90 derniers jours, 30 au moins
HUIT = ("DOT", "BNB", "LINK", "XMR", "TRX", "THETA", "XTZ", "UNI")   # ordre de la liste du 31/12/2020, sans BSV, EOS, LEO ni CEL


def lire_prix(dossier: Path) -> dict:
    """Dans l'ordre de la liste des 15, comme pendant l'épreuve."""
    return {m: pd.read_csv(dossier / f"{m}.csv.gz", index_col=0, parse_dates=True) for m in eg.base.MONNAIES if (dossier / f"{m}.csv.gz").exists()}


def agite(d: pd.DataFrame) -> np.ndarray:
    """Vrai si l'agitation des 24 dernières heures dépasse sa médiane des 90 jours d'avant. Connu à l'ouverture de l'heure."""
    a = d.c.pct_change().rolling(24).std().shift(1)
    return (a > a.rolling(MEDIANE, min_periods=MINIMUM).median()).to_numpy()


def contre_deux_regimes(s: eg.Strategie, prix: dict) -> float:
    """Gain net de l'examen moins celui de la même position moyenne, prise à part au calme et dans l'agitation (sans frais), en %."""
    prix = eg.v1.usine.enrichir(prix, None)
    net = eg.gains(s, prix, eg.COUT).loc[:pd.Timestamp(eg.ANNEE) - pd.Timedelta(hours=1)].sum().sum()
    temoin = 0.0
    for d in prix.values():
        pos, fort = eg.tenue(s, d), agite(d)
        examen = np.asarray((d.index >= eg.DEBUT) & (d.index < eg.ANNEE))
        for regime in (fort, ~fort):
            g = examen & regime
            if g.any():
                moyenne = pos[g].mean()
                temoin += float((moyenne * eg.rendement(np.full(len(d), moyenne), d)[g]).sum()) / eg.POCHES
    return round((net - temoin) * 100, 2)


def huit_monnaies(s: eg.Strategie, prix: dict) -> float:
    """Gain net moyen de 8 poches, examen et année cachée réunis, en %. Une monnaie absente compte 0."""
    return round(float(eg.gains(s, {m: prix[m] for m in HUIT if m in prix}, eg.COUT).sum().sum()) * eg.POCHES / len(HUIT) * 100, 2)


def verifier(dossier: Path, strategies: list, huit: bool) -> list[dict]:
    prix, lignes = lire_prix(dossier), []
    for s in strategies:
        x = {"id": s.nom, "contre_calme_et_agite_pct": contre_deux_regimes(s, prix), "huit_monnaies_pct": huit_monnaies(s, prix) if huit else None}
        x["conditions"] = "remplies" if x["contre_calme_et_agite_pct"] > 0 and (not huit or x["huit_monnaies_pct"] > 0) else "MANQUÉES : veto"
        lignes.append(x)
    return lignes
