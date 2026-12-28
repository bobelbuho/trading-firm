"""Le backtest et la validation ne doivent pas mentir."""

import asyncio
import random
from datetime import datetime, timedelta, timezone

import pytest

from backtesting.data_loader import is_valid_bar
from backtesting.engine import BacktestResult, BacktestTrade
from backtesting.trend_vol_engine import TrendVolBacktestEngine
from brokers.check_demo import compare_closes
from config.settings import RiskConfig
from config import strategy
from config.strategy import strategy_is_validated
from core.costs import overnight_cost
from research.hypotheses.hypothesis import Statut
from research.hypotheses.registry import HypothesisRegistry
from research.validate_trend_vol import build_hypothesis
from research.validation.stages import stage_in_sample, stage_out_of_sample

T0 = datetime(2010, 1, 1, tzinfo=timezone.utc)


def walk(seed, n=2500, drift=0.0, start=100.0):
    rng, price, bars = random.Random(seed), start, []
    for i in range(n):
        o, price = price, price * (1 + drift + rng.gauss(0, 0.006 + 0.008 * ((i // 120) % 2)))
        bars.append({"timestamp": T0 + timedelta(days=i), "open": o, "close": price,
                     "high": max(o, price) * 1.002, "low": min(o, price) * 0.998})
    return bars


def result(n, pnl=1.0):
    t = [BacktestTrade("X", "buy", 1, 1, 1, pnl, T0, T0, "x") for _ in range(n)]
    return BacktestResult(t, [(T0, 10_000)], 10_000, 10_000 + n * pnl)


def test_frais_de_nuit():
    assert overnight_cost(100, 10, T0, T0 + timedelta(hours=5), 5.0) == 0
    assert overnight_cost(100, 10, T0, T0 + timedelta(days=365), 5.0) == pytest.approx(50)


def test_peu_de_trades_ne_valide_jamais():
    h = build_hypothesis()
    assert not stage_in_sample(h, result(29))[0] and stage_in_sample(h, result(30))[0]
    assert not stage_out_of_sample(h, result(39))[0] and stage_out_of_sample(h, result(40))[0]


def test_achats_et_ventes_et_frais():
    prices = {"GBP/USD": walk(1), "XAG/USD": walk(2), "SP500/USD": walk(3)}
    with_costs = TrendVolBacktestEngine(RiskConfig()).run(prices)
    free = TrendVolBacktestEngine(RiskConfig(overnight_cost_pct_year=0.0), spread_cost_pct=0.0).run(prices)
    assert {t.side for t in with_costs.trades} == {"buy", "sell"}
    assert with_costs.final_equity < free.final_equity
    assert with_costs.final_equity == pytest.approx(10_000 + sum(t.pnl for t in with_costs.trades))


def test_aucun_regard_vers_le_futur():
    """Changer le futur ne doit rien changer aux trades déjà fermés."""
    bars = walk(5)
    cut = 1800
    altered = bars[:cut] + [{**b, **{k: b[k] * 3 for k in ("open", "high", "low", "close")}} for b in bars[cut:]]
    key = lambda r: [(t.entry_time, t.entry_price, t.exit_time, t.pnl) for t in r.trades if t.exit_time < bars[cut]["timestamp"]]
    a = key(TrendVolBacktestEngine(RiskConfig()).run({"GBP/USD": bars}))
    b = key(TrendVolBacktestEngine(RiskConfig()).run({"GBP/USD": altered}))
    assert a and a == b


def test_risque_par_trade_borne():
    r = TrendVolBacktestEngine(RiskConfig(), atr_stop=3.0).run({"GBP/USD": walk(7), "XAG/USD": walk(8)})
    worst = min(t.pnl for t in r.trades)
    assert worst > -10_000 * 0.005 * 1.5        # 0,5 % visé, marge pour sauts et frais


def test_verrou_strategie(tmp_path, monkeypatch):
    monkeypatch.setattr(strategy, "STRATEGY_ID", "essai")
    registry = HypothesisRegistry(path=tmp_path / "h.json")
    assert not strategy_is_validated(registry)
    hypothesis = build_hypothesis()
    hypothesis.id = "essai"
    registry.register(hypothesis)
    assert not strategy_is_validated(registry)
    registry.update_statut("essai", Statut.VALIDEE)
    assert strategy_is_validated(registry)


def test_sans_strategie_le_verrou_reste_ferme(tmp_path, monkeypatch):
    monkeypatch.setattr(strategy, "STRATEGY_ID", None)
    registry = HypothesisRegistry(path=tmp_path / "h.json")
    hypothesis = build_hypothesis()
    hypothesis.id, hypothesis.statut = None, Statut.VALIDEE
    registry.register(hypothesis)
    assert not strategy_is_validated(registry)


def test_sans_strategie_le_robot_ne_contacte_pas_le_courtier(monkeypatch):
    import main

    async def interdit(_):
        raise AssertionError("le courtier ne doit pas être contacté")

    monkeypatch.setattr(main, "STRATEGY_ID", None)
    monkeypatch.setattr(main, "build_connectors", interdit)
    asyncio.run(main.main())


def test_la_strategie_du_robot_n_est_pas_rejetee():
    h = HypothesisRegistry().get(strategy.STRATEGY_ID)
    assert h is None or h.statut != Statut.REJETEE


def test_donnees_invalides_ecartees():
    assert is_valid_bar(1, 2, 0.5, 1.5)
    assert not is_valid_bar(1, 2, -1, 1.5) and not is_valid_bar(float("nan"), 2, 1, 1) and not is_valid_bar(1, 1, 1, 5)


def test_comparaison_des_prix():
    a = walk(1, 50)
    b = [{**x, "close": x["close"] * 1.01} for x in a]
    d = compare_closes(a, b)
    assert d["jours"] == 50 and d["ecart_niveau_pct"] == pytest.approx(0.990, abs=0.01) and d["ecart_variation_pct"] < 1e-9


def test_baisse_prolongee_sans_saut_artificiel():
    from research.validation.stress_tester import StressTester
    bars = StressTester.prolonged_drawdown({"X": walk(4)})["X"]
    assert max(abs(b["open"] / a["close"] - 1) for a, b in zip(bars, bars[1:])) < 0.1
    assert [b["timestamp"] for b in bars] == sorted(b["timestamp"] for b in bars)


def test_marche_arrete_plus_tot_ne_paie_pas_de_frais_apres_sa_fin():
    r = TrendVolBacktestEngine(RiskConfig()).run({"GBP/USD": walk(1, 900), "XAG/USD": walk(2, 4000)})
    end = walk(1, 900)[-1]["timestamp"]
    assert all(t.exit_time <= end for t in r.trades if t.symbol == "GBP/USD")
    assert min(t.pnl for t in r.trades) > -100
