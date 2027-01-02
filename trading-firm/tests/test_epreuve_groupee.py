import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from research import validate_grande_epreuve_2027_01_v3 as grande
from research import validate_prevision_2027_01_v2 as prev
from research.labo import epreuve_groupee as eg
from research.labo.puissance_grande_epreuve import prix_inventes

HEURES = pd.date_range("2021-01-01", periods=8766, freq="h")


def plat(f):
    return pd.DataFrame({"o": 100.0, "h": 100.0, "l": 100.0, "c": 100.0, "v": 1.0, "f": f}, index=HEURES)


def fixe(signe):
    return eg.Strategie("fixe", lambda d: np.full(len(d), signe))


def an(signe, f):
    return eg.gains(fixe(signe), {"DOT": plat(f)}, 0.0).sum().sum() * eg.POCHES


def test_taux_inconnu_jamais_un_cadeau_au_vendeur():
    assert an(-1.0, eg.TAUX_INCONNU) == 0
    assert an(1.0, eg.TAUX_INCONNU) == pytest.approx(-0.15, abs=1e-3)
    assert an(-1.0, 0.0001) == pytest.approx(0.0001 * 8765) and an(1.0, 0.0001) == pytest.approx(-0.0001 * 8765)


def test_frais_des_deux_sens_et_sortie_forcee():
    for signe in (1.0, -1.0):
        assert eg.gains(fixe(signe), {"DOT": plat(0.0)}, 0.001).sum().sum() * eg.POCHES == pytest.approx(-0.002)
    assert eg.entrees(eg.Strategie("x", lambda d: np.resize([1.0, 1, -1, 0], len(d))), {"DOT": plat(0.0)}) == pytest.approx(8766 / 2, abs=2)


def test_jumeaux_decales_du_bon_cote():
    s = eg.Strategie("x", lambda d: (np.arange(len(d)) == 100) * 1.0)
    d = plat(0.0)
    assert [int(np.flatnonzero(eg.tenue(s, d, r))[0]) for r in (0, 1, 24, -24)] == [101, 102, 125, 77]


def test_grande_epreuve_sept_idees_sans_les_exclues():
    noms = [s.nom for s in grande.strategies()]
    assert len(noms) == 7 and not any(n.startswith(("bande_haute", "calme_puis", "volume_et_hausse")) for n in noms)
    choisies = {eg.v1.usine.nom(*x) for x in eg.v1.choisies()}
    assert set(noms) <= choisies
    assert grande.build_hypothesis().is_complete() and prev.build_hypothesis().is_complete()


def test_annee_cachee_reste_cachee_apres_un_echec():
    fiches = eg.examiner(prix_inventes(3, noms=("DOT", "LINK")), grande.strategies(), 32)
    assert all(x["cachee_net_pct"] is None for x in fiches if "cachée" not in x["avis"] and x["avis"] != "REÇUE")
    assert all(0 < x["p_ensemble"] <= 1 and x["p_corrigee"] >= x["p_ensemble"] for x in fiches)


def test_calcul_identique_au_premier_moteur_pour_un_achat():
    """Même règle à l'achat, vrai financement : mêmes gains que la version déjà vérifiée par le Contrôle."""
    prix = {m: d[:"2026-11-30 23:00"].assign(f=0.00001) for m, d in prix_inventes(4, noms=("DOT", "LINK")).items()}
    f, p = eg.v1.usine.cassure, (168, 72)
    ancien = eg.v1.gains(eg.v1.positions(f, p, prix), prix, 0.0007).sum().sum()
    assert eg.gains(grande.strategies()[0], prix, 0.0007).sum().sum() == pytest.approx(ancien)


def test_passage_unique_et_panne_sans_consommer(tmp_path, monkeypatch, capsys):
    registre, journal, cimetiere = eg.HypothesisRegistry, eg.ResearchLog, eg.Graveyard
    monkeypatch.setattr(eg, "ResearchLog", lambda: journal(tmp_path / "log.jsonl"))
    monkeypatch.setattr(eg, "HypothesisRegistry", lambda research_log: registre(tmp_path / "h.json", research_log))
    monkeypatch.setattr(eg, "Graveyard", lambda research_log: cimetiere(tmp_path / "g.json", research_log))
    monkeypatch.setattr(eg, "RACINE", tmp_path)

    def panne():
        raise eg.base.Panne("archive muette")
    with pytest.raises(SystemExit, match="rien n'a été consommé"):
        eg.passer(grande.build_hypothesis(), panne, 32)
    prix = prix_inventes(5, noms=("DOT",))
    eg.passer(grande.build_hypothesis(), lambda: (prix, grande.strategies()[:1]), 32)
    assert "VERDICT" in capsys.readouterr().out and (tmp_path / "resultats" / f"{grande.ID}.csv").exists()
    with pytest.raises(SystemExit, match="ne se refait pas"):
        eg.passer(grande.build_hypothesis(), panne, 32)
