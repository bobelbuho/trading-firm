"""Simule des versements mensuels, sans vente. Les prix incluent dividendes
et frais internes des fonds (cours ajustés)."""

from dataclasses import dataclass


@dataclass
class ContributionResult:
    paid: float
    final_value: float
    yearly_return_pct: float      # rendement annuel de l'argent réellement versé
    max_drawdown_pct: float       # pire baisse, hors effet des versements


def _yearly_return(flows: list[float], final_value: float) -> float:
    """Taux annuel qui transforme les versements (un par mois) en valeur finale."""
    low, high = -0.9, 2.0
    for _ in range(100):
        mid = (low + high) / 2
        growth = (1 + mid) ** (1 / 12)
        value = 0.0
        for f in flows:
            value = (value + f) * growth
        low, high = (mid, high) if value < final_value else (low, mid)
    return (low + high) / 2 * 100


def run_contributions(buy_prices: dict[str, list[float]], months: range, choose, first: float = 50.0,
                      monthly: float = 50.0, cost_pct: float = 0.001) -> ContributionResult:
    """`choose(m)` renvoie les parts {actif: fraction} décidées en fin de mois
    m ; l'achat se fait au prix du jour de bourse SUIVANT (buy_prices[a][m]).
    Le dernier mois sert seulement à valoriser."""
    units = {a: 0.0 for a in buy_prices}
    flows, unit_value, peak, worst, previous = [], 1.0, 1.0, 0.0, 0.0
    for m in months:
        value = sum(units[a] * buy_prices[a][m] for a in units)
        if previous > 0:
            unit_value *= value / previous
            peak = max(peak, unit_value)
            worst = max(worst, 1 - unit_value / peak)
        if m == months[-1]:
            return ContributionResult(sum(flows), value, _yearly_return(flows, value), worst * 100)
        amount = monthly + (first if not flows else 0.0)
        for asset, share in choose(m).items():
            units[asset] += amount * share * (1 - cost_pct) / buy_prices[asset][m]
        flows.append(amount)
        previous = sum(units[a] * buy_prices[a][m] for a in units)
    raise ValueError("Période vide")
