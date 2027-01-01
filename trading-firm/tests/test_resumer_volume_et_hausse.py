import json

import numpy as np
import pandas as pd
import pytest

from research import resumer_volume_et_hausse as res
from research import validate_volume_et_hausse_6_72 as ep
from tests.test_volume_et_hausse_6_72 import monde


def statut(chemin, valeur):
    chemin.write_text(json.dumps([{"id": "autre", "statut": "REJETEE"}, {"id": ep.ID, "statut": valeur}]), encoding="utf-8")


@pytest.fixture
def pc(tmp_path, monkeypatch, capsys):
    """Un PC où l'épreuve vient de finir, sur des prix inventés. EOS s'arrête en route, CRO commence tard."""
    monkeypatch.setattr(ep, "FIN", "2022-03-01")
    prix = {m: monde(i, jours=455) for i, m in enumerate(("DOT", "BNB", "EOS"))}
    prix["EOS"] = prix["EOS"][:"2021-06-10 23:00"]
    prix["CRO"] = monde(9, debut="2021-09-01", jours=181)
    vrai = prix["DOT"].index < "2021-08-01"
    prix["DOT"]["f"] = np.where(vrai, np.where(prix["DOT"].index.hour % 8 == 0, 0.0001, 0.0), ep.FINANCEMENT / 8766)
    (tmp_path / "r").mkdir()
    ep.garder("contrats", prix, tmp_path / "g", tmp_path / "r" / f"trades_{ep.ID}.csv")
    (tmp_path / "r" / f"epreuve_validate_{ep.ID}.txt").write_text("Source des prix : contrats\n" + capsys.readouterr().out, encoding="utf-8")
    statut(tmp_path / "h.json", "REJETEE")
    return tmp_path, prix


def lancer(d):
    return res.resumer(d / "h.json", d / "r", d / "g")


def sorties(d):
    return sorted(x.name for x in (d / "r").iterdir() if x.name.startswith(("resume", "semaines")))


def test_rien_avant_le_verdict(pc):
    d, _ = pc
    statut(d / "h.json", "PROPOSEE")
    assert lancer(d) is None and not sorties(d)
    (d / "h.json").unlink()
    assert lancer(d) is None and not sorties(d)


def test_resume_dates_et_financement(pc):
    d, prix = pc
    assert lancer(d) == "4 monnaies publiées"
    a = pd.read_csv(d / "r" / f"resume_{ep.ID}.csv", index_col="monnaie")
    assert a.jusqu_au_bout.to_dict() == {"DOT": "oui", "BNB": "oui", "EOS": "non", "CRO": "oui"}
    assert a.loc["EOS", "fin"] == "2021-06-10 23:00:00" and a.loc["CRO", "debut"].startswith("2021-09-01")
    assert a.loc["DOT", "vrai_financement_pct"] == pytest.approx(212 / 424 * 100, abs=0.01)      # janvier à juillet 2021 sur 14 mois
    assert a.loc["BNB", "vrai_financement_pct"] == 100
    t = ep.trades(prix)
    assert a.trades.to_dict() == t.groupby("monnaie").size().to_dict()
    assert a.heures_tenues.to_dict() == t.groupby("monnaie").heures.sum().to_dict()
    dot = t[t.monnaie == "DOT"]
    connues = sum((pd.date_range(e, periods=n, freq="h") < "2021-08-01").sum() for e, n in zip(dot.entree, dot.heures))
    assert a.loc["DOT", "vrai_financement_heures_tenues_pct"] == pytest.approx(connues / dot.heures.sum() * 100, abs=0.01)


def test_semaines_redonnent_la_p_de_l_epreuve(pc):
    d, prix = pc
    lancer(d)
    s = pd.read_csv(d / "r" / f"semaines_{ep.ID}.csv", index_col=0)
    net, ecart = ep.portefeuille(prix)
    assert list(s) == ["DOT", "BNB", "EOS", "CRO", "total", "total_moins_exposition_constante"]
    np.testing.assert_allclose(s[list(prix)].sum(axis=1), s.total, atol=1e-7)
    assert s.total.sum() == pytest.approx(net.sum(), abs=1e-5)
    x = s.total_moins_exposition_constante
    assert 0.5 * ep.erfc(x.mean() / x.std() * len(x) ** 0.5 / 2 ** 0.5) == pytest.approx(ep.p_exposition(ecart), abs=1e-4)


def test_publie_une_seule_fois(pc):
    d, _ = pc
    lancer(d)
    avant = [(d / "r" / n).read_bytes() for n in sorties(d)]
    (d / "g" / "contrats_DOT.csv.gz").unlink()
    assert lancer(d) == "déjà publié" and [(d / "r" / n).read_bytes() for n in sorties(d)] == avant
    assert len(avant) == 2 and not list(d.rglob("*.tmp"))


def test_prix_changes_absents_ou_trades_differents_rien_n_est_publie(pc):
    d, prix = pc
    trades, bon = d / "r" / f"trades_{ep.ID}.csv", (d / "g" / "contrats_DOT.csv.gz").read_bytes()
    texte = trades.read_text()
    trades.write_text(texte + "DOT,2022-01-01 00:00:00,72,0.1\n")
    assert lancer(d).startswith("non publié") and "trades au lieu de" in lancer(d)
    trades.write_text(texte)
    (d / "g" / "contrats_DOT.csv.gz").write_bytes((d / "g" / "contrats_BNB.csv.gz").read_bytes())
    assert lancer(d) == "non publié (DOT, empreinte différente)"
    (d / "g" / "contrats_DOT.csv.gz").unlink()
    assert lancer(d) == "non publié (FileNotFoundError)"                # aucun dossier du PC dans le message
    (d / "r" / f"epreuve_validate_{ep.ID}.txt").write_text("arrêté après 40 minutes\n", encoding="utf-8")
    assert lancer(d) == "non publié (empreintes non publiées)" and not sorties(d)
    (d / "g" / "contrats_DOT.csv.gz").write_bytes(bon)


def test_aucun_prix_publie(pc):
    """Ni prix, ni volume, ni exposition constante par monnaie, qui permettrait de retrouver les prix."""
    d, _ = pc
    lancer(d)
    a, s = (pd.read_csv(d / "r" / n) for n in sorties(d))
    assert not set(a) & set("ohlcvf") and s.drop(columns=s.columns[0]).abs().max().max() < 0.5
    assert [c for c in s if "constante" in c] == ["total_moins_exposition_constante"]
