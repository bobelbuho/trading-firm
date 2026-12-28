"""
Mesure de faisabilité : offres de rachat allemandes servant en entier jusqu'à 100 actions.
Règle et seuil figés dans PROTOCOLE.md (28/12/2026) avant lecture des cours. Aucun ordre, aucune épreuve.

    python -m research.labo.petits_porteurs dossier_de_csv

Un fichier <symbole>.csv par action, colonnes timestamp et close (cours de fin de semaine).
"""

import csv
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

CAPITAL, MAX_ACTIONS, ECART, FRAIS_ACHAT = 650.0, 100, 0.01, 3.0
ANNEES = (2024, 2025, 2026)
SEUIL = 30.0


@dataclass(frozen=True)
class Offre:
    nom: str
    symbole: str
    debut: date
    fin: date
    prix_initial: float
    prix_final: float


OFFRES = (
    Offre("SVB 2021", "SVE", date(2021, 5, 12), date(2021, 5, 26), 120.0, 120.0),
    Offre("MBB 2024", "MBB", date(2024, 2, 5), date(2024, 3, 4), 96.0, 96.0),
    Offre("edding 2024", "EDD3", date(2024, 6, 10), date(2024, 6, 25), 39.0, 39.0),
    Offre("Aumann 2025", "AAG", date(2025, 3, 25), date(2025, 4, 22), 12.37, 14.25),
    Offre("All for One 2026", "A1OS", date(2026, 2, 18), date(2026, 3, 4), 38.60, 38.60),
    Offre("Funkwerk 2026", "FEW", date(2026, 3, 20), date(2026, 4, 17), 32.80, 32.80),
    Offre("Aumann 2026", "AAG", date(2026, 6, 12), date(2026, 7, 3), 16.50, 17.80),
    Offre("DEFAMA 2026", "DEF", date(2026, 11, 12), date(2026, 11, 27), 18.0, 18.0),
)


def cours_d_achat(cours: dict[date, float], offre: Offre) -> tuple[date, float] | None:
    """Premier cours le jour du début ou après. Plus de 7 jours, ou après la fin : pas de cours."""
    limite = min(offre.debut + timedelta(days=7), offre.fin)
    jours = [j for j in cours if offre.debut <= j <= limite]
    return (min(jours), cours[min(jours)]) if jours else None


def gain(offre: Offre, cours: float, prix_paye: float) -> tuple[int, float]:
    """(nombre d'actions, gain net en euros). 0 action si l'offre connue à l'achat ne paie pas les frais."""
    achat = cours * (1 + ECART)
    n = min(MAX_ACTIONS, int((CAPITAL - FRAIS_ACHAT) // achat))
    if n * (offre.prix_initial - achat) - FRAIS_ACHAT <= 0:
        return 0, 0.0
    return n, n * (prix_paye - achat) - FRAIS_ACHAT


def par_an(gains: dict[str, float], offres=OFFRES) -> float:
    return sum(gains.get(o.nom, 0.0) for o in offres if o.debut.year in ANNEES) / len(ANNEES)


def lire(fichier: Path) -> dict[date, float]:
    if not fichier.exists():
        return {}
    with fichier.open(encoding="utf-8", newline="") as f:
        return {date.fromisoformat(l["timestamp"]): float(l["close"]) for l in csv.DictReader(f)}


def main(dossier: str) -> None:
    final, initial = {}, {}
    for o in OFFRES:
        trouve = cours_d_achat(lire(Path(dossier) / f"{o.symbole}.csv"), o)
        if trouve is None:
            print(f"{o.nom:18} non mesuré (pas de cours)")
            continue
        n, final[o.nom] = gain(o, trouve[1], o.prix_final)
        initial[o.nom] = gain(o, trouve[1], o.prix_initial)[1]
        print(f"{o.nom:18} {trouve[0]} cours {trouve[1]:8.2f}  {n:3d} actions  gain {final[o.nom]:7.2f} €"
              f"  (sans hausse du prix : {initial[o.nom]:7.2f} €)")
    moyenne = par_an(final)
    recents = {o.nom: final.get(o.nom, 0.0) for o in OFFRES if o.debut.year in ANNEES}
    sans_meilleure = {k: v for k, v in recents.items() if k != max(recents, key=recents.get)}
    print(f"\nGain net moyen 2024-2026 : {moyenne:.1f} €/an (seuil {SEUIL:.0f})")
    print(f"  sans les hausses de prix : {par_an(initial):.1f} €/an")
    print(f"  sans la meilleure offre  : {par_an(sans_meilleure):.1f} €/an")
    print("RESTE OUVERTE (rien n'est prouvé)" if moyenne >= SEUIL else "PISTE CLASSÉE")


if __name__ == "__main__":
    main(sys.argv[1])
