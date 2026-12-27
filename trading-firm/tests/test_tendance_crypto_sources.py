import numpy as np
import pandas as pd
import pytest

from research import validate_tendance_crypto_v2 as epreuve
from research import validate_tendance_crypto_v2_sources as src
from tests.test_tendance_crypto import prix

PRIX = prix(4)
VIDE = pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def test_binance_page_par_page():
    jours = pd.date_range("2018-01-01", periods=2500)
    demandes = []

    def lire(url):
        debut = int(url.split("startTime=")[1])
        demandes.append(debut)
        lot = [t for t in jours if t.timestamp() * 1000 >= debut][:1000]
        return [[int(t.timestamp() * 1000), "0", "0", "0", str(i + 1.0), "0"] for i, t in enumerate(lot)]

    s = src.binance("IOTA", lire)
    assert len(s) == 2500 and len(demandes) == 3 and s.index.is_unique and s.index[-1] == jours[-1]


def test_iota_vient_de_binance_si_yahoo_est_vide():
    p = src.charger(lambda t: VIDE if "IOTA" in t else PRIX[t.split("-")[0]], lambda m: PRIX[m])
    assert list(p.columns) == epreuve.MONNAIES_V2 and np.allclose(p["IOTA"].iloc[:len(PRIX)], PRIX["IOTA"])


def test_une_monnaie_absente_annule_l_epreuve():
    with pytest.raises(SystemExit, match="Manque IOTA"):
        src.charger(lambda t: VIDE if "IOTA" in t else PRIX[t.split("-")[0]], lambda m: VIDE)


def test_serie_vide_ne_plante_plus():
    assert len(src.serie({})) == 0 and not src.complete(src.serie({}))
