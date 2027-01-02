import csv
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("sklearn")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "societe" / "robot"))
import conditions_pc
from research import validate_grande_epreuve_2027_01_v4 as v4
from research.labo import conditions
from research.labo import epreuve_groupee as eg
from research.labo.puissance_epreuves_groupees import monde
from research.labo.puissance_grande_epreuve import prix_inventes


def test_six_strategies_dont_le_jumeau_differe():
    s = v4.strategies()
    assert len(s) == 6 and v4.RETIREE not in {x.nom for x in s}
    h = v4.build_hypothesis()
    assert h.is_complete() and h.criteres_echec["strategies"] == 6 and "7" not in h.nom
    d = monde(1, 0.0, False, 0.0, ["DOT"])["DOT"]                # vraies mèches : meche_basse y achète
    for x in s:
        assert (eg.tenue(x, d) != eg.tenue(x, d, 24)).any(), x.nom


def test_etre_investi_dans_l_agitation_ne_suffit_pas():
    """Une règle qui n'achète QUE pendant l'agitation est égale à son témoin : il ne reste que ses frais, donc condition manquée."""
    prix = prix_inventes(2, hausse="vagues", noms=("DOT", "LINK"))
    s = eg.Strategie("agitee", lambda d: np.r_[conditions.agite(d)[1:], False] * 1.0)
    frais = eg.gains(s, prix, eg.COUT).loc[:"2025-11-30"].sum().sum() - eg.gains(s, prix, 0.0).loc[:"2025-11-30"].sum().sum()
    assert conditions.contre_deux_regimes(s, prix) == pytest.approx(frais * 100, abs=0.01) and frais < 0


def test_huit_poches():
    d = prix_inventes(3, noms=("DOT",))["DOT"]
    s = eg.Strategie("garder", lambda x: np.ones(len(x)))
    seule = eg.gains(s, {"DOT": d}, eg.COUT).sum().sum() * eg.POCHES
    assert conditions.huit_monnaies(s, {"DOT": d, "BSV": d}) == pytest.approx(seule / 8 * 100, abs=0.01)


def test_chaine_pc_une_seule_fois_et_seulement_si_recue(tmp_path):
    (tmp_path / "resultats").mkdir()
    nom, resultat = v4.strategies()[0].nom, tmp_path / "resultats" / f"{v4.ID}.csv"
    resultat.write_text(f"id,avis\n{nom},perd après frais\n", encoding="utf-8")
    assert conditions_pc.a_faire(tmp_path) == []
    resultat.write_text(f"id,avis\n{nom},REÇUE\n", encoding="utf-8")
    eg.garder(prix_inventes(4, noms=("DOT", "LINK")), tmp_path / "journal" / v4.ID)
    travail = conditions_pc.a_faire(tmp_path)
    conditions_pc.calculer(travail[0], tmp_path)
    lu = list(csv.DictReader((tmp_path / "resultats" / f"{v4.ID}_conditions.csv").open(encoding="utf-8")))
    assert lu[0]["id"] == nom and lu[0]["conditions"] and conditions_pc.a_faire(tmp_path) == []
