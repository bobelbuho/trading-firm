"""
PortfolioManager — la vue d'ensemble : positions, gains et pertes.

Il DEMANDE une fermeture (stop, objectif ou signal de sortie) mais n'enregistre
le résultat que lorsque l'ExecutionAgent confirme que la position est
vraiment fermée. Si la fermeture échoue, il la redemande au prix suivant.
"""

from core.base_agent import BaseAgent
from core.message_bus import Message, MessageBus


class PortfolioManager(BaseAgent):
    def __init__(self, bus: MessageBus, starting_capital: float) -> None:
        super().__init__(name="PortfolioManager", bus=bus)
        self.starting_capital = starting_capital
        self.cash = starting_capital
        self.positions: dict[str, dict] = {}
        self.closed_trades: list[dict] = []
        self._last_prices: dict[str, float] = {}
        self._wanted_exits: dict[str, str] = {}    # symbol -> motif, gardé tant que non confirmé

    async def setup(self) -> None:
        self.bus.subscribe("trade.filled", self._on_trade_filled)
        self.bus.subscribe("market.tick", self._on_tick)
        self.bus.subscribe("signal.exit", self._on_exit_signal)
        self.bus.subscribe("position.closed", self._on_position_closed)

    async def _on_trade_filled(self, msg: Message) -> None:
        p = msg.payload
        self._wanted_exits.pop(p["symbol"], None)
        self.positions[p["symbol"]] = {
            "side": p["side"], "size": p["size"], "entry_price": p["fill_price"],
            "stop_loss": p["stop_loss"], "take_profit": p["take_profit"],
            "quote_rate": p.get("quote_rate", 1.0),
        }
        await self._publish_snapshot()

    async def _on_exit_signal(self, msg: Message) -> None:
        symbol = msg.payload["symbol"]
        if symbol in self.positions:
            self._wanted_exits[symbol] = msg.payload.get("reason", "signal_sortie")
            await self._request_close(symbol)

    async def _on_tick(self, msg: Message) -> None:
        symbol, price = msg.payload["symbol"], msg.payload["price"]
        self._last_prices[symbol] = price
        position = self.positions.get(symbol)
        if not position:
            return

        buy = position["side"] == "buy"
        stop, target = position["stop_loss"], position["take_profit"]
        if stop is not None and (price <= stop if buy else price >= stop):
            self._wanted_exits[symbol] = "stop_loss"
        elif target is not None and (price >= target if buy else price <= target):
            self._wanted_exits.setdefault(symbol, "take_profit")

        if symbol in self._wanted_exits:
            await self._request_close(symbol)

    async def _request_close(self, symbol: str) -> None:
        await self.emit("position.close_request", {
            "symbol": symbol, "reason": self._wanted_exits[symbol], "price": self._last_prices.get(symbol),
        })

    async def _on_position_closed(self, msg: Message) -> None:
        p = msg.payload
        position = self.positions.pop(p["symbol"], None)
        self._wanted_exits.pop(p["symbol"], None)
        if not position:
            return

        pnl = p.get("pnl")
        if pnl is None:
            pnl = self._pnl(position, p["exit_price"])
        self.cash += pnl
        record = {
            "symbol": p["symbol"], "side": position["side"], "size": position["size"],
            "entry_price": position["entry_price"], "exit_price": p["exit_price"],
            "pnl": pnl, "reason": p["reason"],
        }
        self.closed_trades.append(record)
        await self.emit("trade.closed", record)
        await self._publish_snapshot()

    @staticmethod
    def _pnl(position: dict, price: float) -> float:
        direction = 1 if position["side"] == "buy" else -1
        return direction * (price - position["entry_price"]) * position["size"] * position["quote_rate"]

    async def _publish_snapshot(self) -> None:
        unrealized = sum(
            self._pnl(p, self._last_prices.get(s, p["entry_price"])) for s, p in self.positions.items())
        await self.emit("portfolio.snapshot", {
            "cash": self.cash, "equity": self.cash + unrealized,
            "open_positions": len(self.positions), "positions": dict(self.positions),
            "total_closed_trades": len(self.closed_trades),
            "realized_pnl": self.cash - self.starting_capital,
        })
