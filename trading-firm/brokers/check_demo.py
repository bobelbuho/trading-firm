"""
check_demo.py — vérifie la connexion au compte démo SANS PASSER AUCUN ORDRE.

Affiche pour chaque marché : son nom chez AvaTrade, la taille d'un lot, la
plus petite position possible, l'écart de prix, le swap, et la différence
avec les prix Yahoo utilisés dans les backtests.

Usage: python brokers/check_demo.py
"""

import asyncio
import os
import sys
from pathlib import Path
from statistics import median

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def compare_closes(a: list[dict], b: list[dict]) -> dict:
    """Écarts entre deux séries sur leurs dates communes. Les VARIATIONS
    comptent plus que les niveaux (Yahoo suit souvent un contrat à terme)."""
    left = {x["timestamp"].date(): x["close"] for x in a}
    right = {x["timestamp"].date(): x["close"] for x in b}
    days = sorted(left.keys() & right.keys())
    if len(days) < 3:
        return {"jours": len(days), "ecart_niveau_pct": None, "ecart_variation_pct": None}
    level = [abs(left[d] / right[d] - 1) * 100 for d in days]
    moves = [abs(left[d] / left[p] - right[d] / right[p]) * 100 for p, d in zip(days, days[1:])]
    return {"jours": len(days), "ecart_niveau_pct": median(level), "ecart_variation_pct": median(moves)}


async def main() -> None:
    from dotenv import load_dotenv
    from backtesting.data_loader import fetch_history
    from brokers.avatrade_metaapi import AvaTradeMetaApiConnector
    from config.strategy import STRATEGY_SYMBOLS

    load_dotenv()
    broker = AvaTradeMetaApiConnector(*(os.environ[k] for k in ("METAAPI_TOKEN", "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER")))
    await broker.connect()
    try:
        print(f"Compte DÉMO connecté, capital {broker.account_equity():.2f}\n")
        for symbol in ["XAU/USD", "EUR/USD", *STRATEGY_SYMBOLS]:
            try:
                name = broker.broker_name(symbol)
            except ValueError as e:
                print(f"{symbol}: {e}\n")
                continue
            await broker._connection.subscribe_to_market_data(name)
            state = broker._connection.terminal_state
            spec, price = state.specification(name), state.price(name)
            spread = (price["ask"] - price["bid"]) / price["bid"] * 100
            smallest = spec["minVolume"] * spec["contractSize"]
            print(f"{symbol} = {name}")
            print(f"  1 lot = {spec['contractSize']:g} unités ; minimum {spec['minVolume']} lot "
                  f"= {smallest * price['bid']:.0f} {spec.get('profitCurrency', '')}")
            print(f"  écart {spread:.4f} % ; swap achat {spec.get('swapLong')} / vente {spec.get('swapShort')}")
            try:
                diff = compare_closes(await broker.daily_bars(symbol, 250), fetch_history(symbol, "1d", "1y"))
                print(f"  contre Yahoo: {diff}\n")
            except Exception as e:
                print(f"  comparaison Yahoo impossible: {e}\n")
    finally:
        await broker.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
