"""Mesure 2021-2023 des offres allemandes, sur des cours inventés."""

import csv
from datetime import date
from pathlib import Path

import pytest

from research.labo import petits_porteurs as pp
from research.labo import petits_porteurs_2021_2023 as suite


def test_seules_les_offres_avec_priorite_comptent():
    cours = {"ELG": {date(2021, 8, 13): 30.0}, "OSP2": {date(2022, 9, 9): 10.0}, "G24": {date(2021, 4, 1): 50.0}}
    m = suite.mesurer(cours)
    n = int(647 // 30.3)
    attendu = n * (39 - 30.3) - 3
    assert m["Elmos 2021"][3] == pytest.approx(attendu)
    assert suite.par_an(m) == pytest.approx(attendu / 3)
    assert suite.par_an(m, plafond=True) > suite.par_an(m) > suite.par_an(m, 4)


def test_cours_absent_non_mesure_et_ecart_remis():
    m = suite.mesurer({}, ecart=0.03)
    assert all(v is None for v in m.values()) and suite.par_an(m) == 0
    assert pp.ECART == 0.01


def test_un_ecart_plus_grand_reduit_le_gain():
    cours = {"ELG": {date(2021, 8, 13): 30.0}}
    assert suite.par_an(suite.mesurer(cours, 0.03)) < suite.par_an(suite.mesurer(cours))


def test_la_liste_figee_garde_ses_59_offres():
    with (Path(pp.__file__).parent / "offres_allemandes_2015_2023.csv").open(encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
    assert len(lignes) == 59
    assert sum(l["publication"][:4] in ("2021", "2022", "2023") for l in lignes) == 35
