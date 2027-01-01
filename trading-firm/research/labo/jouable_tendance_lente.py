"""
La tendance lente est-elle jouable avec 650 €, et l'épreuve peut-elle voir un avantage ? AUCUN prix lu.
Les agitations (écart-type annuel) sont des HYPOTHÈSES de travail arrondies, pas des mesures. Ce n'est pas un essai.

    python -m research.labo.jouable_tendance_lente
"""
import csv
from pathlib import Path
from statistics import NormalDist

LISTE = Path(__file__).with_name("tendance_lente_marches.csv")
CAPITAL, CIBLE, PLAFOND = 650.0, 0.10, 2.0        # cible et plafond de la règle du 27/12/2026, inchangés
SIGNAL_MOYEN = 0.74                               # |signal| moyen, ordres_tendance_lente.py (marchés inventés)
AGITATION = {"Pétrole WTI": .35, "Gaz naturel": .55, "Cuivre": .22, "Platine": .25, "Maïs": .28, "Blé": .32, "Soja": .20,
             "Obligations d'État US": .15, "Hong Kong": .20, "Australie": .22, "Canada": .18, "Brésil": .35, "Inde": .20,
             "Corée du Sud": .25, "Taïwan": .22, "Suisse": .16}
N = NormalDist()


def marches() -> list[dict]:
    with LISTE.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def position(agitation: float, nombre: int, capital: float = CAPITAL) -> float:
    """Euros sur un marché quand les deux durées (120 et 250 jours) sont d'accord."""
    return capital / nombre * min(CIBLE / agitation, PLAFOND)


def cout_annuel(noms: list[str], financement: float) -> float:
    """Part du capital payée par an en financement (positions à l'achat ET à la vente)."""
    return financement * SIGNAL_MOYEN * sum(min(CIBLE / AGITATION[n], PLAFOND) for n in noms) / len(noms)


def sharpe_requis(annees: float, essais: int = 1, seuil: float = 0.05) -> float:
    return N.inv_cdf(1 - seuil / essais) / annees ** 0.5


def puissance(vrai_sharpe: float, annees: float) -> float:
    """Chance d'obtenir p < 0,05 (un seul côté, approximation normale) si le vrai Sharpe net est celui-là."""
    return 1 - N.cdf(N.inv_cdf(0.95) - vrai_sharpe * annees ** 0.5)


if __name__ == "__main__":
    M = marches()
    kraken = [m["marche"] for m in M if m["kraken_eee"]]
    for titre, noms in (("16 marchés", [m["marche"] for m in M]), (f"{len(kraken)} marchés Kraken", kraken)):
        print(f"\n{titre}, {CAPITAL:.0f} €")
        for n in noms:
            print(f"  {n:24s} position {position(AGITATION[n], len(noms)):6.1f} €")
        print("  financement payé, % du capital par an :",
              {f"{f:.1%}": f"{cout_annuel(noms, f):.2%}" for f in (.015, .03, .05)})
    print("\nSharpe à dépasser et chance de réussir p < 0,05")
    for a in (4, 14):
        print(f"  {a:2d} ans : requis {sharpe_requis(a):.2f} ; avec 1 460 essais {sharpe_requis(a, 1460):.2f} ; "
              + " ; ".join(f"vrai {s} -> {puissance(s, a):.0%}" for s in (.56, .28, .06)))
