import pandas as pd
import pytest

from research import validate_grande_epreuve_2027_01 as v1
from research import validate_grande_epreuve_2027_01_v2 as v2
from research.labo.puissance_grande_epreuve import prix_inventes


@pytest.fixture
def pret(monkeypatch, tmp_path):
    for module, nom, valeur in v2.reglages():
        monkeypatch.setattr(module, nom, valeur)
    monkeypatch.setattr(v1, "GARDES", tmp_path / "gardes")
    monkeypatch.setattr(v1, "SORTIE", tmp_path / "r.csv")
    return tmp_path


def test_passage_complet_une_seule_fois(pret, monkeypatch, capsys):
    """Script entier sur prix inventés, avec un registre à part : verdict écrit, deuxième passage refusé."""
    registre, journal, cimetiere = v1.HypothesisRegistry, v1.ResearchLog, v1.Graveyard
    monkeypatch.setattr(v1, "ResearchLog", lambda: journal(pret / "log.jsonl"))
    monkeypatch.setattr(v1, "HypothesisRegistry", lambda research_log: registre(pret / "h.json", research_log))
    monkeypatch.setattr(v1, "Graveyard", lambda research_log: cimetiere(pret / "g.json", research_log))
    monkeypatch.setattr(v1, "TIRAGES", 500)
    prix = {m: d for m, d in prix_inventes(2, noms=("DOT", "LINK")).items()}
    assert prix["DOT"].index[-1] == pd.Timestamp("2026-11-30 23:00")
    monkeypatch.setattr(v1.base, "charger_tout", lambda: ("inventés", prix))
    v1.main()
    assert "VERDICT" in capsys.readouterr().out and len(pd.read_csv(pret / "r.csv")) == 60
    with pytest.raises(SystemExit, match="ne se refait pas"):
        v1.main()


def test_mois_et_annee_cachee(pret):
    assert v1.base.mois()[-1] == "2026-11"
    assert len(pd.date_range(v2.ANNEE, v2.FIN, freq="MS", inclusive="left")) == 12
    assert v2.build_hypothesis().is_complete() and v2.build_hypothesis().id == v2.ID
    with pytest.raises(v1.base.Panne):
        v2.dernier_mois_complet({"DOT": prix_inventes(1, noms=("DOT",))["DOT"][:"2026-10-31 23:00"]})


def test_version_1_intacte():
    assert (v1.ID, v1.ANNEE, v1.base.FIN) == ("grande_epreuve_2027_01", "2026-01-01", "2027-01-01")
