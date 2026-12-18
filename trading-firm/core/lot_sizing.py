"""
Conversion UNITÉS -> LOTS.

Le RiskManager raisonne en unités (onces d'or, euros...). MetaTrader attend
des LOTS : 1 lot d'or vaut en général 100 onces, 1 lot de forex 100 000
unités. Envoyer des unités à la place de lots multiplierait la position par
100 ou par 100 000.
"""

from decimal import ROUND_DOWN, Decimal


def units_to_lots(units: float, contract_size: float, volume_step: float,
                  min_volume: float, max_volume: float) -> float:
    """Arrondit toujours VERS LE BAS (jamais plus de risque que prévu).
    Renvoie 0.0 si le plus petit lot du courtier dépasse la taille voulue :
    dans ce cas il ne faut PAS passer l'ordre."""
    if contract_size <= 0 or volume_step <= 0:
        raise ValueError(f"Spécification de contrat invalide: contract_size={contract_size}, step={volume_step}")
    step = Decimal(str(volume_step))
    raw = Decimal(str(units)) / Decimal(str(contract_size))
    lots = (raw / step).to_integral_value(rounding=ROUND_DOWN) * step
    lots = min(lots, Decimal(str(max_volume)))
    return float(lots) if lots >= Decimal(str(min_volume)) else 0.0


def quote_to_account_rate(spec: dict, price: dict, account_currency: str) -> float:
    """Valeur d'1 unité de la devise de cotation dans la devise du compte
    (ex. compte en EUR, or coté en USD). Refuse plutôt que deviner."""
    tick_value = price.get("lossTickValue") or price.get("profitTickValue")
    tick_size = spec.get("tickSize")
    contract_size = spec.get("contractSize")
    if tick_value and tick_size and contract_size:
        return tick_value / (tick_size * contract_size)
    if spec.get("profitCurrency") == account_currency:
        return 1.0
    raise ValueError(
        f"Conversion {spec.get('profitCurrency')} -> {account_currency} impossible pour {spec.get('symbol')}"
    )
