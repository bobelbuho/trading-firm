"""
Conditions fixées d'avance, calculées UNE fois et seulement pour une stratégie REÇUE (PROTOCOLE.md, 02/01/2027). Une condition manquée = veto.
Lit les prix gardés sur le PC dans journal/<épreuve>/ et ne publie aucun prix. Lancé par societe/robot/conditions_pc.py.

Essais 30 et 31 : battre, sur l'examen, une exposition constante calculée à part dans les heures calmes et dans les heures agitées ;
puis la même chose avec 10 classes d'agitation, avec p < 0,01 (la plus sévère de deux calculs).
Essai 31 : gagner aussi, examen et année cachée réunis, sur les 8 premières monnaies de la liste qui ont un contrat Kraken en Europe.
"""

from math import erfc
from pathlib import Path

import numpy as np
import pandas as pd

from research.labo import epreuve_groupee as eg

CLASSES, P_MAX = 10, 0.01
MEDIANE, MINIMUM = 90 * 24, 30 * 24                             # heures : médiane des 90 derniers jours, 30 au moins
HUIT = ("DOT", "BNB", "LINK", "XMR", "TRX", "THETA", "XTZ", "UNI")   # ordre de la liste du 31/12/2020, sans BSV, EOS, LEO ni CEL


def lire_prix(dossier: Path) -> dict:
    """Dans l'ordre de la liste des 15, comme pendant l'épreuve."""
    return {m: reparer(pd.read_csv(dossier / f"{m}.csv.gz", index_col=0, parse_dates=True)) for m in eg.base.MONNAIES if (dossier / f"{m}.csv.gz").exists()}


def reparer(d: pd.DataFrame) -> pd.DataFrame:
    """Le fichier est arrondi à 10 chiffres : sans cela, « taux inconnu » n'est plus reconnu et le vendeur recevrait 15 % par an."""
    return d.assign(f=np.where(np.isclose(d.f, eg.TAUX_INCONNU, rtol=1e-8, atol=0), eg.TAUX_INCONNU, d.f))


def agitation(d: pd.DataFrame) -> pd.Series:
    """Écart type des variations horaires de clôture sur 24 heures, décalé d'une heure."""
    return d.c.pct_change().rolling(24).std().shift(1)


def agite(d: pd.DataFrame) -> np.ndarray:
    """Vrai si l'agitation des 24 dernières heures dépasse sa médiane des 90 jours d'avant. Connu à l'ouverture de l'heure."""
    a = agitation(d)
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


def contre_dix_classes(s: eg.Strategie, prix: dict) -> dict:
    """Même idée avec 10 classes égales d'agitation par monnaie. Écart additionné par semaine ; p la plus sévère de deux calculs."""
    prix = eg.v1.usine.enrichir(prix, None)
    fin = pd.Timestamp(eg.ANNEE) - pd.Timedelta(hours=1)
    ecart = eg.gains(s, prix, eg.COUT).loc[:fin].sum(axis=1)
    for d in prix.values():
        pos, examen = eg.tenue(s, d), np.asarray((d.index >= eg.DEBUT) & (d.index < eg.ANNEE))
        rang = agitation(d)[examen].rank(method="first", pct=True)
        classe, temoin = np.full(len(d), -1), np.zeros(len(d))
        classe[examen] = np.where(rang.isna(), CLASSES, np.ceil(rang.fillna(1) * CLASSES) - 1)   # agitation inconnue : une classe à part
        for c in range(CLASSES + 1):
            g = classe == c
            if g.any():
                moyenne = pos[g].mean()
                temoin[g] = moyenne * eg.rendement(np.full(len(d), moyenne), d)[g] / eg.POCHES
        ecart = ecart - pd.Series(temoin[examen], d.index[examen]).reindex(ecart.index, fill_value=0.0)
    w = ecart.resample("W").sum().to_numpy()
    simple = 0.5 * erfc(w.mean() / w.std(ddof=1) * len(w) ** 0.5 / 2 ** 0.5) if w.std() > 0 else 1.0
    blocs = float(eg.v1.p_ensemble(w[:, None])[0])
    return {"contre_dix_classes_pct": round(float(w.sum()) * 100, 2), "dix_classes_p_simple": round(simple, 5), "dix_classes_p_blocs": round(blocs, 5),
            "dix_classes_ok": bool(w.sum() > 0 and max(simple, blocs) < P_MAX)}


def huit_monnaies(s: eg.Strategie, prix: dict) -> float:
    """Gain net moyen de 8 poches, examen et année cachée réunis, en %. Une monnaie absente compte 0."""
    return round(float(eg.gains(s, {m: prix[m] for m in HUIT if m in prix}, eg.COUT).sum().sum()) * eg.POCHES / len(HUIT) * 100, 2)


def verifier(dossier: Path, strategies: list, huit: bool) -> list[dict]:
    prix, lignes = lire_prix(dossier), []
    for s in strategies:
        x = {"id": s.nom, "contre_calme_et_agite_pct": contre_deux_regimes(s, prix), "huit_monnaies_pct": huit_monnaies(s, prix) if huit else None} | contre_dix_classes(s, prix)
        x["conditions"] = "remplies" if x["contre_calme_et_agite_pct"] > 0 and x["dix_classes_ok"] and (not huit or x["huit_monnaies_pct"] > 0) else "MANQUÉES : veto"
        lignes.append(x)
    return lignes
