import pandas as pd
import pytest

from research import collecter_prix, garder_iota, resumer_volume_et_hausse
from research.validate_tendance_crypto_v2 import empreinte

SERIE = pd.Series([1.9234, 0.1, 0.123456], index=pd.date_range("2018-05-31", periods=3))
BONNE = empreinte(SERIE)


def interdit(_):
    raise AssertionError("aucun téléchargement attendu")


def panne(_):
    raise OSError("https://adresse/privee")


def test_prix_gardes_puis_plus_jamais_reecrits(tmp_path):
    f = tmp_path / "iota.csv"
    assert "3 jours gardés" in garder_iota.garder(f, lambda m: SERIE, BONNE)
    assert empreinte(garder_iota.relire(f)) == BONNE and f.read_text().startswith("jour,cloture_usdt\n2018-05-31,1.9234\n")
    avant = f.read_bytes()
    assert garder_iota.garder(f, interdit, BONNE) == "déjà gardé" and f.read_bytes() == avant
    assert list(tmp_path.iterdir()) == [f]


@pytest.mark.parametrize("source", [lambda m: SERIE * 1.01, lambda m: SERIE[:2], lambda m: SERIE[:0], panne])
def test_rien_n_est_ecrit_si_les_prix_different_ou_si_binance_est_en_panne(tmp_path, source):
    message = garder_iota.garder(tmp_path / "iota.csv", source, BONNE)
    assert message.startswith("non gardé") and "privee" not in message and not list(tmp_path.iterdir())


def test_un_fichier_retouche_est_signale_sans_etre_ecrase(tmp_path):
    f = tmp_path / "iota.csv"
    garder_iota.garder(f, lambda m: SERIE, BONNE)
    f.write_text(f.read_text().replace("1.9234", "2.9234"))
    avant = f.read_bytes()
    assert "MODIFIÉ" in garder_iota.garder(f, interdit, BONNE) and f.read_bytes() == avant


def test_l_empreinte_attendue_est_celle_publiee_par_le_pc():
    publie = garder_iota.SORTIE.parent / "epreuve_validate_tendance_crypto_v2_sources.txt"
    assert f"IOTA  Binance : 3132 jours, 2018-05-31 -> 2026-12-26, empreinte {garder_iota.EMPREINTE}" in publie.read_text(encoding="utf-8")


def test_la_collecte_annonce_iota_sur_sa_derniere_ligne(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(collecter_prix, "SORTIE", tmp_path / "prix.zip")
    monkeypatch.setattr(collecter_prix, "MARCHES", {"etf": ["SPY"]})
    monkeypatch.setattr(collecter_prix, "telecharger", lambda t: SERIE.to_frame("Close"))
    monkeypatch.setattr(garder_iota, "garder", lambda: "déjà gardé")
    monkeypatch.setattr(resumer_volume_et_hausse, "resumer", lambda: None)      # le test ne dépend pas du verdict sur le PC
    collecter_prix.main()
    assert capsys.readouterr().out.splitlines()[-1] == "1 marchés enregistrés dans prix.zip ; IOTA : déjà gardé"
    assert (tmp_path / "prix.zip").exists()
    monkeypatch.setattr(resumer_volume_et_hausse, "resumer", lambda: "15 monnaies publiées")
    collecter_prix.main()
    assert capsys.readouterr().out.splitlines()[-1].endswith("IOTA : déjà gardé ; résumé de l'épreuve : 15 monnaies publiées")
