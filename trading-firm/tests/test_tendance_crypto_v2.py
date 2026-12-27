import pandas as pd

from research.labo.tendance_crypto import DUREES_LENTES
from research.validate_tendance_crypto_v2 import ESSAIS, MONNAIES_V2, TICKERS, build_hypothesis, empreinte, juger
from tests.test_tendance_crypto import prix


def test_le_bitcoin_est_exclu():
    assert "BTC" not in MONNAIES_V2 and "BTC" not in TICKERS and len(TICKERS) == 9
    assert build_hypothesis().is_complete() and ESSAIS == 24


def test_le_hasard_echoue_presque_toujours():
    assert sum(not juger(prix(g)[MONNAIES_V2])["echecs"] for g in range(12)) <= 1


def test_une_vraie_tendance_est_reconnue_et_p_est_la_plus_severe():
    r = juger(prix(5, tendance=0.004)[MONNAIES_V2])
    assert not r["echecs"] and r["p"] == max(r["p_blocs"], r["p_simple"])


def test_empreinte_change_avec_les_prix():
    s = pd.Series([1.0, 2.0], index=pd.date_range("2024-01-01", periods=2))
    assert empreinte(s) == empreinte(s.copy()) != empreinte(s * 1.01)
