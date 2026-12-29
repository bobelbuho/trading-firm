import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "societe" / "robot"))
import usine


def marche(graine, rebond=0.0):
    i = pd.date_range(usine.CHARGE, usine.FIN, freq="h", inclusive="left")
    rng = np.random.default_rng(graine)
    r = rng.standard_t(4, len(i)) / 2**.5 * 0.007
    if rebond:
        for k in np.flatnonzero(r > 0.02):
            r[k + 2:k + 14] += rebond / 12
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[100, c[:-1]]
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) * 1.002, "l": np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.012, len(i)))), "c": c,
                         "v": rng.lognormal(0, 1, len(i))}, index=i)


def test_catalogue_sans_doublon():
    noms = [usine.nom(f, p) for f, p in usine.CATALOGUE]
    assert len(noms) == len(set(noms)) and len(noms) >= 100


@pytest.mark.parametrize("f, p", {f: (f, p) for f, p in usine.CATALOGUE}.values(), ids=lambda x: getattr(x, "__name__", ""))
def test_aucune_famille_ne_voit_le_futur(f, p):
    d = marche(1).iloc[:3000]
    faux = d.copy()
    faux.iloc[2000:] *= 3
    a, b = np.asarray(f(d, *p), float)[:2000], np.asarray(f(faux, *p), float)[:2000]
    assert np.array_equal(a, b) and 0 <= a.min() and a.max() == 1


def test_comptes_exacts():
    d = marche(2)
    p = usine.essayer(lambda x: np.ones(len(x)), (), {"A": d})
    o = d.o[usine.DEBUT:]
    attendu = (o.iloc[1:].to_numpy() / o.iloc[:-1].to_numpy() - 1).sum()
    assert p["trades"] == 1 and p["net_an_pct"] == pytest.approx((attendu - usine.COUT) / (len(o) / 8766) * 100, abs=0.1)


def test_hasard_rejete_et_vrai_avantage_trouve():
    faux = {m: marche(k) for k, m in enumerate("ABCDE")}
    assert sum("CANDIDATE" in usine.essayer(f, p, faux)["avis"] for f, p in usine.CATALOGUE) <= 1
    vrai = {m: marche(k, 0.06) for k, m in enumerate("ABCDE")}
    assert "CANDIDATE" in usine.essayer(usine.hausse_brutale, (3, 24), vrai)["avis"]


def test_tour_compte_tout_ne_refait_rien_et_ne_demande_rien_apres_2020(tmp_path, monkeypatch):
    monkeypatch.setattr(usine, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(usine, "COPIE", tmp_path / "r")
    monkeypatch.setattr(usine, "CATALOGUE", usine.CATALOGUE[:5])
    monkeypatch.setattr(usine, "PAR_TOUR", 3)
    d = marche(3)
    t = d.index.astype("datetime64[ms]").astype("int64").to_numpy()
    fin, urls = int(pd.Timestamp("2021-01-01").timestamp() * 1000), []

    def lire(url):
        urls.append(url)
        assert int(url.split("endTime=")[1]) < fin
        k = int(np.searchsorted(t, int(url.split("startTime=")[1].split("&")[0])))
        return [[int(a), *map(str, b)] for a, b in zip(t[k:k + 1000], d[list("ohlcv")].to_numpy()[k:k + 1000])]
    assert usine.tour(lire).startswith("3 ")
    n = len(urls)
    assert usine.tour(lire).startswith("2 ") and usine.tour(lire) == "catalogue fini" and len(urls) == n
    lignes = list(csv.DictReader((tmp_path / "r" / "usine.csv").open(encoding="utf-8")))
    assert [x["essai"] for x in lignes] == list("12345") and len({x["id"] for x in lignes}) == 5
    (tmp_path / "v" / "usine.csv").unlink()                    # journal effacé : rien n'est refait ni perdu
    assert usine.tour(lire) == "catalogue fini"
    assert len((tmp_path / "v" / "usine.csv").read_text(encoding="utf-8").splitlines()) == 6
