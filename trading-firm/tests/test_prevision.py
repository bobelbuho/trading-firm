import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from research.labo import prevision as pv


def monde(seed, lien=0.0):
    rng, index = np.random.default_rng(seed), pd.date_range("2018-05-01", "2021-01-01", freq="h", inclusive="left")
    r = rng.normal(0, 0.01, len(index))
    for i in range(1, len(r)):
        r[i] += lien * r[i - 1]
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[100, c[:-1]]
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) * 1.001, "l": np.minimum(o, c) * 0.999, "c": c, "v": rng.lognormal(5, 1, len(r))}, index=index)


def test_hasard_environ_50_et_vrai_lien_trouve():
    h = pv.bilan(pv.prevoir({"BTC": monde(1)}, 1, "simple"), 1)[0]
    assert 48.5 < h["reussite_pct"] < 51.5 and h["avis"] > 15000
    assert pv.bilan(pv.prevoir({"BTC": monde(2, 0.4)}, 1, "simple"), 1)[0]["reussite_pct"] > 58


def test_indices_ne_voient_pas_le_futur():
    d = monde(3)
    abime = d.copy()
    abime.loc["2019-06-01":] *= 3
    a, b = pv.indices({"BTC": d})["BTC"], pv.indices({"BTC": abime})["BTC"]
    pd.testing.assert_frame_equal(a[:"2019-05-31"], b[:"2019-05-31"])
