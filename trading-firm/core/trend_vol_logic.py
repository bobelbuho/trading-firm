"""
Tendance + volatilité — règles STRICTES, achat et vente, une décision par
bougie journalière terminée. Même fonction pour le backtest et pour le robot.

ENTRÉE ACHAT : la moyenne rapide passe AU-DESSUS de la moyenne lente
ENTRÉE VENTE : la moyenne rapide passe EN DESSOUS
  ... et seulement si le marché est agité : volatilité sur 20 jours au moins
  au niveau `vol_min_percentile` de sa dernière année.
SORTIE : la moyenne rapide repasse du mauvais côté, ou le stop est touché
  (stop fixe à `atr_stop` x l'amplitude moyenne d'une journée).
"""

from dataclasses import dataclass

from core.indicators import atr, sma
from core.market_regime import realized_volatility, volatility_percentile

VOL_WINDOW = 20
VOL_LOOKBACK = 252
ATR_PERIOD = 20
ATR_WARMUP = 100


@dataclass(frozen=True)
class TrendVolParams:
    fast_period: int = 20
    slow_period: int = 50
    vol_min_percentile: float = 50.0
    atr_stop: float = 3.0

    @property
    def bars_needed(self) -> int:
        return max(self.slow_period + 1, VOL_WINDOW + VOL_LOOKBACK + 1, ATR_WARMUP)


def current_vol_percentile(bars: list[dict]) -> float:
    closes = [b["close"] for b in bars[-(VOL_WINDOW + VOL_LOOKBACK + 1):]]
    vols = [realized_volatility(closes[:end], VOL_WINDOW) for end in range(VOL_WINDOW + 1, len(closes) + 1)]
    return volatility_percentile(vols[-1], vols[:-1])


def decide(bars: list[dict], position_side: str | None, params: TrendVolParams = TrendVolParams()) -> dict:
    """Renvoie {"exit": bool, "entry": dict | None} à partir des bougies
    TERMINÉES. Les deux peuvent être vrais : on sort, puis on entre en sens
    inverse."""
    nothing = {"exit": False, "entry": None}
    if len(bars) < params.slow_period + 1:
        return nothing

    recent = bars[-(params.slow_period + 1):]
    fast, slow = sma(recent, params.fast_period), sma(recent, params.slow_period)
    prev_fast, prev_slow = sma(recent[:-1], params.fast_period), sma(recent[:-1], params.slow_period)

    must_exit = (position_side == "buy" and fast < slow) or (position_side == "sell" and fast > slow)

    side = None
    if prev_fast <= prev_slow and fast > slow:
        side = "buy"
    elif prev_fast >= prev_slow and fast < slow:
        side = "sell"

    if side is None or side == position_side or len(bars) < params.bars_needed:
        return {"exit": must_exit, "entry": None}

    percentile = current_vol_percentile(bars)
    if percentile < params.vol_min_percentile:
        return {"exit": must_exit, "entry": None}

    price = bars[-1]["close"]
    distance = params.atr_stop * atr(bars[-ATR_WARMUP:], ATR_PERIOD)
    if distance <= 0:
        return {"exit": must_exit, "entry": None}

    return {"exit": must_exit, "entry": {
        "side": side,
        "price": price,
        "stop_distance": distance,
        "stop_loss": price - distance if side == "buy" else price + distance,
        "take_profit": None,
        "reason": (
            f"MM{params.fast_period}/MM{params.slow_period} {'haussier' if side == 'buy' else 'baissier'}, "
            f"volatilité au {percentile:.0f}e percentile"
        ),
    }}
