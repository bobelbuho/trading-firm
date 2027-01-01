"""La liste des marchés de la tendance lente : aucun marché déjà lu, et un calcul de taille juste."""
import pytest

from research.collecter_prix import MARCHES
from research.labo import jouable_tendance_lente as j
from research.validate_trois_baisses import ETRANGER

DEJA_LUS = {"GC=F", "SI=F", "ES=F", "NQ=F", "^GSPC", "^NDX", "^DJI", "^RUT", "^IBEX", "^AEX", *ETRANGER.values(), *MARCHES["devises"], *MARCHES["crypto"]}


def test_liste_sans_doublon_ni_marche_deja_lu():
    M = j.marches()
    series = [m["serie_prix_zip"] for m in M]
    connues = {t for famille in MARCHES.values() for t in famille}
    assert len(M) == 16 == len(set(series)) == len({m["fonds_mesure"] for m in M})
    assert set(series) <= connues and not set(series) & DEJA_LUS
    assert not {m["fonds_mesure"] for m in M} & {"IEF", "GLD", "SLV", "SPY", "EFA", "EEM"}
    assert {m["marche"] for m in M} == set(j.AGITATION)


def test_marche_deja_lu_avant_2023_ne_compte_que_depuis_2023():
    assert {m["marche"] for m in j.marches() if m["compte_depuis"] == "2023"} == {
        "Pétrole WTI", "Gaz naturel", "Cuivre", "Obligations d'État US"}
    assert {m["compte_depuis"] for m in j.marches()} == {"2013", "2023"}


def test_taille_et_puissance():
    assert j.position(0.20, 10) == pytest.approx(32.5)
    assert j.position(0.02, 10) == pytest.approx(130)          # plafond de 2
    assert j.sharpe_requis(4) == pytest.approx(0.822, abs=0.001)
    assert j.puissance(0, 4) == pytest.approx(0.05)
