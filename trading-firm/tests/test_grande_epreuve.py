import numpy as np
import pandas as pd
import pytest

from research import validate_grande_epreuve_2027_01 as ge
from research import validate_volume_et_hausse_6_72 as base
from research.labo.puissance_grande_epreuve import prix_inventes


@pytest.fixture(scope="module")
def prix():
    return prix_inventes(1, noms=("DOT", "LINK", "XMR"))


def test_liste_figee():
    s = ge.choisies()
    assert len(s) == ge.NOMBRE == 60 and len({ge.usine.nom(*x) for x in s}) == 60
    assert not any(f is ge.usine.volume_et_hausse for f, _ in s)
    assert ge.build_hypothesis().is_complete()


def test_comptes_refaits_heure_par_heure(prix):
    f, p = ge.usine.cassure, (48, 24)
    un = {"DOT": prix["DOT"].iloc[:4000]}
    d, voulu = un["DOT"], np.asarray(f(un["DOT"], *p), float)
    attendu, avant = 0.0, 0.0
    for i in range(1, len(d)):
        pos = voulu[i - 1] if d.index[i] >= pd.Timestamp(base.DEBUT) else 0.0
        fin = d.o.iloc[i + 1] if i + 1 < len(d) else d.c.iloc[-1]
        attendu += pos * (fin / d.o.iloc[i] - 1 - d.f.iloc[i]) - abs(pos - avant) * ge.COUT
        avant = pos
    attendu -= avant * ge.COUT
    assert ge.gains(ge.positions(f, p, un), un, ge.COUT).sum().sum() == pytest.approx(attendu / 15, abs=1e-12)


def test_aucune_strategie_ne_voit_le_futur(prix):
    coupe = pd.Timestamp("2022-06-01")
    court = {m: d[:"2022-12-31"] for m, d in prix.items()}
    abime = {m: d.copy() for m, d in court.items()}
    for d in abime.values():
        d.loc[coupe:, list("ohlcv")] *= np.random.default_rng(1).uniform(0.5, 3, (int((d.index >= coupe).sum()), 1))
    a, b = ge.usine.enrichir(court, None), ge.usine.enrichir(abime, None)
    avant = a["DOT"].index <= coupe
    for f, p in ge.choisies():
        x, y = ge.positions(f, p, a)["DOT"], ge.positions(f, p, b)["DOT"]
        assert (x[avant] == y[avant]).all(), ge.usine.nom(f, p)


def test_2026_cache_pour_les_refusees(prix):
    fiches = ge.examiner(prix, ge.choisies()[:4])
    assert all((x["net_2026_pct"] is None) == ("2026" not in x["avis"] and x["avis"] != "REÇUE") for x in fiches)


def test_correction_plus_severe_que_seule():
    x = np.random.default_rng(3).normal(0, 1, (260, 60))
    x[:, 0] += 0.14
    assert ge.p_ensemble(x)[0] > 3 * ge.p_ensemble(x[:, :1])[0]
    x[:, 0] += 0.3
    assert ge.p_ensemble(x)[0] < 0.01


def test_decembre_absent_annule(prix):
    with pytest.raises(base.Panne):
        ge.dernier_mois_complet({"DOT": prix["DOT"][:"2026-11-30 23:00"]})
    ge.dernier_mois_complet(prix)
