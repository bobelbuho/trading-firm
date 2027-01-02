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


def test_prix_relus_du_disque_aucun_cadeau_au_vendeur(tmp_path):
    i = eg.pd.date_range("2020-12-01", eg.FIN, freq="h", inclusive="left")
    immobile = eg.pd.DataFrame({"o": 100.0, "h": 100.0, "l": 100.0, "c": 100.0, "v": 1.0, "f": eg.TAUX_INCONNU}, index=i)
    eg.garder({"DOT": immobile}, tmp_path)
    relu, vendeur = conditions.lire_prix(tmp_path), eg.Strategie("vendeur", lambda d: -np.ones(len(d)))
    assert (relu["DOT"].f == eg.TAUX_INCONNU).all()
    assert conditions.huit_monnaies(vendeur, relu) == conditions.huit_monnaies(vendeur, {"DOT": immobile}) == pytest.approx(-0.02, abs=0.005)
    connu = immobile.assign(f=0.0001)
    assert (conditions.reparer(connu).f == 0.0001).all()


def test_dix_classes_refuse_l_agitation_et_garde_un_vrai_avantage():
    noms = ["DOT", "LINK", "XMR", "TRX"]
    durs = monde(5, 1.2, True, 0.0, noms)
    agitee = eg.Strategie("agitee", lambda d: np.r_[conditions.agite(d)[1:], False] * 1.0)
    assert not conditions.contre_dix_classes(agitee, durs)["dix_classes_ok"]
    bons = monde(6, 0.0, False, 0.08, noms)
    x = conditions.contre_dix_classes(v4.strategies()[0], bons)
    assert x["dix_classes_ok"] and x["contre_dix_classes_pct"] > 0


def test_dix_classes_refait_en_boucle():
    """Autre écriture, sur une monnaie : même écart total."""
    d = monde(7, 0.0, False, 0.0, ["DOT"])["DOT"]
    s = v4.strategies()[0]
    pos, r = eg.tenue(s, d), eg.rendement(np.ones(len(d)), d)
    agit, examen = d.c.pct_change().rolling(24).std().shift(1).to_numpy(), np.flatnonzero((d.index >= eg.DEBUT) & (d.index < eg.ANNEE))
    ordre = examen[np.argsort(agit[examen], kind="stable")]
    n, temoin = len(ordre), 0.0
    for c in range(10):
        g = ordre[int(np.floor(c * n / 10)):int(np.floor((c + 1) * n / 10))]
        temoin += pos[g].mean() * r[g].sum()
    net = eg.gains(s, {"DOT": d}, eg.COUT).loc[:"2025-11-30"].sum().sum()
    assert conditions.contre_dix_classes(s, {"DOT": d})["contre_dix_classes_pct"] == pytest.approx((net - temoin / eg.POCHES) * 100, abs=0.011)
