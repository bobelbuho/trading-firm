"""
BlackoutTracker — qui est en pause « annonce économique », et à cause de qui.

Une pause peut viser un symbole ("EUR/USD") ou une devise ("USD"), et venir
de plusieurs agents à la fois. Elle n'est levée que lorsque TOUS les agents
qui l'ont demandée l'ont levée.
"""

_STABLECOINS = {"USDT": "USD", "USDC": "USD"}


class BlackoutTracker:
    def __init__(self) -> None:
        self._active: set[tuple[str, str]] = set()   # (clé, agent source)

    def add(self, key: str, source: str) -> None:
        self._active.add((key, source))

    def remove(self, key: str, source: str) -> None:
        self._active.discard((key, source))

    def covers(self, symbol: str) -> bool:
        keys = {key for key, _ in self._active}
        parts = set(symbol.split("/")) if "/" in symbol else {"USD"}
        parts = {_STABLECOINS.get(p, p) for p in parts}
        return symbol in keys or bool(parts & keys)
