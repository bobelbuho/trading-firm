"""Un téléchargement de prix raté doit se lire dans la liste « erreurs » de etat.json."""

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "societe"))
import journee

ARRET = "Yahoo ne répond pas : collecte abandonnée, l'ancien prix.zip est gardé."


def passer(monkeypatch, reussi: bool, sortie: str) -> dict:
    """Une journée où seule la collecte des prix change. Rien n'est vraiment lancé."""
    def faux_lancer(commande, *_, **__):
        return (reussi, sortie) if "research/collecter_prix.py" in commande else (True, "")
    monkeypatch.setattr(journee, "lancer", faux_lancer)
    monkeypatch.setattr(journee, "en_attente", lambda *_: [])
    monkeypatch.setattr(journee, "statuts", lambda: {journee.SUIVI: "REJETEE"})
    etat = {"erreurs": [], "epreuves": {}}
    journee.travailler(etat)
    return etat


@pytest.mark.parametrize("reussi, sortie, cause", [
    (False, f"  SPY: délai dépassé\n{ARRET}", ARRET),
    (False, "arrêté après 30 minutes", "arrêté après 30 minutes"),
    (False, "", "aucune réponse"),
    (True, "", "aucune réponse"),
])
def test_prix_rates_dans_les_erreurs(monkeypatch, reussi, sortie, cause):
    etat = passer(monkeypatch, reussi, sortie)
    assert etat["prix"] == "échec"
    assert len(etat["erreurs"]) == 1 and etat["erreurs"][0].startswith("prix : ") and cause in etat["erreurs"][0]


def test_le_dossier_personnel_reste_cache(monkeypatch):
    dossier = str(journee.RACINE)
    etat = passer(monkeypatch, False, f"PermissionError: '{dossier}/prix.zip'")
    assert dossier not in etat["erreurs"][0] and "<projet>" in etat["erreurs"][0]


def test_prix_recus_aucune_erreur(monkeypatch):
    etat = passer(monkeypatch, True, "  SPY 8000 jours\n\n90 marchés enregistrés dans prix.zip")
    assert etat["prix"] == "90 marchés enregistrés dans prix.zip" and etat["erreurs"] == []
