"""
Rejoue des bougies journalières à travers le VRAI robot (signal, risque,
exécution, portefeuille) avec un faux courtier, pour vérifier qu'il prend les
mêmes décisions que le backtest, même quand le courtier tombe en panne.
Usage: python -m research.rejouer_robot   (données du labo nécessaires)
"""

import asyncio
import logging
import random
from datetime import datetime, time, timedelta, timezone

from agents.daily_strategy_agent import DailyStrategyAgent, market_is_open
from agents.execution_agent import ExecutionAgent
from agents.portfolio_manager import PortfolioManager
from agents.risk_manager import RiskManager
from agents.supervisor import Supervisor
from config.settings import RiskConfig
from core.dip_logic import DipParams, decide
from core.message_bus import MessageBus

# Règle rejetée, gardée ici seulement pour vérifier la mécanique du robot.
STRATEGY_ID, PARAMS = "trois_baisses_v1", DipParams()
SYMBOL = "SP500/USD"


class HistoricalBroker:
    """Exécute au dernier prix connu. `panne` = probabilité de refus."""

    def __init__(self, panne: float = 0.0, seed: int = 1) -> None:
        self.rng, self.panne, self.live, self.n = random.Random(seed), panne, {}, 0
        self.refus_ouverture = self.refus_fermeture = 0

    async def place_order(self, symbol, side, size, stop_loss, take_profit, reference_price=None):
        if self.rng.random() < self.panne:
            self.refus_ouverture += 1
            return {"status": "rejected", "reason": "panne simulée", "benign": True}
        assert stop_loss is not None and symbol not in {p["symbol"] for p in self.live.values()}
        self.n += 1
        self.live[str(self.n)] = {"symbol": symbol, "side": side, "size": size, "order_id": str(self.n),
                                  "fill_price": reference_price, "stop_loss": stop_loss, "take_profit": take_profit}
        return {"status": "filled", "order_id": str(self.n), "fill_price": reference_price}

    async def close_position(self, symbol, order_id, reference_price=None):
        if self.rng.random() < self.panne:
            self.refus_fermeture += 1
            return {"status": "rejected", "reason": "panne simulée"}
        self.live.pop(order_id, None)
        return {"status": "closed", "exit_price": reference_price}

    async def open_positions(self):
        return list(self.live.values())


class HistoricalClient:
    def __init__(self, bars):
        self.bars, self.known = bars, 0

    async def daily_bars(self, symbol, count):
        return self.bars[max(0, self.known - count):self.known]


def next_open(day: datetime) -> datetime:
    now = datetime.combine(day.date(), time(1), timezone.utc) + timedelta(days=1)
    while not market_is_open(now):
        now += timedelta(days=1)
    return now


async def replay(bars: list[dict], panne: float = 0.0, redemarrage: int = 0, seed: int = 1) -> dict:
    """`redemarrage` = le robot est éteint puis relancé tous les N jours."""
    broker, client, clock = HistoricalBroker(panne, seed), HistoricalClient(bars), {"now": bars[0]["timestamp"]}
    trades, entries = [], []

    async def start():
        bus, now = MessageBus(), lambda: clock["now"]
        execution = ExecutionAgent(bus, broker)
        agent = DailyStrategyAgent(bus, client, [SYMBOL], True, params=PARAMS, decide=decide, name=STRATEGY_ID, clock=now)
        portfolio = PortfolioManager(bus, 10_000)
        for a in (Supervisor(bus), portfolio, RiskManager(bus, RiskConfig(), 10_000, clock=now), execution, agent):
            await a.start()

        async def closed(m):
            trades.append({**m.payload, "jour": bars[client.known - 1]["timestamp"]})

        async def filled(m):
            if not m.payload.get("adopted"):
                entries.append(bars[client.known - 1]["timestamp"])

        bus.subscribe("trade.closed", closed)
        bus.subscribe("trade.filled", filled)
        await execution.adopt_positions()
        return bus, agent, portfolio

    bus, agent, portfolio = await start()
    for i in range(PARAMS.bars_needed, len(bars)):
        client.known, clock["now"] = i + 1, next_open(bars[i]["timestamp"])
        if redemarrage and i % redemarrage == 0:
            bus, agent, portfolio = await start()
        await bus.publish("market.tick", {"symbol": SYMBOL, "price": bars[i]["close"]}, "replay")
        await agent.check(SYMBOL)
        assert len(broker.live) == len(portfolio.positions), "robot et courtier ne sont plus d'accord"
    return {"entrees": entries, "trades": trades, "broker": broker, "ouvertes": len(broker.live)}


def main() -> None:
    from research.labo.donnees import actions_us_journalier
    from research.labo.strategies import h8_position

    logging.disable(logging.CRITICAL)
    d = actions_us_journalier()["1990":]
    bars = [{"timestamp": t.to_pydatetime().replace(tzinfo=timezone.utc), "open": p, "close": p, "high": p * 1.004, "low": p * 0.996}
            for t, p in d["prix"].items()]
    pos = h8_position(d["prix"])
    labo = [t.date() for t in pos.index[(pos == 1) & (pos.shift() == 0)] if t >= pos.index[PARAMS.bars_needed]]
    for label, kw in (("sans panne", {}), ("redémarré tous les 2 jours", {"redemarrage": 2}),
                      ("30 % de pannes du courtier", {"panne": 0.3}), ("pannes et redémarrages", {"panne": 0.3, "redemarrage": 3})):
        r = asyncio.run(replay(bars, **kw))
        robot = [t.date() for t in r["entrees"]]
        print(f"{label:30s} entrées robot {len(robot)}, labo {len(labo)}, communes {len(set(robot) & set(labo))}, "
              f"sorties {len(r['trades'])}, encore ouvertes {r['ouvertes']}, refus {r['broker'].refus_ouverture}+{r['broker'].refus_fermeture}")


if __name__ == "__main__":
    main()
