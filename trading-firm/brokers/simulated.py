"""
Brokers simulés (paper trading) — permettent de tester TOUT le pipeline
(analyse -> signal -> risk -> exécution -> portefeuille) sans connexion
réseau ni argent réel.

Une fois que tu es satisfait des résultats, tu remplaces ces classes par
de vrais connecteurs (ccxt.binance, oandapyV20, alpaca-py...) qui
respectent les mêmes interfaces (MarketDataClient / OrderBroker) — le
reste du système n'a AUCUN changement à faire.
"""

import asyncio
import random
import uuid
from datetime import datetime, timedelta, timezone


class SimulatedMarketDataClient:
    """Génère un flux de prix simulé façon marche aléatoire, pour tester
    les agents sans dépendre d'une vraie exchange."""

    def __init__(self, base_prices: dict[str, float], tick_interval: float = 1.0) -> None:
        self.prices = dict(base_prices)
        self.tick_interval = tick_interval

    async def daily_bars(self, symbol: str, count: int) -> list[dict]:
        """Historique journalier INVENTÉ (marche aléatoire) : sert à vérifier
        que le robot tourne, jamais à juger une stratégie."""
        rng = random.Random(symbol)
        price, bars = self.prices.get(symbol, 100.0), []
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        for i in range(count, 0, -1):
            o, price = price, max(0.01, price * (1 + rng.gauss(0, 0.01)))
            bars.append({"timestamp": today - timedelta(days=i), "open": o, "close": price,
                         "high": max(o, price) * 1.003, "low": min(o, price) * 0.997})
        return bars

    async def stream_prices(self, symbol: str):
        price = self.prices.get(symbol, 100.0)
        while True:
            await asyncio.sleep(self.tick_interval)
            change_pct = random.gauss(0, 0.0015)  # petite variation aléatoire
            price = max(0.01, price * (1 + change_pct))
            spread = price * 0.0005
            yield {
                "symbol": symbol,
                "price": price,
                "bid": price - spread / 2,
                "ask": price + spread / 2,
                "volume": random.uniform(10, 1000),
            }


class SimulatedNewsClient:
    """Ne déclenche aucun événement par défaut — utile comme point de
    départ neutre. Tu peux y brancher une vraie API plus tard."""

    async def get_upcoming_events(self, lookahead_minutes: int) -> list[dict]:
        return []

    async def stream_headlines(self):
        while True:
            await asyncio.sleep(3600)
            yield {"title": "placeholder", "sentiment": 0, "symbols": [], "timestamp": None}


class SimulatedBroker:
    """Simule l'exécution d'ordres avec un léger slippage aléatoire."""

    def __init__(self) -> None:
        self._positions: dict[str, dict] = {}

    async def place_order(self, symbol: str, side: str, size: float,
                           stop_loss: float, take_profit: float,
                           reference_price: float | None = None) -> dict:
        await asyncio.sleep(0.05)  # latence simulée
        ref = reference_price if reference_price is not None else (stop_loss + take_profit) / 2
        slippage = ref * random.uniform(-0.0003, 0.0003)
        order_id, fill_price = str(uuid.uuid4()), ref + slippage
        self._positions[order_id] = {
            "symbol": symbol, "side": side, "size": size, "order_id": order_id, "fill_price": fill_price,
            "stop_loss": stop_loss, "take_profit": take_profit,
        }
        return {"order_id": order_id, "fill_price": fill_price, "status": "filled"}

    async def close_position(self, symbol: str, order_id: str, reference_price: float | None = None) -> dict:
        if reference_price is None:
            return {"status": "rejected", "reason": "prix inconnu"}
        self._positions.pop(order_id, None)
        return {"status": "closed", "exit_price": reference_price * (1 + random.uniform(-0.0003, 0.0003))}

    async def open_positions(self) -> list[dict] | None:
        return list(self._positions.values())
