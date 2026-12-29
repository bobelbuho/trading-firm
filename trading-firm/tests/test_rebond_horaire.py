import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research import validate_rebond_horaire as ep

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "societe" / "robot"))
import robot_fictif as rf


def inventes(graine=0, jours=700, rebond=0.0):
    n = jours * 24
    r = np.random.default_rng(graine).standard_t(4, n) / 2**.5 * 0.006
    if rebond:
        for i in np.flatnonzero(r < -0.02):
            r[i + 1:i + 13] += rebond / 12
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[100, c[:-1]]
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) * 1.001, "l": np.minimum(o, c) * 0.999, "c": c},
                        index=pd.date_range("2022-01-01", periods=n, freq="h"))


def test_meme_signal_et_meme_stop_que_le_robot():
    b = inventes(1, 120)
    s, e = ep.signaux(b)
    lignes = [(t.to_pydatetime(), *v) for t, v in zip(b.index, b[list("ohlc")].to_numpy())]
    vus = 0
    for i in range(200, len(b)):
        x = rf.rebond_v1("BTC", lignes[i - 199:i + 1])
        assert bool(x) == s[i]
        if x:
            vus += 1
            assert x["stop_pct"] == pytest.approx(ep.STOP * e[i]) and x["heures"] == ep.DUREE
    assert vus > 5 and rf.FRAIS == ep.FRAIS


def test_stop_avec_saut_et_sortie_24h():
    b = {k: np.full(60, 100.0) for k in "ohlc"}
    j, x, y = ep.issue(b, 5, 0.01)
    assert j == 29 and x == pytest.approx(100.02) and y == pytest.approx(99.98)
    b["o"][8], b["l"][8] = 80.0, 79.0
    j, x, y = ep.issue(b, 5, 0.01)
    assert j == 8 and y == pytest.approx(80 * (1 - ep.ECART))


def test_hasard_pur_rejete_et_vrai_rebond_accepte():
    faux = ep.juger({"BTC": inventes(2), "ETH": inventes(3)})
    vrai = ep.juger({"BTC": inventes(2, rebond=0.05), "ETH": inventes(3, rebond=0.05)})
    assert faux["echecs"] and faux["net_par_trade_pct"] < -1
    assert not vrai["echecs"], vrai


def test_prix_incomplets_annulent():
    with pytest.raises(SystemExit, match="incomplets"):
        ep.verifier("BTC", inventes())


def test_telechargement_page_par_page():
    h = pd.date_range(ep.CHARGE, ep.FIN, freq="h", inclusive="left")
    ms = (h.astype("datetime64[ms]").astype("int64")).to_numpy()

    def lire(url):
        k = int(np.searchsorted(ms, int(url.split("startTime=")[1])))
        return [[int(t), "1", "2", "0.5", "1.5", "0"] for t in ms[k:k + 1000]]
    b = ep.telecharger("BTC", lire)
    assert len(b) == len(h) and len(ep.verifier("BTC", b.drop(b.index[1000]))) == len(h)
