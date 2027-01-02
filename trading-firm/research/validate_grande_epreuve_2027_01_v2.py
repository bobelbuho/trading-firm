"""
Grande épreuve de janvier 2027, version 2 : la même (validate_grande_epreuve_2027_01.py), avec des dates qui n'obligent plus à attendre.
Examen 2021 à novembre 2025, année cachée de décembre 2025 à novembre 2026. Stratégies, frais et critères identiques.
La version 1 est ABANDONNÉE sans avoir été passée : ne jamais l'inscrire. Aucun ordre, aucun argent.
Usage: python research/validate_grande_epreuve_2027_01_v2.py
"""

import gzip
import hashlib
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from research import validate_grande_epreuve_2027_01 as v1

ID, OUVERTURE = "grande_epreuve_2027_01_v2", date(2027, 1, 2)
ANNEE, FIN = "2025-12-01", "2026-12-01"                       # FIN exclue
DERNIER_MOIS = pd.Timestamp("2026-10-31 23:00")
hypothese_v1 = v1.build_hypothesis


def build_hypothesis():
    return replace(hypothese_v1(), id=ID, donnees_test=f"{', '.join(v1.base.MONNAIES)} : contrats USDT de Binance heure par heure. "
                   "Examen 01/2021-11/2025, année cachée 12/2025-11/2026 (colonnes « 2026 » du résultat). "
                   "Prix partagés avec volume_et_hausse_6_72, les deux épreuves étant figées avant toute lecture.")


def dernier_mois_complet(prix: dict) -> None:
    en_retard = [m for m, d in prix.items() if d.index[-1] == DERNIER_MOIS]
    if en_retard:
        raise v1.base.Panne(f"novembre 2026 absent pour {', '.join(en_retard)}")


def garder_prix(source: str, prix: dict, dossier: Path) -> None:
    """Prix sur le PC seulement, empreintes affichées. Ne calcule PAS les trades de volume_et_hausse, jugée à part plus tard."""
    dossier.mkdir(parents=True, exist_ok=True)
    for m, d in prix.items():
        texte = d.to_csv(float_format="%.10g", lineterminator="\n").encode()
        (dossier / f"{source}_{m}.csv.gz").write_bytes(gzip.compress(texte, mtime=0))
        print(f"  {m} : empreinte {hashlib.sha256(texte).hexdigest()[:12]}")


def reglages() -> list[tuple]:
    """(module, nom, valeur) : tout ce qui change par rapport à la version 1, et rien d'autre."""
    return [(v1, "ID", ID), (v1, "OUVERTURE", OUVERTURE), (v1, "ANNEE", ANNEE), (v1.base, "FIN", FIN),
            (v1, "build_hypothesis", build_hypothesis), (v1, "dernier_mois_complet", dernier_mois_complet),
            (v1.base, "garder", lambda source, prix, dossier, _sortie: garder_prix(source, prix, dossier)),
            (v1, "GARDES", v1.RACINE / "journal" / ID), (v1, "SORTIE", v1.RACINE / "resultats" / f"{ID}.csv")]


def main() -> None:
    for module, nom, valeur in reglages():
        setattr(module, nom, valeur)
    v1.main()


if __name__ == "__main__":
    main()
