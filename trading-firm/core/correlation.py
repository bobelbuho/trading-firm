"""Groupes d'actifs qui bougent ensemble — partagé par le backtest et le robot."""

_GROUPS = {
    "BTC/USDT": "crypto", "ETH/USDT": "crypto",
    "EUR/USD": "forex", "GBP/USD": "forex", "AUD/USD": "forex", "NZD/USD": "forex",
    "XAU/USD": "metaux", "XAG/USD": "metaux", "COPPER/USD": "metaux",
    "AAPL": "actions", "TSLA": "actions", "SP500/USD": "actions",
}


def correlation_group(symbol: str) -> str:
    return _GROUPS.get(symbol, symbol)


def group_exposure_pct(symbol: str, positions: dict[str, dict], capital: float) -> float:
    """Montant déjà engagé sur le groupe de `symbol`, en % du capital."""
    group = correlation_group(symbol)
    total = sum(p["size"] * p["entry_price"] * p.get("quote_rate", 1.0)
                for s, p in positions.items() if correlation_group(s) == group)
    return total / capital * 100 if capital else 0.0
