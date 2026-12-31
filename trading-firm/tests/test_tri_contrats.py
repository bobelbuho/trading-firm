import numpy as np
import pandas as pd
import pytest

from research.labo import tri_contrats as tc


def test_frais_et_financement_comptes():
    i = pd.date_range("2018-06-01", "2021-01-01", freq="h", inclusive="left")
    d = pd.DataFrame({"o": 100.0, "c": 100.0}, index=i)
    x = tc.mesurer(tc.preparer(lambda d: np.ones(len(d)), {"A": d}), 0.001, 0.15)
    annees = (i >= tc.usine.DEBUT).sum() / 8766
    assert x["trades"] == 1 and x["net_an_pct"] == pytest.approx(-15 - 0.1 / annees, abs=1e-6)


def test_aucun_prix_apres_2020():
    assert all(d.index[-1] < pd.Timestamp("2021-01-01") for d in tc.prix_du_depot().values())
