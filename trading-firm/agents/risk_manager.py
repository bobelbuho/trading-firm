"""
RiskManager — le gardien de la firme. AUCUN trade ne passe sans son accord.

Rôle: recevoir les signaux d'entrée, les confronter aux règles de risque
(taille, exposition, perte journalière, annonces économiques), et soit
approuver avec une taille calculée, soit rejeter. Il ne bloque JAMAIS une
sortie : fermer une position réduit toujours le risque.
"""

from datetime import datetime, timezone

from config.economic_calendar import calendar_is_current
from config.settings import RiskConfig
from core.base_agent import BaseAgent
from core.blackout import BlackoutTracker
from core.correlation import group_exposure_pct
from core.message_bus import Message, MessageBus
from core.risk_logic import compute_position_size, compute_position_size_from_stop, compute_stops

DAILY_LOSS = "perte_journaliere"


class RiskManager(BaseAgent):
    def __init__(self, bus: MessageBus, config: RiskConfig, starting_capital: float, clock=None) -> None:
        super().__init__(name="RiskManager", bus=bus)
        self.config = config
        self.capital = starting_capital
        self.equity = starting_capital
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        self._open_positions: dict[str, dict] = {}   # symbol -> {side, size, entry_price, quote_rate}
        self._last_prices: dict[str, float] = {}
        self._daily_pnl = 0.0
        self._daily_pnl_reset_date = self._clock().date()
        self._blackouts = BlackoutTracker()
        self._kill_sources: set[str] = set()
        self._macro_regime = "calme"

    @property
    def _kill_switch_active(self) -> bool:
        return bool(self._kill_sources)

    async def setup(self) -> None:
        self.bus.subscribe("signal.new", self._on_signal)
        self.bus.subscribe("market.tick", self._on_tick)
        self.bus.subscribe("trade.filled", self._on_trade_filled)
        self.bus.subscribe("trade.failed", self._on_trade_failed)
        self.bus.subscribe("trade.closed", self._on_trade_closed)
        self.bus.subscribe("news.blackout", self._on_blackout)
        self.bus.subscribe("news.blackout_end", self._on_blackout_end)
        self.bus.subscribe("macro.state", self._on_macro_state)
        self.bus.subscribe("firm.kill_switch", self._on_kill_switch)

    async def _on_blackout(self, msg: Message) -> None:
        self._blackouts.add(msg.payload["key"], msg.source)

    async def _on_blackout_end(self, msg: Message) -> None:
        self._blackouts.remove(msg.payload["key"], msg.source)

    async def _on_kill_switch(self, msg: Message) -> None:
        self._kill_sources.add(msg.payload.get("source", "inconnu"))

    async def _on_macro_state(self, msg: Message) -> None:
        new_regime = msg.payload["regime"]
        if new_regime != self._macro_regime:
            self.logger.info(f"Changement de régime macro: '{self._macro_regime}' -> '{new_regime}'")
        self._macro_regime = new_regime

    async def _on_tick(self, msg: Message) -> None:
        symbol = msg.payload["symbol"]
        self._last_prices[symbol] = msg.payload["price"]
        if symbol in self._open_positions:
            await self._maybe_reset_daily_pnl()
            await self._check_daily_loss()

    async def _on_signal(self, msg: Message) -> None:
        await self._maybe_reset_daily_pnl()
        signal = msg.payload
        symbol, side = signal["symbol"], signal["side"]

        rejection_reason = self._validate(symbol, side)
        if rejection_reason:
            await self._reject(signal, rejection_reason)
            return

        if signal.get("stop_loss") is not None:
            # La stratégie fournit un stop exact : on dimensionne dessus.
            stop_loss, take_profit = signal["stop_loss"], signal.get("take_profit")
            wrong_side = stop_loss >= signal["price"] if side == "buy" else stop_loss <= signal["price"]
            if wrong_side:
                await self._reject(signal, f"Stop du mauvais côté du prix ({stop_loss})")
                return
            size = compute_position_size_from_stop(
                signal["price"], abs(signal["price"] - stop_loss), self.capital, self.config)
        else:
            size = compute_position_size(signal, self.capital, self.config)
            stop_loss, take_profit = compute_stops(signal, side, self.config)

        size = self._apply_macro_risk_reduction(size)
        if size <= 0:
            await self._reject(signal, "Taille de position nulle")
            return

        # Réservation AVANT l'envoi : deux signaux rapprochés ne peuvent pas
        # ouvrir deux fois la même position.
        self._open_positions[symbol] = {
            "side": side, "size": size, "entry_price": signal["price"], "quote_rate": 1.0,
        }
        await self.emit("order.approved", {
            **signal, "size": size, "stop_loss": stop_loss, "take_profit": take_profit,
            "risk_amount": self.capital * (self.config.max_risk_per_trade_pct / 100),
        })

    def _validate(self, symbol: str, side: str) -> str | None:
        if self._kill_sources:
            return f"Arrêt d'urgence actif: {', '.join(sorted(self._kill_sources))}"

        if not calendar_is_current(self._clock()):
            return "Calendrier économique périmé — à compléter dans config/economic_calendar.py"

        if self._blackouts.covers(symbol):
            return f"Symbole {symbol} en blackout news"

        if self._macro_regime == "stress" and self.config.halt_on_stress_regime:
            return "Régime macro en stress — nouvelles positions suspendues (halt_on_stress_regime)"

        if len(self._open_positions) >= self.config.max_concurrent_positions:
            return "Nombre max de positions concurrentes atteint"

        if symbol in self._open_positions:
            return f"Position déjà ouverte sur {symbol}"

        # Le plafond par actif (max_exposure_per_symbol_pct) est appliqué dans
        # le calcul de la taille ; ici, le plafond par groupe corrélé.
        exposure = group_exposure_pct(symbol, self._open_positions, self.capital)
        if exposure >= self.config.max_correlated_exposure_pct:
            return f"Exposition max sur le groupe de {symbol} déjà atteinte ({exposure:.1f}%)"

        return None

    def _apply_macro_risk_reduction(self, size: float) -> float:
        """Le régime macro ne rend JAMAIS la taille plus grande."""
        if self._macro_regime == "stress":
            factor = self.config.stress_regime_size_factor
        elif self._macro_regime == "prudence":
            factor = self.config.prudence_regime_size_factor
        else:
            factor = 1.0
        return round(size * factor, 6)

    async def _on_trade_filled(self, msg: Message) -> None:
        p = msg.payload
        self._open_positions[p["symbol"]] = {
            "side": p["side"], "size": p["size"], "entry_price": p["fill_price"],
            "quote_rate": p.get("quote_rate", 1.0),
        }

    async def _on_trade_failed(self, msg: Message) -> None:
        self._open_positions.pop(msg.payload["symbol"], None)

    async def _on_trade_closed(self, msg: Message) -> None:
        pnl = msg.payload.get("pnl", 0.0)
        await self._maybe_reset_daily_pnl()
        self._daily_pnl += pnl
        self.equity += pnl
        self._open_positions.pop(msg.payload["symbol"], None)
        await self._check_daily_loss()

    def _unrealized(self) -> float:
        total = 0.0
        for symbol, p in self._open_positions.items():
            price = self._last_prices.get(symbol, p["entry_price"])
            direction = 1 if p["side"] == "buy" else -1
            total += direction * (price - p["entry_price"]) * p["size"] * p["quote_rate"]
        return total

    async def _check_daily_loss(self) -> None:
        """Compte aussi les pertes latentes : attendre la fermeture pour
        réagir serait trop tard."""
        if DAILY_LOSS in self._kill_sources:
            return
        loss_pct = -(self._daily_pnl + min(self._unrealized(), 0.0)) / self.capital * 100
        if loss_pct >= self.config.max_daily_loss_pct:
            self._kill_sources.add(DAILY_LOSS)
            await self.emit("firm.kill_switch", {
                "source": DAILY_LOSS,
                "reason": f"Perte de {loss_pct:.1f}% atteinte (limite: {self.config.max_daily_loss_pct}%)",
                "daily_pnl": self._daily_pnl,
            })

    async def _maybe_reset_daily_pnl(self) -> None:
        today = self._clock().date()
        if today == self._daily_pnl_reset_date:
            return
        self._daily_pnl = 0.0
        self._daily_pnl_reset_date = today
        if DAILY_LOSS in self._kill_sources:
            # Seul l'arrêt « perte journalière » se lève tout seul. Un arrêt
            # pour panne du courtier exige un redémarrage par un humain.
            self._kill_sources.discard(DAILY_LOSS)
            await self.emit("firm.kill_switch_reset", {"source": DAILY_LOSS})

    async def _reject(self, signal: dict, reason: str) -> None:
        self.logger.info(f"Signal rejeté ({signal['symbol']} {signal['side']}): {reason}")
        await self.emit("order.rejected", {**signal, "reason": reason})
