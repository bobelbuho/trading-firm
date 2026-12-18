"""
Connecteur AvaTrade (MT5) via MetaApi.cloud.

AvaTrade n'a pas d'API REST propriétaire — le seul chemin pour connecter
un système externe est via MetaTrader 5. MetaApi.cloud fait le pont entre
ton compte MT5 et une API websocket/REST utilisable depuis Python sur
Linux (le package officiel `MetaTrader5` de MetaQuotes ne fonctionne
que sur Windows avec le terminal installé localement).

PRÉREQUIS avant utilisation:
  1. Un compte sur https://metaapi.cloud (le tier gratuit couvre 1 compte MT)
  2. Un token API généré sur https://app.metaapi.cloud/token
  3. Les identifiants de ton compte MT5 AvaTrade: login, password, server
     (le nom exact du serveur est visible dans ton terminal MT5, écran de
     connexion — ex: "AvaTrade-Demo" ou "AvaTrade-Real", à vérifier)

IMPORTANT SÉCURITÉ:
  - Utilise le mot de passe "investisseur" (read-only) de ton compte MT5
    tant que tu ne fais que du monitoring/tests. Ce mot de passe ne
    permet PAS de passer d'ordres, seulement de lire les données —
    c'est le choix le plus sûr pour valider la connexion.
  - Ne mets JAMAIS ces valeurs en dur dans le code. Utilise le fichier
    .env (voir .env.example à la racine du projet).
  - Ce fichier n'a pas pu être testé en conditions réelles dans cet
    environnement (pas d'accès réseau pour installer le SDK). Teste-le
    d'abord avec des montants et un compte démo avant toute utilisation
    sérieuse.

Installation requise:
    pip install metaapi-cloud-sdk --break-system-packages
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from config.broker_symbols import candidates
from core.lot_sizing import quote_to_account_rate, units_to_lots

MAGIC = 123456     # signature des positions ouvertes par le robot
OK_CODES = {"ERR_NO_ERROR", "TRADE_RETCODE_PLACED", "TRADE_RETCODE_DONE", "TRADE_RETCODE_DONE_PARTIAL"}

logger = logging.getLogger("avatrade_metaapi")


class AvaTradeMetaApiConnector:
    """
    Implémente à la fois MarketDataClient et OrderBroker (voir les
    Protocols définis dans agents/market_data_agent.py et
    agents/execution_agent.py) pour un compte AvaTrade via MetaApi.

    Usage dans main.py:
        connector = AvaTradeMetaApiConnector(
            token=os.environ["METAAPI_TOKEN"],
            login=os.environ["MT5_LOGIN"],
            password=os.environ["MT5_PASSWORD"],
            server=os.environ["MT5_SERVER"],
        )
        await connector.connect()
        # connector peut ensuite être passé comme market_client ET comme broker
    """

    def __init__(self, token: str, login: str, password: str, server: str,
                 account_name: str = "AvaTrade Firm Account") -> None:
        self.token = token
        self.login = login
        self.password = password
        self.server = server
        self.account_name = account_name

        self._api = None
        self._account = None
        self._connection = None
        self._connected = False
        self._names: dict[str, str] = {}      # "XAU/USD" -> nom chez le courtier

    async def connect(self) -> None:
        """À appeler une fois au démarrage, avant d'utiliser le connecteur."""
        try:
            from metaapi_cloud_sdk import MetaApi
        except ImportError as e:
            raise RuntimeError(
                "Le package metaapi-cloud-sdk n'est pas installé. "
                "Lance: pip install metaapi-cloud-sdk --break-system-packages"
            ) from e

        self._api = MetaApi(token=self.token)

        # Cherche un compte existant correspondant, sinon le crée sur MetaApi.
        accounts = await self._api.metatrader_account_api.get_accounts_with_infinite_scroll_pagination(
            {"query": self.login}
        )
        existing = next((a for a in accounts if a.login == self.login), None)

        if existing:
            self._account = existing
            logger.info(f"Compte MetaApi existant trouvé pour login {self.login}")
        else:
            self._account = await self._api.metatrader_account_api.create_account({
                "name": self.account_name,
                "type": "cloud",
                "login": self.login,
                "password": self.password,
                "server": self.server,
                "platform": "mt5",
                "magic": MAGIC,
            })
            logger.info(f"Nouveau compte MetaApi créé pour login {self.login}")

        logger.info("Déploiement du compte (peut prendre jusqu'à ~1 minute)...")
        await self._account.deploy()
        await self._account.wait_connected()

        self._connection = self._account.get_streaming_connection()
        await self._connection.connect()
        await self._connection.wait_synchronized()

        self._require_demo_account()
        self._connected = True
        logger.info("Connexion AvaTrade/MetaApi établie et synchronisée.")

    async def disconnect(self) -> None:
        if self._connection:
            await self._connection.close()
        self._connected = False

    def _ensure_connected(self) -> None:
        if not self._connected:
            raise RuntimeError(
                "AvaTradeMetaApiConnector.connect() doit être appelé et terminé "
                "avant d'utiliser le connecteur."
            )

    # ---- Verrou et informations du compte ----

    def _require_demo_account(self) -> None:
        """VERROU RCD : pas de compte réel tant que la séquence
        QRD -> RCD -> SCD -> EID (ORG.md) n'est pas terminée. C'est le TYPE
        déclaré par le courtier qui compte, pas le nom du serveur."""
        info = self._connection.terminal_state.account_information or {}
        if info.get("type") != "ACCOUNT_TRADE_MODE_DEMO":
            raise PermissionError(
                f"Compte de type {info.get('type')!r} refusé : ce connecteur n'accepte qu'un compte DÉMO."
            )

    def account_equity(self) -> float:
        self._ensure_connected()
        return float(self._connection.terminal_state.account_information["equity"])

    def broker_name(self, symbol: str) -> str:
        if symbol not in self._names:
            state = self._connection.terminal_state
            found = next((n for n in candidates(symbol) if state.specification(n)), None)
            if found is None:
                raise ValueError(f"{symbol} introuvable chez le courtier (essayés: {candidates(symbol)}). "
                                 "Ajoute son nom exact dans config/broker_symbols.py")
            self._names[symbol] = found
        return self._names[symbol]

    # ---- Implémentation MarketDataClient ----

    async def stream_prices(self, symbol: str):
        """Yield des mises à jour de prix pour un symbole (lecture du terminal
        state, tenu à jour par MetaApi en arrière-plan)."""
        self._ensure_connected()
        name = self.broker_name(symbol)
        terminal_state = self._connection.terminal_state
        await self._connection.subscribe_to_market_data(name)

        last_time = None
        while True:
            await asyncio.sleep(0.5)
            price = terminal_state.price(name)
            if not price or price.get("time") == last_time:
                continue
            last_time = price.get("time")
            yield {
                "symbol": symbol,
                "price": (price["bid"] + price["ask"]) / 2,
                "bid": price["bid"],
                "ask": price["ask"],
                "volume": None,  # non fourni par le flux de prix MT5 standard
            }

    async def daily_bars(self, symbol: str, count: int) -> list[dict]:
        """Bougies journalières TERMINÉES, de la plus ancienne à la plus récente."""
        self._ensure_connected()
        candles = await self._account.get_historical_candles(self.broker_name(symbol), "1d", None, min(count + 5, 1000))
        now = datetime.now(timezone.utc)
        bars = [
            {"timestamp": c["time"], "open": c["open"], "high": c["high"], "low": c["low"], "close": c["close"]}
            for c in candles if c["time"] + timedelta(days=1) <= now
        ]
        return sorted(bars, key=lambda b: b["timestamp"])[-count:]

    # ---- Implémentation OrderBroker ----

    def _position(self, position_id: str) -> dict | None:
        positions = self._connection.terminal_state.positions or []
        return next((p for p in positions if str(p["id"]) == str(position_id)), None)

    def _contract(self, symbol: str) -> tuple[dict, float]:
        """(spécification, valeur d'une unité de cotation dans la devise du compte)"""
        state = self._connection.terminal_state
        name = self.broker_name(symbol)
        spec = state.specification(name)
        rate = quote_to_account_rate(spec, state.price(name) or {}, state.account_information["currency"])
        return spec, rate

    async def place_order(self, symbol: str, side: str, size: float, stop_loss: float | None,
                          take_profit: float | None, reference_price: float | None = None) -> dict:
        """`size` est en UNITÉS, calculée comme si la cotation était dans la
        devise du compte ; elle est corrigée du taux puis convertie en lots."""
        self._ensure_connected()
        self._require_demo_account()
        if stop_loss is None:
            return {"status": "rejected", "reason": "Ordre sans stop refusé"}

        spec, rate = self._contract(symbol)
        units = size / rate
        lots = units_to_lots(units, spec["contractSize"], spec["volumeStep"], spec["minVolume"], spec["maxVolume"])
        if lots == 0:
            return {"status": "rejected", "benign": True, "reason": (
                f"Taille voulue {units:.4f} unités, sous le minimum de "
                f"{spec['minVolume'] * spec['contractSize']:g} unités du courtier")}

        digits = spec.get("digits", 5)
        send = self._connection.create_market_buy_order if side == "buy" else self._connection.create_market_sell_order
        result = await send(
            symbol=self.broker_name(symbol), volume=lots, stop_loss=round(stop_loss, digits),
            take_profit=round(take_profit, digits) if take_profit is not None else None,
        )
        if result.get("stringCode") not in OK_CODES:
            return {"status": "rejected", "reason": f"{result.get('stringCode')}: {result.get('message')}"}

        position_id = str(result.get("positionId") or result.get("orderId"))
        position = await self._wait_position(position_id)
        if position is None:
            # L'ordre est parti mais la position n'apparaît pas encore : on la
            # suit quand même, la surveillance périodique tranchera.
            logger.warning(f"Position {position_id} pas encore visible sur {symbol}")
        return {
            "status": "filled", "order_id": position_id,
            "fill_price": position["openPrice"] if position else reference_price,
            "size": (position["volume"] if position else lots) * spec["contractSize"],
            "quote_rate": rate,
        }

    async def _wait_position(self, position_id: str, attempts: int = 10) -> dict | None:
        for _ in range(attempts):
            position = self._position(position_id)
            if position:
                return position
            await asyncio.sleep(0.5)
        return None

    async def close_position(self, symbol: str, order_id: str, reference_price: float | None = None) -> dict:
        self._ensure_connected()
        if self._position(order_id) is not None:
            result = await self._connection.close_position(order_id)
            if result.get("stringCode") not in OK_CODES:
                return {"status": "rejected", "reason": f"{result.get('stringCode')}: {result.get('message')}"}

        # Le prix et le résultat viennent de l'historique du courtier.
        for _ in range(10):
            deals = [d for d in self._connection.history_storage.get_deals_by_position(order_id)
                     if d.get("entryType") in ("DEAL_ENTRY_OUT", "DEAL_ENTRY_OUT_BY")]
            if deals:
                every = self._connection.history_storage.get_deals_by_position(order_id)
                pnl = sum((d.get("profit") or 0) + (d.get("swap") or 0) + (d.get("commission") or 0) for d in every)
                return {"status": "closed", "exit_price": deals[-1].get("price") or reference_price, "pnl": pnl}
            await asyncio.sleep(0.5)
        if self._position(order_id) is None and reference_price is not None:
            return {"status": "closed", "exit_price": reference_price}
        return {"status": "rejected", "reason": "fermeture non confirmée par le courtier"}

    async def open_positions(self) -> list[dict] | None:
        """Positions ouvertes PAR LE ROBOT (tes trades manuels sont ignorés)."""
        state = self._connection.terminal_state
        if not (state.connected and state.connected_to_broker):
            return None
        names = {self.broker_name(s): s for s in self._names}
        result = []
        for p in state.positions or []:
            if p.get("magic") != MAGIC:
                continue
            symbol = names.get(p["symbol"])
            if symbol is None:
                logger.warning(f"Position du robot sur un marché non suivi: {p['symbol']}")
                continue
            spec, rate = self._contract(symbol)
            result.append({
                "symbol": symbol, "side": "buy" if p["type"] == "POSITION_TYPE_BUY" else "sell",
                "size": p["volume"] * spec["contractSize"], "fill_price": p["openPrice"],
                "stop_loss": p.get("stopLoss"), "take_profit": p.get("takeProfit"),
                "order_id": str(p["id"]), "quote_rate": rate,
            })
        return result
