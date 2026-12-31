"""Chiffrage des retraits forcés : frais comptés, seuil exact, complément jamais reçu en avance. Aucun cours lu."""

import pytest

from research.labo.retraits_forces import compensation, gain, surcote_maximale, surcote_maximale_attente, tresorerie


def test_sans_surcote_ni_complement_on_perd_les_frais():
    assert compensation(650, 0) == pytest.approx(647 / 1.01)
    assert gain(650, 0, 0) == pytest.approx(647 / 1.01 - 650)


def test_surcote_maximale_donne_juste_trente_euros():
    for n in (1, 2, 3):
        s = surcote_maximale(650, 0.106, n)
        assert n * gain(650, s, 0.106) == pytest.approx(30)
        assert n * gain(650, s + 0.01, 0.106) < 30


def test_complement_recu_seulement_apres_le_delai():
    avec, sans = tresorerie(0.05, 0.2, 2, 4, 8), tresorerie(0.05, 0.0, 2, 4, 8)
    assert avec[:4] == pytest.approx(sans[:4])
    assert avec[4] > sans[4]


def test_attente_deux_operations_par_an_est_la_lecture_severe():
    s = surcote_maximale_attente(0.106, 2)
    assert min(tresorerie(s, 0.106, 2, 8, 12)) == pytest.approx(325)
    assert min(tresorerie(s + 0.005, 0.106, 2, 8, 12)) < 325
    assert s == pytest.approx(0.027, abs=0.001) and s < surcote_maximale_attente(0.106, 1)


def test_sans_complement_aucune_surcote_ne_rapporte():
    assert surcote_maximale(650, 0.0, 2) < 0
