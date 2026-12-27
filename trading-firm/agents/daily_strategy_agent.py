"""
DailyStrategyAgent — transforme une règle journalière (fonction `decide`) en
entrées et sorties automatiques, à l'achat comme à la vente.

VERROU : si `orders_allowed` est False (stratégie pas encore VALIDÉE), les
signaux d'entrée sont seulement notés ("signal.observed"). Aucun ordre ne
part. Les sorties restent toujours actives.
"""

import asyncio
from datetime import datetime, timedelta, timezone

from core.base_agent import BaseAgent
from core.message_bus import Message, MessageBus
from core.trend_vol_logic import TrendVolParams, decide

MAX_ENTRY_DELAY = timedelta(hours=6)


def market_is_open(now: datetime) -> bool:
    """Forex, métaux et indices : fermés du vendredi soir au dimanche soir.
    Bornes volontairement larges (UTC)."""
    day, hour = now.weekday(), now.hour
    return not ((day == 4 and hour >= 21) or day == 5 or (day == 6 and hour < 23))


def entry_deadline(bar_start: datetime) -> datetime:
    """Au-delà, le prix a trop bougé par rapport au signal : on laisse passer.
    Un signal du vendredi s'exécute à la réouverture."""
    close = bar_start + timedelta(days=1)
    if bar_start.weekday() == 4:
        close += timedelta(days=2)
    return close + MAX_ENTRY_DELAY


class DailyStrategyAgent(BaseAgent):
    def __init__(self, bus: MessageBus, client, symbols: list[str], orders_allowed: bool,
                 params=TrendVolParams(), decide=decide, name: str = "trend_vol", poll_seconds: float = 300.0, clock=None) -> None:
        super().__init__(name="DailyStrategyAgent", bus=bus)
        self.client = client
        self.symbols = symbols
        self.orders_allowed = orders_allowed
        self.params = params
        self.decide = decide
        self.strategy_name = name
        self.poll_seconds = poll_seconds
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._sides: dict[str, str] = {}
        self._pending: dict[str, dict] = {}
        self._last_prices: dict[str, float] = {}
        self._done: dict[str, datetime] = {}     # dernière bougie déjà traitée

    async def setup(self) -> None:
        self.bus.subscribe("trade.filled", self._on_filled)
        self.bus.subscribe("trade.closed", self._on_closed)
        self.bus.subscribe("trade.failed", self._on_failed)
        self.bus.subscribe("market.tick", self._on_tick)

    async def _on_filled(self, msg: Message) -> None:
        self._sides[msg.payload["symbol"]] = msg.payload["side"]
        self._pending.pop(msg.payload["symbol"], None)

    async def _on_closed(self, msg: Message) -> None:
        self._sides.pop(msg.payload["symbol"], None)

    async def _on_failed(self, msg: Message) -> None:
        self._pending.pop(msg.payload["symbol"], None)   # ne pas insister si le courtier a dit non

    async def _on_tick(self, msg: Message) -> None:
        self._last_prices[msg.payload["symbol"]] = msg.payload["price"]

    async def run(self) -> None:
        while True:
            for symbol in self.symbols:
                try:
                    await self.check(symbol)
                except Exception as e:
                    self.logger.error(f"{symbol}: analyse impossible ({e})")
            await asyncio.sleep(self.poll_seconds)

    async def check(self, symbol: str) -> None:
        now = self._clock()
        if not market_is_open(now):
            return
        bars = await self.client.daily_bars(symbol, self.params.bars_needed)
        if bars and self._done.get(symbol) != bars[-1]["timestamp"]:
            self._done[symbol] = bars[-1]["timestamp"]
            self._pending.pop(symbol, None)
            decision = self.decide(bars, self._sides.get(symbol), self.params)
            if decision["exit"]:
                await self.emit("signal.exit", {"symbol": symbol, "reason": "signal_inverse"})
            if decision["entry"]:
                self._pending[symbol] = {"entry": decision["entry"], "deadline": entry_deadline(bars[-1]["timestamp"])}
        await self._offer_entry(symbol, now)

    async def _offer_entry(self, symbol: str, now: datetime) -> None:
        """Un signal refusé pour une raison passagère (annonce économique,
        marché en stress) est reproposé jusqu'à son heure limite."""
        pending = self._pending.get(symbol)
        if pending is None:
            return
        if now > pending["deadline"]:
            self.logger.info(f"{symbol}: signal trop ancien, abandonné")
            del self._pending[symbol]
            return
        entry = pending["entry"]
        price = self._last_prices.get(symbol, entry["price"])
        distance = entry["stop_distance"]
        payload = {
            **entry, "symbol": symbol, "strategy": self.strategy_name, "price": price,
            "stop_loss": price - distance if entry["side"] == "buy" else price + distance,
        }
        if self.orders_allowed:
            await self.emit("signal.new", payload)
        else:
            del self._pending[symbol]
            await self.emit("signal.observed", payload)
