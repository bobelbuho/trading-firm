"""
Retraits forcés allemands (« squeeze-out ») : l'idée est-elle jouable avec 650 € ? AUCUN cours de bourse lu ici.

Le gros actionnaire rachète de force les dernières actions à un prix fixé (la « compensation »). Un tribunal peut
augmenter ce prix des années plus tard, pour TOUS les anciens petits porteurs (loi SpruchG, § 13).
On achète avant le retrait, on est payé, puis on garde un droit gratuit au complément éventuel.

Chiffres d'études, pas des mesures à nous. Ce n'est pas un essai de stratégie.
PISTE CLASSÉE le 31/12/2026, sans lire un cours (raisons dans PROTOCOLE.md).

    python -m research.labo.retraits_forces
"""

# Complément moyen, intérêts compris, cas sans complément comptés 0 (études Solventis, citées par GSC Research).
# TOUTES les procédures terminées (contrats de domination, fusions, sorties de bourse), pas les seuls retraits forcés.
COMPLEMENTS = {2022: 0.135, 2023: 0.197, 2024: 0.259, 2025: 0.106, 2026: 0.131}
# Étude 2002-2011 : la compensation est 6,38 % SOUS le cours du jour de l'assemblée
SANS_INTERETS = 0.072  # la pire année (10,6 %) sans les intérêts, chiffre relevé par le Contrôle
SURCOTE_ANCIENNE = 1 / (1 - 0.0638) - 1
FRAIS, ECART, SEUIL_AN = 3.0, 0.01, 30.0  # les mêmes que pour les offres de rachat allemandes


def compensation(montant: float, surcote: float) -> float:
    """Somme rendue par le gros actionnaire pour `montant` euros dépensés, frais d'achat compris."""
    return (montant - FRAIS) / ((1 + surcote) * (1 + ECART))


def gain(montant: float, surcote: float, complement: float) -> float:
    return compensation(montant, surcote) * (1 + complement) - montant


def surcote_maximale(montant: float, complement: float, par_an: int) -> float:
    """Surcote au-dessus de laquelle `par_an` opérations ne rapportent plus 30 € par an."""
    return (montant - FRAIS) * (1 + complement) / ((montant + SEUIL_AN / par_an) * (1 + ECART)) - 1


def tresorerie(surcote: float, complement: float, par_an: int, delai: int, annees: int, versement: float = 0.0) -> list[float]:
    """Argent disponible à la fin de chaque année. Tout est remis à chaque opération ; le complément arrive `delai` ans après."""
    argent, dus, suite = 650.0, [0.0] * (annees + delai + 1), []
    for an in range(annees):
        argent += dus[an]
        for _ in range(par_an):
            rendu = compensation(argent, surcote)
            dus[an + delai] += rendu * complement
            argent = rendu
        argent += versement
        suite.append(argent)
    return suite


def surcote_maximale_attente(complement: float, par_an: int, delai: int = 8, annees: int = 12, plancher: float = 325.0) -> float:
    """Surcote au-dessus de laquelle l'argent disponible passe sous `plancher` en attendant les compléments (condition 3)."""
    bas, haut = -0.5, 0.5
    for _ in range(60):
        milieu = (bas + haut) / 2
        if min(tresorerie(milieu, complement, par_an, delai, annees)) >= plancher:
            bas = milieu
        else:
            haut = milieu
    return bas


def main() -> None:
    moyenne = sum(COMPLEMENTS.values()) / len(COMPLEMENTS)
    print(f"Complément moyen 2022-2026 : {moyenne:.1%} ; pire année : {min(COMPLEMENTS.values()):.1%} ; surcote ancienne : {SURCOTE_ANCIENNE:.1%}")
    for libelle, c in (("pire année", min(COMPLEMENTS.values())), ("moyenne", moyenne)):
        for s in (0.0, 0.03, SURCOTE_ANCIENNE, 0.10):
            print(f"  {libelle:10s} surcote {s:5.1%} : gain par opération {gain(650, s, c):6.1f} €, avance perdue en attendant {650 - compensation(650, s):5.1f} €")
        print(f"  {libelle:10s} surcote maximale pour 30 €/an : " + ", ".join(f"{n} op/an {surcote_maximale(650, c, n):.1%}" for n in (1, 2, 3)))
    print("  Surcote permise, 2 opérations par an :")
    for c in (0.106, SANS_INTERETS, 0.0):
        print(f"    complément {c:5.1%} : condition 1 {surcote_maximale(650, c, 2):5.1%} ; condition 3 {surcote_maximale_attente(c, 2):5.1%}")
    for delai in (4, 8):
        suite = tresorerie(SURCOTE_ANCIENNE, moyenne, 2, delai, 12)
        print(f"  Argent disponible, 2 op/an, complément après {delai} ans, sans versement : " + " ".join(f"{x:.0f}" for x in suite))


if __name__ == "__main__":
    main()
