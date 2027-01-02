import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from research import validate_prevision_2027_01 as ep
from research.labo import prevision, prevision_tenir
from research.labo.puissance_grande_epreuve import prix_inventes


@pytest.fixture
def pret(monkeypatch):
    for module, nom, valeur in ep.reglages():
        monkeypatch.setattr(module, nom, valeur)
    monkeypatch.setattr(ep.base, "FIN", "2021-10-01")          # trois trimestres suffisent pour tester


def court(seed, fin="2021-10-01"):
    p = {m: d[:pd.Timestamp(fin) - pd.Timedelta(hours=1)] for m, d in prix_inventes(seed, noms=("BTC", "DOT")).items()}
    return p.pop("BTC"), p


def test_position_garde_puis_sort():
    c = np.array([0.5, 0.61, 0.55, 0.51, 0.49, 0.45, 0.39, 0.45, 0.51, 0.7, 0.3])
    assert prevision_tenir.position(c, 0.6, True).tolist() == [0, 1, 1, 1, 0, 0, -1, -1, 0, 1, -1]
    assert prevision_tenir.position(c, 0.6, False).tolist() == [0, 1, 1, 1, 0, 0, 0, 0, 0, 1, 0]


def test_aucune_donnee_du_futur(pret):
    btc, prix = court(1)
    ancien = {m: d[:"2018-12-31"] for m, d in prevision.prix_du_depot().items()}
    coupe = pd.Timestamp("2021-08-01")
    abime = lambda d: pd.concat([d[d.index < coupe], d[d.index >= coupe].mul(3 + np.sin(np.arange((d.index >= coupe).sum())), axis=0)])
    a = ep.prevoir(prix, btc, ancien, 4)["DOT"]
    b = ep.prevoir({"DOT": abime(prix["DOT"])}, abime(btc), ancien, 4)["DOT"]
    assert (a[a.index < coupe] != 0.5).sum() > 3000
    pd.testing.assert_series_equal(a[a.index < coupe], b[b.index < coupe])


def test_vente_a_decouvert_comptee(pret):
    i = pd.date_range("2021-01-01", periods=4, freq="h")
    d = pd.DataFrame({"o": [100.0, 100, 90, 90], "c": [100.0, 90, 90, 81], "f": [0.0, 0.001, 0, 0]}, index=i)
    g = ep.gains({"DOT": np.array([0, -1.0, -1, -1])}, {"DOT": d}, 0.001)["DOT"].iloc[:4] * 15
    assert g.tolist() == pytest.approx([0, 0.1 + 0.001 - 0.001, 0, 0.1 - 0.001])


def test_reglages_figes():
    assert (ep.HORIZONS, ep.SEUIL, ep.P_MAX) == ((4, 12), 0.60, 0.01) and ep.build_hypothesis().is_complete()
