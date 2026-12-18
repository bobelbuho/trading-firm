"""
ExecutionAgent — envoie les ordres au courtier et rapporte ce qui s'est
VRAIMENT passé.

- "order.approved"         -> ouverture -> "trade.filled" ou "trade.failed"
- "position.close_request" -> fermeture -> "position.closed" ou "position.close_failed"
- surveillance : une position fermée par le courtier (stop touché) est
  détectée et signalée ; au démarrage, les positions déjà ouvertes par le
  robot sont reprises.

Un arrêt d'urgence bloque les ouvertures, jamais les fermetures.
"""

import asyncio
from typing import Protocol

from core.base_agent import BaseAgent
from core.message_bus import Message, MessageBus


class OrderBroker(Protocol):
    async def place_order(self, symbol: str, side: str, size: float, stop_loss: float | None,
                          take_profit: float | None, reference_price: float | None = None) -> dict:
        """{status: "filled"|"rejected", order_id, fill_price, size (unités), quote_rate, reason?, benign?}"""
        ...

    async def close_position(self, symbol: str, order_id: str, reference_price: float | None = None) -> dict:
        """{status: "closed"|"rejected", exit_price, pnl (facultatif, devise du compte), reason?}"""
        ...

    async def open_positions(self) -> list[dict] | None:
        """Positions du robot chez le courtier ; None si l'état est incertain (connexion coupée)."""
        ...


class ExecutionAgent(BaseAgent):
    MISSES_BEFORE_CLOSED = 2

    def __init__(self, bus: MessageBus, broker: OrderBroker, mode: str = "paper",
                 reconcile_interval_seconds: float = 30.0) -> None:
        super().__init__(name="ExecutionAgent", bus=bus)
        self.broker = broker
        self.mode = mode
        self.reconcile_interval_seconds = reconcile_interval_seconds
        self._kill_sources: set[str] = set()
        self._open: dict[str, str] = {}      # symbol -> order_id
        self._misses: dict[str, int] = {}
        self._closing: set[str] = set()

    async def setup(self) -> None:
        self.bus.subscribe("order.approved", self._on_order_approved)
        self.bus.subscribe("position.close_request", self._on_close_request)
        self.bus.subscribe("firm.kill_switch", self._on_kill_switch)
        self.bus.subscribe("firm.kill_switch_reset", self._on_kill_switch_reset)

    async def run(self) -> None:
        while True:
            await asyncio.sleep(self.reconcile_interval_seconds)
            try:
                await self.reconcile()
            except Exception as e:
                self.logger.error(f"Surveillance des positions impossible: {e}")

    async def _on_kill_switch(self, msg: Message) -> None:
        self._kill_sources.add(msg.payload.get("source", "inconnu"))
        self.logger.critical(f"KILL-SWITCH ACTIVÉ: {msg.payload['reason']} — plus aucune ouverture.")

    async def _on_kill_switch_reset(self, msg: Message) -> None:
        self._kill_sources.discard(msg.payload["source"])

    async def _on_order_approved(self, msg: Message) -> None:
        p = msg.payload
        if self._kill_sources:
            await self._fail(p, "Ordre ignoré: arrêt d'urgence actif", benign=True)
            return
        try:
            result = await self.broker.place_order(
                symbol=p["symbol"], side=p["side"], size=p["size"],
                stop_loss=p["stop_loss"], take_profit=p["take_profit"], reference_price=p.get("price"),
            )
        except Exception as e:
            await self._fail(p, str(e))
            return

        if result.get("status") != "filled":
            await self._fail(p, result.get("reason") or "Ordre refusé par le courtier", benign=result.get("benign", False))
            return

        self._open[p["symbol"]] = result["order_id"]
        await self.emit("trade.filled", {
            **p, "order_id": result["order_id"], "fill_price": result["fill_price"],
            "size": result.get("size", p["size"]), "quote_rate": result.get("quote_rate", 1.0), "mode": self.mode,
        })

    async def _fail(self, p: dict, error: str, benign: bool = False) -> None:
        self.logger.error(f"Pas d'ouverture sur {p['symbol']}: {error}")
        await self.emit("trade.failed", {**p, "error": error, "benign": benign})

    async def _on_close_request(self, msg: Message) -> None:
        p = msg.payload
        symbol = p["symbol"]
        order_id = self._open.get(symbol)
        if order_id is None or symbol in self._closing:
            return
        self._closing.add(symbol)
        try:
            try:
                result = await self.broker.close_position(symbol, order_id, reference_price=p.get("price"))
            except Exception as e:
                result = {"status": "rejected", "reason": str(e)}
            if result.get("status") != "closed":
                await self.emit("position.close_failed", {
                    "symbol": symbol, "error": result.get("reason") or "Fermeture refusée"})
                return
            await self._announce_closed(symbol, result, p.get("reason", "sortie"))
        finally:
            self._closing.discard(symbol)

    async def _announce_closed(self, symbol: str, result: dict, reason: str) -> None:
        self._open.pop(symbol, None)
        self._misses.pop(symbol, None)
        await self.emit("position.closed", {
            "symbol": symbol, "exit_price": result["exit_price"], "pnl": result.get("pnl"),
            "reason": result.get("close_reason") or reason,
        })

    async def adopt_positions(self) -> None:
        """À appeler au démarrage : reprend les positions que le robot avait
        laissées ouvertes."""
        positions = await self.broker.open_positions()
        if positions is None:
            raise RuntimeError("État des positions inconnu au démarrage — connexion au courtier incomplète.")
        for p in positions:
            self._open[p["symbol"]] = p["order_id"]
            await self.emit("trade.filled", {**p, "mode": self.mode, "adopted": True})

    async def reconcile(self) -> None:
        positions = await self.broker.open_positions()
        if positions is None:
            return
        live_ids = {p["order_id"] for p in positions}
        for symbol, order_id in list(self._open.items()):
            if symbol in self._closing or order_id in live_ids:
                self._misses.pop(symbol, None)
                continue
            # Deux absences de suite : évite de croire fermée une position
            # qui n'était qu'en cours de synchronisation.
            self._misses[symbol] = self._misses.get(symbol, 0) + 1
            if self._misses[symbol] < self.MISSES_BEFORE_CLOSED:
                continue
            result = await self.broker.close_position(symbol, order_id)
            if result.get("status") == "closed":
                await self._announce_closed(symbol, result, "fermée_par_le_courtier")
