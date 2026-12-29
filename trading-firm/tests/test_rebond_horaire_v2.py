import gzip

import pandas as pd

from research import validate_rebond_horaire as base
from research import validate_rebond_horaire_v2 as ep
from tests.test_rebond_horaire import inventes


def test_le_bitcoin_deja_vu_ne_compte_pas():
    b = {"BTC": inventes(2, 1800), "ETH": inventes(3, 1800)}
    t = ep.achats(b)
    x = t[t.monnaie == "BTC"].entree
    assert not x.between("2024-07-01", "2026-08-31 23:00").any() and (x < "2024-07-01").any() and (x >= "2026-09-01").any()
    assert t[t.monnaie == "ETH"].entree.between("2024-07-01", "2026-08-31").any()
    abime = b["BTC"].copy()
    abime.loc["2024-08-01":"2026-07-01"] *= 3
    pd.testing.assert_frame_equal(ep.achats({"BTC": abime}), ep.achats({"BTC": b["BTC"]}))


def test_hasard_rejete_vrai_rebond_accepte():
    assert ep.juger({"BTC": inventes(2), "ETH": inventes(3)})["echecs"]
    vrai = ep.juger({"BTC": inventes(2, rebond=0.05), "ETH": inventes(3, rebond=0.05)})
    assert not vrai["echecs"] and vrai["p_corrigee"] == round(min(1, vrai["p"] * 28), 4)


def test_memes_criteres_sauf_le_hasard():
    avant, apres = base.build_hypothesis().criteres_echec, ep.build_hypothesis().criteres_echec
    assert set(avant) - set(apres) == {"hasard_battu_min"} and all(avant[k] == v for k, v in apres.items())


def test_prix_gardes(tmp_path):
    b = inventes(1, 5)
    ep.garder("BTC", b, tmp_path)
    lignes = gzip.decompress((tmp_path / "prix_horaires_BTC.csv.gz").read_bytes()).decode().splitlines()
    assert len(lignes) == len(b) + 1 and lignes[0] == ",o,h,l,c"
