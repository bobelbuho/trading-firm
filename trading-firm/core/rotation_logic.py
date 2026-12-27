"""
Rotation par versements — chaque mois, le versement va vers l'actif le plus
fort. On ne vend JAMAIS : zéro frais de vente, zéro levier.

Force d'un actif = moyenne de ses hausses sur 3, 6 et 12 mois.
"""

LOOKBACKS = (3, 6, 12)


def strongest(monthly: dict[str, list[float]], month: int, lookbacks: tuple[int, ...] = LOOKBACKS) -> str:
    """Actif le plus fort à la fin du mois `month`, sans rien lire d'après."""
    if month < max(lookbacks):
        raise ValueError("Pas assez d'historique pour mesurer la force")
    return max(sorted(monthly), key=lambda a: sum(monthly[a][month] / monthly[a][month - k] - 1 for k in lookbacks))
