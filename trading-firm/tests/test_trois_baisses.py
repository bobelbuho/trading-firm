import numpy as np
import pandas as pd

from core.dip_logic import decide, target
from research.labo.strategies import h8_position
from research.validate_trois_baisses import ETRANGER, build_hypothesis, juger


def serie(seed=1, n=900, drift=0.0006):
    r = np.random.default_rng(seed).normal(drift, 0.01, n)
    return pd.Series(100 * np.cumprod(1 + r), index=pd.bdate_range("2019-01-01", periods=n))


def bougies(prix):
    return [{"timestamp": t.to_pydatetime(), "open": p, "close": p, "high": p * 1.004, "low": p * 0.996} for t, p in prix.items()]


def test_le_robot_prend_les_memes_decisions_que_le_labo():
    prix = serie()
    labo, bars = h8_position(prix).to_numpy(), bougies(prix)
    entrees = 0
    for i in range(241, len(bars)):
        wanted, entered = target(bars[i + 1 - 240:i + 1])
        assert wanted == bool(labo[i])
        entrees += entered
    assert entrees > 15


def test_cycle_entree_sortie():
    bars, side, cycles = bougies(serie(3)), None, 0
    for i in range(241, len(bars)):
        d = decide(bars[i - 239:i + 1], side)
        if d["exit"]:
            side, cycles = None, cycles + 1
        elif d["entry"]:
            assert d["entry"]["stop_loss"] < d["entry"]["price"]
            side = "buy"
    assert cycles > 15


def test_jugement_rejette_des_marches_au_hasard():
    r = juger({n: serie(10 + k, 6000, 0.0002) for k, n in enumerate(ETRANGER)}, serie(99, 2000))
    assert r["echecs"] and build_hypothesis().is_complete()
