import hashlib
import io
import sys
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "societe" / "robot"))
import minutes


def zip_minutes(debut="2019-03-01", n=180, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.date_range(debut, periods=n, freq="min")
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.001, n)))
    o = np.r_[100, c[:-1]]
    ms = t.as_unit("ns").asi8 // 10**6
    texte = "\n".join(f"{ms[i]},{o[i]},{max(o[i], c[i])},{min(o[i], c[i])},{c[i]},10,{ms[i] + 59999},1000,5,{i % 10},0,0" for i in range(n))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", texte)
    return b.getvalue(), o, c


def test_plan_et_mois():
    assert minutes.dernier_mois(date(2027, 1, 5)) == "2026-11" and minutes.dernier_mois(date(2027, 1, 11)) == "2026-12"
    p = minutes.plan(date(2027, 1, 11))
    assert len(p) == len(set(p)) == 5 * 32 + 20 * 72
    assert all(x[2] <= "2020-12" for x in p[:160]) and p[160][2] == "2026-12"


def test_resume_de_l_heure():
    brut, o, c = zip_minutes()
    r = minutes.resumer(brut)
    assert len(r) == 3 and r.part_achats.iloc[0] == pytest.approx(0.45)
    assert (r.o0.iloc[1], r.o1.iloc[1], r.o5.iloc[1]) == pytest.approx((o[60], o[61], o[65]))
    assert r.fin_5.iloc[0] == pytest.approx(np.log(c[59] / o[55]))


def test_prix_reserves_jamais_ouverts():
    with pytest.raises(ValueError):
        minutes.resumer(zip_minutes("2021-01-01")[0])


def test_telechargement_reprise_absent_empreinte(tmp_path, monkeypatch):
    monkeypatch.setattr(minutes, "DOSSIER", tmp_path)
    monkeypatch.setattr(minutes, "DISQUE_LIBRE", 0)
    monkeypatch.setattr(minutes, "plan", lambda j: [("spot", "BTC", "2019-03"), ("spot", "ETH", "2019-03")])
    brut, vus = zip_minutes()[0], []

    def lire(url):
        vus.append(url)
        if "ETH" in url:
            return None
        return hashlib.sha256(brut).hexdigest().encode() + b"  x.zip" if url.endswith("CHECKSUM") else brut
    assert minutes.telecharger(date(2027, 1, 2), lire) == 1
    assert minutes.telecharger(date(2027, 1, 2), lire) == 0 and len(vus) == 3
    minutes.chemin("spot", "BTC", "2019-03").unlink()
    with pytest.raises(OSError):
        minutes.telecharger(date(2027, 1, 2), lambda u: b"autre" if u.endswith("CHECKSUM") else brut)
