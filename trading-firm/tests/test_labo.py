import numpy as np
import pandas as pd
import pytest

from research.labo import stats
from research.labo import strategies as s


def faux(n=3000, seed=1, drift=0.0003):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("1990-01-01", periods=n)
    r = rng.normal(drift, 0.01, n)
    return pd.DataFrame({"prix": 100 * np.cumprod(1 + r), "r": r, "rf": 0.0001}, index=idx)


def test_mesures():
    r = np.full(252, 0.0004)
    assert stats.cagr(r) == pytest.approx(1.0004 ** 252 - 1)
    assert stats.max_drawdown([0.1, -0.5, 0.2]) == pytest.approx(0.5)


def test_versements_contre_calcul_naif():
    g = np.random.default_rng(0).normal(0.005, 0.04, 60)
    fast = stats.versements(g, 24)
    for start in (0, 17, 36):
        v = 50.0
        for x in g[start:start + 24]:
            v = (v + 50.0) * (1 + x)
        assert fast[start] == pytest.approx(v)
    assert len(fast) == 37


def test_holm_compte_tous_les_essais():
    assert stats.holm({"a": 0.01, "b": 0.04}, essais=6) == pytest.approx({"a": 0.06, "b": 0.20})


def test_p_valeurs_honnetes_sur_du_hasard():
    rng, rejets = np.random.default_rng(5), 0
    for _ in range(60):
        a, b = rng.normal(0.0003, 0.01, 1500), rng.normal(0.0003, 0.01, 1500)
        rejets += stats.p_sharpe_superieur(a, b, np.zeros(1500), draws=300) < 0.10
    assert rejets <= 13
    strong = rng.normal(0.002, 0.01, 1500)
    assert stats.p_moyenne_positive(strong, draws=300) < 0.01


@pytest.mark.parametrize("f", [s.h1_filtre, s.h2_levier_filtre, s.h3_volatilite, s.h4_fin_de_mois])
def test_aucun_regard_vers_le_futur(f):
    d = faux()
    cut = 2000
    autre = d.copy()
    autre.iloc[cut:, autre.columns.get_loc("r")] *= -3
    autre["prix"] = 100 * np.cumprod(1 + autre["r"])
    pd.testing.assert_series_equal(f(d).iloc[:cut - 1], f(autre).iloc[:cut - 1])


def test_devises_aucun_regard_vers_le_futur():
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("1990-01-01", periods=1500)
    from research.labo.donnees import DEVISES
    fx = pd.DataFrame(np.cumprod(1 + rng.normal(0, 0.006, (1500, 8)), axis=0), index=idx, columns=DEVISES)
    autre = fx.copy()
    autre.iloc[1000:] *= 1.5
    a, b = s.h5_devises(fx), s.h5_devises(autre)
    pd.testing.assert_series_equal(a[a.index < idx[1000]], b[b.index < idx[1000]])


def test_fin_de_mois_investi_quatre_jours():
    d = faux()
    d["r"], d["rf"] = 0.01, 0.0
    invested = s.h4_fin_de_mois(d) > 0.005
    per_month = invested["1992"].groupby(invested["1992"].index.month).sum()
    assert (per_month == 4).all() and invested["1992-03-31"] and not invested["1992-03-30"]


def test_reserve_sans_baisse_reste_en_liquidites():
    d = faux()
    d["r"], d["rf"] = 0.001, 0.0
    d["prix"] = 100 * np.cumprod(1 + d["r"])
    out = s.h6_reserve(d, months=24)
    assert np.allclose(out["reserve"], 50 + 24 * 50) and (out["tout_de_suite"] > out["reserve"]).all()


@pytest.mark.parametrize("f", [s.h7_fin_de_mois, s.h8_trois_baisses, lambda d: s.h9_peur(d, 20 + 600 * d["r"].abs())])
def test_vague2_aucun_regard_vers_le_futur(f):
    d, cut = faux(), 2000
    autre = d.copy()
    autre.iloc[cut:, autre.columns.get_loc("r")] *= -3
    autre["prix"] = 100 * np.cumprod(1 + autre["r"])
    pd.testing.assert_series_equal(f(d).iloc[:cut - 1], f(autre).iloc[:cut - 1])


def test_trois_baisses_entre_et_sort():
    prix = pd.Series([100.0 + i for i in range(210)] + [308, 307, 306, 305, 310, 311], dtype=float)
    pos = s.h8_position(prix)
    assert pos.iloc[209] == 0 and pos.iloc[212] == 1 and pos.iloc[213] == 1 and pos.iloc[214] == 0
