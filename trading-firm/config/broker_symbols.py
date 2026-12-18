"""
Noms des marchés chez le courtier. Le connecteur prend le PREMIER nom qui
existe vraiment sur ton compte ; s'il n'en trouve aucun, ce marché est refusé.
Ajoute ici le nom exact vu dans MT5 si un marché n'est pas reconnu.
"""

BROKER_SYMBOLS: dict[str, list[str]] = {
    "XAU/USD": ["XAUUSD", "GOLD"],
    "XAG/USD": ["XAGUSD", "SILVER"],
    "COPPER/USD": ["COPPER", "XCUUSD"],
    "SP500/USD": ["US_500", "US500", "SPX500"],
}


def candidates(symbol: str) -> list[str]:
    return BROKER_SYMBOLS.get(symbol, [symbol.replace("/", "")])
