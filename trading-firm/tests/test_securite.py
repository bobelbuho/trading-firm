"""Secrets, lots, compte réel : ce qui ne doit JAMAIS arriver."""

import asyncio
import re
import subprocess
from pathlib import Path

import pytest

from brokers.avatrade_metaapi import MAGIC, AvaTradeMetaApiConnector
from core.lot_sizing import quote_to_account_rate, units_to_lots

ROOT = Path(__file__).resolve().parent.parent.parent


def test_aucun_secret_dans_les_fichiers_suivis():
    try:
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    except FileNotFoundError:
        pytest.skip("Git n'est pas installé")
    jwt = re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}")
    filled = re.compile(r"^(METAAPI_TOKEN|MT5_LOGIN|MT5_PASSWORD)=\S+", re.M)
    for name in filter(None, files):
        path = ROOT / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert not jwt.search(text), f"jeton trouvé dans {name}"
        if ".env" in path.name:
            assert path.name == ".env.example", f"{name} ne doit pas être dans Git"
            assert not filled.search(text), f"valeur réelle dans {name}"


@pytest.mark.parametrize("units,contract,step,mini,expected", [
    (0.4, 100, 0.01, 0.01, 0.0),            # 0,4 once d'or : sous le minimum, PAS 0,4 lot
    (40, 100, 0.01, 0.01, 0.4),
    (1304, 100_000, 0.01, 0.01, 0.01),      # 1 304 euros = 0,01 lot, pas 1 304 lots
    (2999, 100_000, 0.01, 0.01, 0.02),      # arrondi vers le bas
    (30_000, 100_000, 0.1, 0.1, 0.3),
])
def test_unites_vers_lots(units, contract, step, mini, expected):
    assert units_to_lots(units, contract, step, mini, 100) == pytest.approx(expected)


def test_taux_de_conversion():
    spec = {"symbol": "XAUUSD", "tickSize": 0.01, "contractSize": 100, "profitCurrency": "USD"}
    assert quote_to_account_rate(spec, {"lossTickValue": 0.85}, "EUR") == pytest.approx(0.85)
    assert quote_to_account_rate(spec, {}, "USD") == 1.0
    with pytest.raises(ValueError):
        quote_to_account_rate(spec, {}, "EUR")


class FakeState:
    connected = connected_to_broker = True

    def __init__(self, type_="ACCOUNT_TRADE_MODE_DEMO", currency="USD"):
        self.account_information = {"type": type_, "equity": 100_000, "currency": currency}
        self.positions = []

    def specification(self, name):
        return {"symbol": name, "contractSize": 100, "volumeStep": 0.01, "minVolume": 0.01, "maxVolume": 50,
                "tickSize": 0.01, "digits": 2, "profitCurrency": "USD"} if name == "GOLD" else None

    def price(self, name):
        return {"bid": 3700, "ask": 3700.5, "lossTickValue": 0.8 if self.account_information["currency"] == "EUR" else 1.0}


class FakeConnection:
    def __init__(self, state, code="TRADE_RETCODE_DONE"):
        self.terminal_state, self.code, self.sent = state, code, []
        self.deals = []
        self.history_storage = self

    def get_deals_by_position(self, _):
        return self.deals

    async def _order(self, side, **kw):
        self.sent.append((side, kw))
        if self.code == "TRADE_RETCODE_DONE":
            self.terminal_state.positions.append({
                "id": 7, "magic": MAGIC, "symbol": kw["symbol"], "type": f"POSITION_TYPE_{side.upper()}",
                "volume": kw["volume"], "openPrice": 3700.5, "stopLoss": kw["stop_loss"]})
        return {"stringCode": self.code, "message": "", "positionId": "7"}

    async def create_market_buy_order(self, **kw):
        return await self._order("buy", **kw)

    async def create_market_sell_order(self, **kw):
        return await self._order("sell", **kw)

    async def close_position(self, position_id):
        self.terminal_state.positions.clear()
        self.deals = [{"entryType": "DEAL_ENTRY_IN", "commission": -1, "profit": 0},
                      {"entryType": "DEAL_ENTRY_OUT", "price": 3690, "profit": 420, "swap": -19}]
        return {"stringCode": "TRADE_RETCODE_DONE"}


def connector(**kw):
    c = AvaTradeMetaApiConnector("t", "l", "p", "s")
    c._connection = FakeConnection(FakeState(kw.get("type_", "ACCOUNT_TRADE_MODE_DEMO"), kw.get("currency", "USD")),
                                   kw.get("code", "TRADE_RETCODE_DONE"))
    c._connected = True
    return c


def order(c, side="buy", size=40.0):
    return asyncio.run(c.place_order("XAU/USD", side, size, 3600.0, None, 3700.0))


def test_compte_reel_refuse():
    c = connector(type_="ACCOUNT_TRADE_MODE_REAL")
    with pytest.raises(PermissionError):
        order(c)
    assert c._connection.sent == []


@pytest.mark.parametrize("side", ["buy", "sell"])
def test_ordre_envoye_en_lots(side):
    c = connector()
    result = order(c, side)
    sent_side, kw = c._connection.sent[0]
    assert (sent_side, kw["volume"], kw["symbol"]) == (side, 0.4, "GOLD")
    assert result["status"] == "filled" and result["size"] == pytest.approx(40)


def test_compte_en_euros():
    c = connector(currency="EUR")
    result = order(c, size=40.0)          # 40 / 0,8 = 50 onces
    assert c._connection.sent[0][1]["volume"] == 0.5 and result["quote_rate"] == pytest.approx(0.8)


def test_taille_trop_petite_non_envoyee():
    c = connector()
    result = order(c, size=0.4)
    assert result["status"] == "rejected" and result["benign"] and c._connection.sent == []


def test_refus_du_courtier():
    assert order(connector(code="TRADE_RETCODE_REJECT"))["status"] == "rejected"


def test_fermeture_et_reprise_des_positions():
    c = connector()
    order(c, "sell")
    c._connection.terminal_state.positions.append({"id": 8, "magic": 0, "symbol": "GOLD", "volume": 1})   # trade manuel
    found = asyncio.run(c.open_positions())
    assert [(p["order_id"], p["side"]) for p in found] == [("7", "sell")]
    closed = asyncio.run(c.close_position("XAU/USD", "7"))
    assert closed == {"status": "closed", "exit_price": 3690, "pnl": 400}
    c._connection.terminal_state.connected = False
    assert asyncio.run(c.open_positions()) is None
