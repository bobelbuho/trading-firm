import random
from datetime import date, timedelta

import pytest

from backtesting.contribution_engine import run_contributions
from core.rotation_logic import strongest
from research.validate_rotation import ASSETS, PERIOD_A, build_hypothesis, evaluate, month_table, months_in


def prices(seed=1, drift=0.0, regime=0.0):
    """Prix quotidiens inventés ; `regime` crée des tendances qui durent."""
    out, start = {}, date(2004, 11, 18)
    for k, name in enumerate(ASSETS):
        rng, p, s, d, bias = random.Random(seed * 100 + k), 100.0, {}, start, 0.0
        while d <= date(2019, 3, 1):
            if d.weekday() < 5:
                if rng.random() < 1 / 400:
                    bias = rng.choice([-1, 1]) * regime
                p *= 1 + drift + bias + rng.gauss(0, 0.008)
                s[d] = p
            d += timedelta(days=1)
        out[name] = s
    return out


def test_rendement_exact():
    flat = {"a": [100.0] * 25}
    r = run_contributions(flat, range(0, 25), lambda m: {"a": 1.0}, cost_pct=0.0)
    assert (r.paid, r.final_value) == (50 + 24 * 50, 50 + 24 * 50)
    assert r.yearly_return_pct == pytest.approx(0, abs=1e-6) and r.max_drawdown_pct == 0
    g = 1.06 ** (1 / 12)
    up = run_contributions({"a": [100 * g ** i for i in range(25)]}, range(0, 25), lambda m: {"a": 1.0}, cost_pct=0.0)
    assert up.yearly_return_pct == pytest.approx(6.0, abs=1e-6)


def test_baisse_maximale_hors_versements():
    r = run_contributions({"a": [100, 120, 60, 90]}, range(0, 4), lambda m: {"a": 1.0}, cost_pct=0.0)
    assert r.max_drawdown_pct == pytest.approx(50)


def test_aucun_regard_vers_le_futur():
    m = {"a": [1.0 + i / 100 for i in range(20)], "b": [1.0] * 20}
    cut = {k: v[:14] + [99.0 if k == "b" else 0.1] * 6 for k, v in m.items()}
    assert strongest(m, 13) == strongest(cut, 13) == "a"


def test_achat_le_jour_suivant():
    ends, closes, buys = month_table(prices())
    d = sorted(prices()["or"])
    i = d.index(ends[5])
    assert buys["or"][5] == prices()["or"][d[i + 1]] and closes["or"][5] == prices()["or"][d[i]]


def test_rejette_le_hasard():
    passed = 0
    for seed in range(1, 11):
        ends, closes, buys = month_table(prices(seed, 0.0002))
        passed += not evaluate(closes, buys, months_in(ends, PERIOD_A), True, draws=100)["failures"]
    assert passed <= 2


def test_mesure_une_vraie_persistance():
    """Avec de longues tendances, le choix du plus fort bat le hasard."""
    scores = []
    for seed in range(1, 11):
        ends, closes, buys = month_table(prices(seed, 0.0002, regime=0.001))
        scores.append(evaluate(closes, buys, months_in(ends, PERIOD_A), True, draws=100)["beaten"])
    assert sum(scores) / len(scores) > 55


def test_hypothese_complete():
    assert build_hypothesis().is_complete()
