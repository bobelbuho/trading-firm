"""Le robot complet, agent par agent, avec un faux courtier."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from agents.daily_strategy_agent import DailyStrategyAgent, entry_deadline, market_is_open
from agents.execution_agent import ExecutionAgent
from agents.macro_agent import MacroAgent
from agents.portfolio_manager import PortfolioManager
from agents.risk_manager import RiskManager
from agents.supervisor import Supervisor
from config.economic_calendar import ECONOMIC_EVENTS, active_blackout_events, calendar_is_current
from config.settings import RiskConfig
from core.message_bus import MessageBus

UTC = timezone.utc
TUESDAY = datetime(2027, 1, 19, 1, tzinfo=UTC)


class Broker:
    def __init__(self):
        self.refuse_open = self.refuse_close = False
        self.live, self.closed_calls = {}, 0

    async def place_order(self, symbol, side, size, stop_loss, take_profit, reference_price=None):
        if self.refuse_open:
            return {"status": "rejected", "reason": "non"}
        self.live[symbol] = {"symbol": symbol, "side": side, "size": size, "order_id": symbol,
                             "fill_price": reference_price, "stop_loss": stop_loss, "take_profit": take_profit}
        return {"status": "filled", "order_id": symbol, "fill_price": reference_price}

    async def close_position(self, symbol, order_id, reference_price=None):
        self.closed_calls += 1
        if self.refuse_close:
            return {"status": "rejected", "reason": "non"}
        self.live.pop(symbol, None)
        return {"status": "closed", "exit_price": reference_price or 90.0}

    async def open_positions(self):
        return list(self.live.values())


class Firm:
    def __init__(self, now=TUESDAY):
        self.now, self.bus, self.broker = now, MessageBus(), Broker()
        self.risk = RiskManager(self.bus, RiskConfig(), 10_000, clock=lambda: self.now)
        self.execution = ExecutionAgent(self.bus, self.broker)
        self.portfolio = PortfolioManager(self.bus, 10_000)
        self.agents = [Supervisor(self.bus), self.portfolio, self.risk, self.execution]

    async def start(self):
        for a in self.agents:
            await a.start()

    async def send(self, topic, source="test", **payload):
        await self.bus.publish(topic, payload, source)

    async def enter(self, symbol="GBP/USD", side="buy", price=100.0, stop=None):
        await self.send("signal.new", symbol=symbol, side=side, price=price,
                        stop_loss=stop if stop is not None else (90.0 if side == "buy" else 110.0), take_profit=None)

    def topics(self):
        return [m.topic for m in self.bus.recent_history(limit=1000)]


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize("side,exit_price", [("buy", 120.0), ("sell", 80.0)])
def test_entree_puis_sortie_automatique(side, exit_price):
    async def go():
        f = Firm()
        await f.start()
        await f.enter(side=side)
        size = f.portfolio.positions["GBP/USD"]["size"]
        assert size == pytest.approx(5.0)                       # 50 $ de risque / 10 $ de stop
        await f.send("market.tick", symbol="GBP/USD", price=exit_price)
        await f.send("signal.exit", symbol="GBP/USD", reason="signal_inverse")
        assert f.portfolio.positions == {} and f.risk._open_positions == {} and f.broker.live == {}
        assert f.portfolio.closed_trades[0]["pnl"] == pytest.approx(100.0)
    run(go())


def test_ordre_refuse_ne_cree_pas_de_position():
    async def go():
        f = Firm()
        await f.start()
        f.broker.refuse_open = True
        await f.enter()
        assert "trade.filled" not in f.topics() and "trade.failed" in f.topics()
        assert f.portfolio.positions == {} and f.risk._open_positions == {}
    run(go())


def test_fermeture_refusee_puis_retentee():
    async def go():
        f = Firm()
        await f.start()
        await f.enter()
        f.broker.refuse_close = True
        await f.send("market.tick", symbol="GBP/USD", price=89.0)
        assert "GBP/USD" in f.portfolio.positions and "trade.closed" not in f.topics()
        f.broker.refuse_close = False
        await f.send("market.tick", symbol="GBP/USD", price=95.0)     # remonté au-dessus du stop : on sort quand même
        assert f.portfolio.positions == {}
    run(go())


def test_stop_touche_chez_le_courtier_est_detecte():
    async def go():
        f = Firm()
        await f.start()
        await f.enter()
        f.broker.live.clear()
        await f.execution.reconcile()
        assert "GBP/USD" in f.portfolio.positions       # une seule absence ne suffit pas
        await f.execution.reconcile()
        assert f.portfolio.positions == {} and f.risk._open_positions == {}
    run(go())


def test_reprise_apres_redemarrage():
    async def go():
        f = Firm()
        f.broker.live["GBP/USD"] = {"symbol": "GBP/USD", "side": "sell", "size": 3, "order_id": "x",
                                    "fill_price": 100, "stop_loss": 110, "take_profit": None}
        await f.start()
        await f.execution.adopt_positions()
        await f.enter()
        assert f.portfolio.positions["GBP/USD"]["side"] == "sell"      # pas de doublon
    run(go())


def test_pause_annonce_ouverte_puis_levee():
    async def go():
        f = Firm()
        macro = MacroAgent(f.bus)
        f.agents.append(macro)
        await f.start()
        await f.send("market.tick", symbol="GBP/USD", price=100.0)
        cpi = datetime(2027, 1, 13, 13, 30, tzinfo=UTC)
        await macro.check_calendar(cpi)
        await f.enter()
        assert f.portfolio.positions == {}
        await macro.check_calendar(cpi + timedelta(minutes=31))
        await f.enter()
        assert "GBP/USD" in f.portfolio.positions
    run(go())


def test_calendrier():
    assert len(ECONOMIC_EVENTS) == 7 + 12 + 12 + 8
    by_date = {(e["date"], e["nom"]): e["heure_utc"] for e in ECONOMIC_EVENTS}
    assert by_date[("2027-01-27", "Décision de taux Fed (FOMC)")] == "19:00"     # hiver
    assert by_date[("2027-07-28", "Décision de taux Fed (FOMC)")] == "18:00"     # été
    assert by_date[("2027-06-10", "Décision de taux BCE")] == "12:15"
    both = active_blackout_events(datetime(2027, 6, 10, 12, 30, tzinfo=UTC), 15, 15)
    assert {d for e in both for d in e["devises"]} == {"EUR", "USD"}
    assert calendar_is_current(TUESDAY) and not calendar_is_current(datetime(2028, 1, 1, tzinfo=UTC))


def test_calendrier_perime_bloque_les_entrees():
    async def go():
        f = Firm(now=datetime(2028, 1, 4, tzinfo=UTC))
        await f.start()
        await f.enter()
        assert f.portfolio.positions == {} and "order.rejected" in f.topics()
    run(go())


def test_perte_latente_declenche_l_arret_mais_pas_les_sorties():
    async def go():
        f = Firm()
        await f.start()
        await f.enter()
        f.risk._open_positions["GBP/USD"]["size"] = 50
        await f.send("market.tick", symbol="GBP/USD", price=93.0)     # -350 $ latents, stop pas touché
        await f.enter("AUD/USD")
        assert "AUD/USD" not in f.portfolio.positions
        await f.send("signal.exit", symbol="GBP/USD")
        assert f.portfolio.positions == {}
        f.now += timedelta(days=1)
        await f.enter("AUD/USD")
        assert "AUD/USD" in f.portfolio.positions                     # levé le lendemain
    run(go())


def test_panne_courtier_ne_se_leve_pas_toute_seule():
    async def go():
        f = Firm()
        await f.start()
        f.broker.refuse_open = True
        for _ in range(5):
            await f.enter()
        f.broker.refuse_open = False
        f.now += timedelta(days=1)
        await f.enter()
        assert f.portfolio.positions == {}
    run(go())


def test_plafond_par_groupe():
    async def go():
        f = Firm()
        await f.start()
        for s in ("GBP/USD", "AUD/USD", "NZD/USD"):
            await f.enter(s, price=100.0, stop=99.0)                  # chacune plafonnée à 15 %
        assert sorted(f.portfolio.positions) == ["AUD/USD", "GBP/USD"]
    run(go())


def test_stop_du_mauvais_cote_refuse():
    async def go():
        f = Firm()
        await f.start()
        await f.enter(side="buy", stop=105.0)
        assert f.portfolio.positions == {}
    run(go())


class Client:
    def __init__(self, bars):
        self.bars = bars

    async def daily_bars(self, symbol, count):
        return self.bars[-count:]


def trending_bars(last_day, direction):
    """Calme, puis agité, puis retournement : produit un croisement."""
    import random
    from core.trend_vol_logic import decide
    rng = random.Random(3)
    price, bars = 100.0, []
    for i in range(700):
        drift = 0 if i < 320 else (-0.004 if i % 160 < 80 else 0.004) * direction
        o, price = price, price * (1 + drift + rng.gauss(0, 0.002 if i < 320 else 0.012))
        bars.append({"open": o, "close": price, "high": max(o, price) * 1.002, "low": min(o, price) * 0.998})
    wanted = "buy" if direction > 0 else "sell"
    for end in range(330, 700):
        entry = decide(bars[:end], None)["entry"]
        if entry and entry["side"] == wanted:
            bars = bars[:end]
            break
    else:
        raise AssertionError("pas de signal")
    for i, b in enumerate(reversed(bars)):
        b["timestamp"] = last_day - timedelta(days=i)
    return bars


@pytest.mark.parametrize("direction,side", [(1, "buy"), (-1, "sell")])
def test_signal_journalier_jusqu_a_la_position(direction, side):
    async def go():
        f = Firm()
        agent = DailyStrategyAgent(f.bus, Client(trending_bars(datetime(2027, 1, 18, tzinfo=UTC), direction)),
                                   ["GBP/USD"], orders_allowed=True, clock=lambda: f.now)
        f.agents.append(agent)
        await f.start()
        await f.send("news.blackout", key="USD", reason="test", source="macro")
        await agent.check("GBP/USD")
        assert f.portfolio.positions == {}                    # refusé pendant l'annonce
        await f.send("news.blackout_end", key="USD", source="macro")
        await agent.check("GBP/USD")
        assert f.portfolio.positions["GBP/USD"]["side"] == side       # reproposé ensuite
        await agent.check("GBP/USD")
        assert f.topics().count("trade.filled") == 1
    run(go())


def test_strategie_non_validee_observe_seulement():
    async def go():
        f = Firm()
        agent = DailyStrategyAgent(f.bus, Client(trending_bars(datetime(2027, 1, 18, tzinfo=UTC), 1)),
                                   ["GBP/USD"], orders_allowed=False, clock=lambda: f.now)
        f.agents.append(agent)
        await f.start()
        await agent.check("GBP/USD")
        assert "signal.observed" in f.topics() and "signal.new" not in f.topics()
    run(go())


def test_week_end():
    assert not market_is_open(datetime(2027, 1, 16, 12, tzinfo=UTC))
    assert market_is_open(datetime(2027, 1, 18, 1, tzinfo=UTC))
    assert entry_deadline(datetime(2027, 1, 15, tzinfo=UTC)) == datetime(2027, 1, 18, 6, tzinfo=UTC)
    assert entry_deadline(datetime(2027, 1, 18, tzinfo=UTC)) == datetime(2027, 1, 19, 6, tzinfo=UTC)
