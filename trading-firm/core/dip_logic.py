"""
Trois baisses — achat seulement, quelques jours.

ENTRÉE : l'indice clôture au-dessus de sa moyenne 200 jours ET vient de
baisser 3 jours de suite.
SORTIE : première clôture en hausse, ou 5e jour.
Stop de catastrophe très éloigné (6 x l'amplitude moyenne d'une journée) :
il protège d'un krach, il ne fait pas partie de la stratégie testée.
"""

from core.indicators import atr, sma

BAISSES, GARDE, MOYENNE = 3, 5, 200
STOP_ATR = 6.0


class DipParams:
    bars_needed = MOYENNE + 40


def target(bars: list[dict]) -> tuple[bool, bool]:
    """(position voulue après la dernière clôture, entrée décidée aujourd'hui).
    Recalculée depuis les bougies : un redémarrage ne change rien."""
    held, entered = 0, False
    for i in range(max(MOYENNE, len(bars) - 30), len(bars)):
        closes = [b["close"] for b in bars[i - BAISSES:i + 1]]
        up = closes[-1] > closes[-2]
        entered = False
        if held:
            held = 0 if up or held >= GARDE else held + 1
        if not held and all(b < a for a, b in zip(closes, closes[1:])) \
                and closes[-1] > sma(bars[:i + 1], MOYENNE):
            held, entered = 1, True
    return held > 0, entered


def decide(bars: list[dict], position_side: str | None, params: DipParams = DipParams()) -> dict:
    if len(bars) < MOYENNE + 1:
        return {"exit": False, "entry": None}
    wanted, entered = target(bars)
    if position_side:
        return {"exit": not wanted, "entry": None}
    if not entered:
        return {"exit": False, "entry": None}
    price, distance = bars[-1]["close"], STOP_ATR * atr(bars[-100:], 20)
    return {"exit": False, "entry": {
        "side": "buy", "price": price, "stop_distance": distance, "stop_loss": price - distance,
        "take_profit": None, "reason": f"{BAISSES} baisses de suite au-dessus de la moyenne {MOYENNE} jours",
    }}
