"""Prix inventés : la mesure achète au bon jour, compte les frais et refuse une offre qui ne paie pas."""

from datetime import date

import pytest

from research.labo.petits_porteurs import Offre, cours_d_achat, gain, par_an

OFFRE = Offre("X", "X", date(2025, 3, 25), date(2025, 4, 22), 12.0, 13.0)


def test_achat_apres_le_debut_jamais_avant():
    cours = {date(2025, 3, 21): 5.0, date(2025, 3, 28): 10.0, date(2025, 4, 4): 11.0}
    assert cours_d_achat(cours, OFFRE) == (date(2025, 3, 28), 10.0)


def test_cours_absent_ou_trop_tardif():
    assert cours_d_achat({}, OFFRE) is None
    assert cours_d_achat({date(2025, 4, 4): 11.0}, OFFRE) is None


def test_gain_avec_ecart_et_frais():
    n, g = gain(OFFRE, 10.0, 13.0)
    assert n == 64  # 647 / 10,10
    assert g == pytest.approx(64 * 2.9 - 3)


def test_plafond_de_100_actions():
    assert gain(OFFRE, 1.0, 13.0)[0] == 100


def test_pas_d_achat_si_l_offre_connue_ne_paie_pas():
    # La hausse future du prix (13) ne doit pas servir à décider.
    assert gain(OFFRE, 12.0, 13.0) == (0, 0.0)


def test_moyenne_compte_les_annees_vides():
    assert par_an({"X": 90.0}, (OFFRE,)) == pytest.approx(30.0)
