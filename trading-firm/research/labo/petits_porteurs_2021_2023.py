"""
Suite de petits_porteurs.py : offres allemandes 2021-2023, liste faite sans regarder la clause.
Règle et seuil figés dans PROTOCOLE.md (29/12/2026) avant lecture des clauses et des cours.

    python -m research.labo.petits_porteurs_2021_2023 dossier_de_csv

priorite : "oui" (document lu, servis en entier jusqu'à 100), "non" (document lu), "?" (document non lu).
Seules les "oui" comptent dans le verdict. Prix ou dates None : non trouvés.
"""

import sys
from datetime import date
from pathlib import Path

from research.labo import petits_porteurs as pp
from research.labo.petits_porteurs import Offre

ANNEES = 3
d = date
# (offre, priorite). Début = 1er jour d'acceptation, ou date de publication si le document n'a pas été lu.
# Fins de Bavaria, Datron et Advanced Blockchain SUPPOSÉES : elles ne servent qu'à borner la recherche du cours d'achat.
OFFRES = (
    (Offre("Elmos 2021", "ELG", d(2021, 8, 12), d(2021, 9, 1), 36.0, 39.0), "oui"),
    (Offre("SVB 2021", "SVE", d(2021, 5, 12), d(2021, 5, 26), 120.0, 120.0), "oui"),
    (Offre("Hövelrat 2021", "C9T", d(2021, 11, 26), d(2021, 12, 10), 6.60, 6.60), "oui"),
    (Offre("Amadeus Fire 2023", "AAD", d(2023, 9, 27), d(2023, 10, 17), 112.50, 112.50), "oui"),
    # Priorité seulement « possible » dans le document ; résultat publié : tous servis à 36,96 %.
    (Offre("USU 2022", "OSP2", d(2022, 9, 7), d(2022, 10, 5), 18.75, 18.75), "non"),
    (Offre("Scout24 2021", "G24", d(2021, 4, 1), d(2021, 4, 16), 69.66, 69.66), "?"),
    (Offre("Bavaria 02/2021", "B8A", d(2021, 2, 12), d(2021, 3, 5), 62.50, 62.50), "?"),
    (Offre("Datron 2021", "DAR", d(2021, 3, 18), d(2021, 4, 15), 9.30, 9.30), "?"),
    (Offre("KST 2022", "KSW", d(2022, 2, 21), d(2022, 3, 11), 1.62, 1.62), "?"),
    (Offre("Advanced Blockchain 2023", "ABX", d(2023, 1, 9), d(2023, 1, 23), 3.10, 3.10), "?"),
)


def mesurer(cours: dict[str, dict], ecart: float = pp.ECART) -> dict[str, tuple | None]:
    """{nom: (jour, cours, actions, gain, gain sans hausse de prix)}, ou None si aucun cours."""
    avant, sortie = pp.ECART, {}
    pp.ECART = ecart
    try:
        for o, _ in OFFRES:
            t = pp.cours_d_achat(cours.get(o.symbole, {}), o)
            sortie[o.nom] = None if t is None else (*t, *pp.gain(o, t[1], o.prix_final),
                                                    pp.gain(o, t[1], o.prix_initial)[1])
    finally:
        pp.ECART = avant
    return sortie


def par_an(mesures: dict, colonne: int = 3, plafond: bool = False) -> float:
    return sum(mesures[o.nom][colonne] for o, p in OFFRES
               if (plafond or p == "oui") and mesures[o.nom]) / ANNEES


def main(dossier: str) -> None:
    cours = {o.symbole: pp.lire(Path(dossier) / f"{o.symbole}.csv") for o, _ in OFFRES}
    m = mesurer(cours)
    for o, p in OFFRES:
        if m[o.nom] is None:
            print(f"{o.nom:26} priorité {p:3}  non mesuré (pas de cours)")
        else:
            j, c, n, g, gi = m[o.nom]
            print(f"{o.nom:26} priorité {p:3}  {j} cours {c:7.2f}  {n:3d} actions  gain {g:7.2f} €  (sans hausse {gi:7.2f})")
    gains = [m[o.nom][3] for o, p in OFFRES if p == "oui" and m[o.nom]]
    total = par_an(m)
    print(f"\nGain net moyen 2021-2023 : {total:.1f} €/an (seuil {pp.SEUIL:.0f})")
    print(f"  sans les hausses de prix : {par_an(m, 4):.1f}")
    print(f"  avec 3 % d'écart         : {par_an(mesurer(cours, 0.03)):.1f}")
    print(f"  sans la meilleure offre  : {(sum(gains) - max(gains, default=0)) / ANNEES:.1f}")
    print(f"  plafond, priorité partout : {par_an(m, plafond=True):.1f}")
    print("RESTE OUVERTE (rien n'est prouvé)" if total >= pp.SEUIL else "PISTE CLASSÉE")


if __name__ == "__main__":
    main(sys.argv[1])
