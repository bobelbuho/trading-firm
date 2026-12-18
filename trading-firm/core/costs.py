"""Coûts de détention d'une position — fonctions pures."""

from datetime import datetime


def overnight_cost(entry_price: float, size: float, entry_time: datetime, exit_time: datetime,
                   pct_per_year: float) -> float:
    """Frais de nuit : une fraction annuelle du montant de la position,
    comptée par nuit passée. Une position ouverte et fermée le même jour ne
    paie rien."""
    nights = max((exit_time.date() - entry_time.date()).days, 0)
    return abs(entry_price * size) * (pct_per_year / 100) * nights / 365
