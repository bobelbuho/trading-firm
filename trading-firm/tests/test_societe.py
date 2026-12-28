import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RACINE / "societe"))

import journee
import observation
import porte
from research.hypotheses.hypothesis import Statut


def prix_inventes(fin: str, n: int = 400) -> pd.Series:
    jours = pd.bdate_range(end=fin, periods=n)
    return pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(3).normal(0.0008, 0.01, n))), index=jours)


def test_porte_bloque_les_fichiers_sensibles():
    assert porte.bloquants(["trading-firm/config/settings.py", "trading-firm/brokers/x.py", "resultats/etat.json"])
    assert not porte.bloquants(["trading-firm/research/labo/idee.py", "societe/epreuves.json"])


def test_une_epreuve_jugee_ne_repasse_pas():
    e = [{"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "d"}]
    connus = {"a": Statut.REJETEE.value, "b": Statut.PROPOSEE.value, "c": Statut.VALIDEE.value}
    assert [x["id"] for x in journee.en_attente(e, connus)] == ["b", "d"]


def test_suivi_arrete_seulement_si_rejetee():
    assert not journee.suivre({journee.SUIVI: Statut.REJETEE.value})
    assert journee.suivre({journee.SUIVI: Statut.EN_TEST.value}) and journee.suivre({})


@pytest.mark.parametrize("statut, lance", [("REJETEE", False), ("EN_TEST", True)])
def test_la_journee_suit_ou_non(monkeypatch, statut, lance):
    commandes = []

    def faux_lancer(commande, *_, **__):
        commandes.append(commande)
        return True, '{"jours_suivis": 1}'

    monkeypatch.setattr(journee, "lancer", faux_lancer)
    monkeypatch.setattr(journee, "en_attente", lambda *_: [])
    monkeypatch.setattr(journee, "statuts", lambda: {journee.SUIVI: statut})
    etat = {"epreuves": {}, "erreurs": []}
    journee.travailler(etat)
    assert any("societe/observation.py" in c for c in commandes) is lance
    assert any("research/collecter_prix.py" in c for c in commandes) and not etat["erreurs"]
    assert ("arrêté" in etat["observation"]) is not lance


@pytest.mark.parametrize("script", ["../societe/porte.py", "main.py", "research/collecter_prix.py", "research/validate_absent.py"])
def test_seuls_les_scripts_d_epreuve_sont_lances(script):
    assert not journee.script_valide(script)


def test_script_d_epreuve_connu():
    assert journee.script_valide("research/validate_trois_baisses.py")


def test_bougie_du_jour_ignoree_avant_la_cloture():
    p = prix_inventes("2027-01-05")
    avant = observation.jours_termines(p, datetime(2027, 1, 5, 20, 0, tzinfo=timezone.utc))
    apres = observation.jours_termines(p, datetime(2027, 1, 5, 21, 47, tzinfo=timezone.utc))
    assert avant.index[-1] == pd.Timestamp("2027-01-04") and apres.index[-1] == pd.Timestamp("2027-01-05")


def test_suivi_jour_par_jour_egal_au_labo(tmp_path):
    from research.labo.strategies import FRAIS_CFD, h8_position
    from research.validate_trois_baisses import FINANCEMENT

    p, f = prix_inventes("2027-12-31", 700), tmp_path / "o.csv"
    for jour in p[observation.DEBUT.isoformat():].index:
        m = datetime(jour.year, jour.month, jour.day, 21, 47, tzinfo=timezone.utc)
        r = observation.mettre_a_jour(p[:jour], f, m)
    lignes = observation.lire(f)
    assert len(lignes) == r["jours_suivis"] == len(p[observation.DEBUT.isoformat():])
    assert r["entrees"] > 0 and r["jours_en_direct"] == len(lignes)
    voulu = h8_position(p)[observation.DEBUT.isoformat():]
    assert [int(l["position_voulue"]) for l in lignes] == voulu.astype(int).tolist()
    e = voulu.shift().fillna(0.0)
    duree = pd.Series(p.index, index=p.index).diff().dt.days[e.index]
    attendu = e * (p.pct_change()[e.index] - FINANCEMENT * duree / 365) - e.diff().abs().fillna(0) * FRAIS_CFD
    assert np.allclose([float(l["gain_net"]) for l in lignes], attendu, atol=2e-6)


def test_ligne_deja_ecrite_jamais_modifiee(tmp_path):
    p, f = prix_inventes("2027-01-05"), tmp_path / "o.csv"
    m = datetime(2027, 1, 5, 22, 0, tzinfo=timezone.utc)
    observation.mettre_a_jour(p, f, m)
    avant = f.read_bytes()
    observation.mettre_a_jour(p * 1.5, f, m)
    assert f.read_bytes() == avant
    assert observation.lire(f)[0]["type"] == "rattrape"


@pytest.mark.parametrize("ajout, ouvert", [
    ("ccxt>=4.5", True), ("quantstats", True), ("inconnu>=1", False), ("ccxt @ https://ailleurs.example/x.zip", False),
    ("--index-url https://ailleurs.example", False), ("git+https://github.com/x/y", False), ("ccxt>=4.5; import os", False),
])
def test_seuls_les_outils_approuves_passent(ajout, ouvert):
    avant = ["pandas>=2.2"]
    assert porte.ajouts_approuves(avant, avant + [ajout], ["ccxt", "quantstats"]) is ouvert
    assert not porte.ajouts_approuves(avant, [ajout], ["ccxt", "quantstats"])
