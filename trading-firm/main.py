"""
main.py — point d'entrée de la firme de trading.

Assemble tous les agents ("employés"), les connecte au bus de messages
commun, et les lance en parallèle. Démarre en mode PAPER par défaut
avec le broker simulé — voir README.md pour brancher un vrai broker.
"""

import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import asyncio
import logging
import os

from dotenv import load_dotenv

from core.message_bus import MessageBus
from agents.macro_agent import MacroAgent
from agents.market_data_agent import MarketDataAgent
from agents.news_agent import NewsAgent
from agents.daily_strategy_agent import DailyStrategyAgent
from agents.journal_agent import JournalAgent
from agents.risk_manager import RiskManager
from agents.execution_agent import ExecutionAgent
from agents.portfolio_manager import PortfolioManager
from agents.supervisor import Supervisor
from agents.validation_agent import ValidationAgent
from brokers.simulated import SimulatedMarketDataClient, SimulatedNewsClient, SimulatedBroker
from config.settings import FirmConfig
from config.strategy import DECIDE, PARAMS, STRATEGY_ID, STRATEGY_SYMBOLS, strategy_is_validated

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
)


async def build_connectors(all_symbols: list[str]):
    """Retourne (market_client, news_client, broker) selon BROKER_MODE."""
    broker_mode = os.getenv("BROKER_MODE", "paper")

    if broker_mode == "avatrade":
        from brokers.avatrade_metaapi import AvaTradeMetaApiConnector

        required = ["METAAPI_TOKEN", "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER"]
        missing = [v for v in required if not os.getenv(v)]
        if missing:
            raise RuntimeError(
                f"BROKER_MODE=avatrade mais variables manquantes dans .env: {missing}"
            )

        connector = AvaTradeMetaApiConnector(
            token=os.environ["METAAPI_TOKEN"],
            login=os.environ["MT5_LOGIN"],
            password=os.environ["MT5_PASSWORD"],
            server=os.environ["MT5_SERVER"],
        )
        await connector.connect()
        # Le même objet sert de market_client ET de broker (voir avatrade_metaapi.py)
        return connector, SimulatedNewsClient(), connector

    # Mode par défaut: tout simulé, aucune clé requise
    market_client = SimulatedMarketDataClient(base_prices={s: 100.0 for s in all_symbols})
    return market_client, SimulatedNewsClient(), SimulatedBroker()


async def main() -> None:
    if STRATEGY_ID is None:
        logging.warning("Aucune stratégie en vie : le robot ne démarre pas et ne contacte pas le courtier.")
        return

    config = FirmConfig.default()
    logging.info(f"Démarrage de la firme en mode: {config.mode.upper()}")

    all_symbols = list(STRATEGY_SYMBOLS)
    bus = MessageBus()

    market_client, news_client, broker = await build_connectors(all_symbols)

    simulated = isinstance(broker, SimulatedBroker)
    capital = config.starting_capital
    if not simulated:
        # Un marché inconnu du courtier est retiré, les autres continuent.
        available = []
        for symbol in all_symbols:
            try:
                logging.info(f"{symbol} -> {broker.broker_name(symbol)}")
                available.append(symbol)
            except ValueError as e:
                logging.error(str(e))
        all_symbols = available
        capital = broker.account_equity()

    orders_allowed = simulated or strategy_is_validated()
    if not orders_allowed:
        logging.warning(
            f"MODE OBSERVATION: la stratégie '{STRATEGY_ID}' n'est pas VALIDÉE — "
            "les signaux sont notés dans journal/, aucun ordre ne part."
        )

    # --- L'équipe ---
    market_data_agent = MarketDataAgent(bus, market_client, all_symbols)
    news_agent = NewsAgent(
        bus, news_client,
        blackout_before=config.risk.news_blackout_minutes_before,
        blackout_after=config.risk.news_blackout_minutes_after,
    )
    strategy_agent = DailyStrategyAgent(
        bus, market_client, all_symbols, orders_allowed, params=PARAMS, decide=DECIDE, name=STRATEGY_ID)
    risk_manager = RiskManager(bus, config.risk, capital)
    execution_agent = ExecutionAgent(bus, broker, mode=config.mode)
    portfolio_manager = PortfolioManager(bus, capital)
    supervisor = Supervisor(bus)
    validation_agent = ValidationAgent(bus, config.risk, capital)
    macro_agent = MacroAgent(
        bus,
        blackout_before_min=config.risk.news_blackout_minutes_before,
        blackout_after_min=config.risk.news_blackout_minutes_after,
    )

    agents = [
        JournalAgent(bus), supervisor, portfolio_manager, risk_manager, validation_agent, macro_agent,
        strategy_agent, news_agent, execution_agent, market_data_agent,
    ]

    for agent in agents:
        await agent.start()

    await execution_agent.adopt_positions()

    # Les agents "producteurs" (market data, news, macro...) tournent en continu
    await asyncio.gather(
        strategy_agent.run(),
        execution_agent.run(),
        market_data_agent.run(),
        news_agent.run(),
        macro_agent.run(),
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Arrêt de la firme demandé par l'utilisateur.")
