import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RACINE / "societe" / "robot"))
import robot_fictif as rf

@pytest.fixture(autouse=True)
def aucune_arretee(monkeypatch):
    monkeypatch.setattr(rf, "ARRETEES", {})


T0 = datetime(2027, 1, 4, tzinfo=timezone.utc)


def bougies(clotures, debut):
    o = [clotures[0], *clotures[:-1]]
    return [(debut + timedelta(hours=i), a, max(a, c), min(a, c), c) for i, (a, c) in enumerate(zip(o, clotures))]


def marche(b, prix=None):
    p = prix or b[-1][4]
    return {m: {"bougies": b, "achat": p, "vente": p} for m in rf.MONNAIES}


def calme(n=240):
    return list(100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.004, n))))


def seul(ordres, nom):
    return [o for o in ordres if o["poche"] == nom]


def test_chute_achat_stop_et_comptes_exacts():
    c = calme()
    c.append(c[-1] * 0.95)
    b = bougies(c, T0)
    fin = b[-1][0] + timedelta(hours=1, minutes=3)
    e = rf.neuf(fin)
    a = seul(rf.tour(e, marche(b), fin), "rebond_v1")
    assert [o["action"] for o in a] == ["ACHAT", "ACHAT"]
    p = e["poches"]["rebond_v1"]
    pos = dict(p["positions"]["BTC"])
    assert pos["cout"] <= rf.POCHE * rf.PART_MAX and p["especes"] >= 0
    bas = pos["stop"] * 0.99           # le prix a sauté SOUS le stop : on vend au vrai prix, pas au stop
    v = seul(rf.tour(e, marche(b, bas), fin + timedelta(minutes=5)), "rebond_v1")
    assert {o["raison"] for o in v} == {"stop"} and v[0]["prix"] == round(bas, 2)
    assert p["especes"] == pytest.approx(rf.POCHE + p["gain_trades"]) and p["gain_trades"] < 0


def test_un_signal_ne_sert_qu_une_fois_et_un_vieux_signal_est_perdu():
    c = calme()
    c.append(c[-1] * 0.95)
    b = bougies(c, T0)
    tard = b[-1][0] + timedelta(hours=2)
    e = rf.neuf(tard)
    assert not seul(rf.tour(e, marche(b), tard), "rebond_v1")
    e = rf.neuf(tard)
    tot = b[-1][0] + timedelta(hours=1, minutes=1)
    rf.tour(e, marche(b), tot)
    rf.vendre(e, "rebond_v1", "BTC", marche(b), "essai", tot)
    assert not seul(rf.tour(e, marche(b), tot + timedelta(minutes=5)), "rebond_v1")


def test_cassure_premiere_cloture_seulement():
    base = [100.0] * 240                                   # 10 jours pleins
    jour = [100, 101, 100.5, 102]                          # 0 h, 1 h, 2 h, 3 h : cassure à 3 h
    assert rf.cassure_v1("BTC", bougies(base + jour[:3], T0)) is None
    s = rf.cassure_v1("BTC", bougies(base + jour, T0))
    assert s["heures"] == 19 and s["stop_pct"] == pytest.approx(1 - 100 / 102)
    assert rf.cassure_v1("BTC", bougies(base + jour + [103], T0)) is None


def test_arret_de_securite_vend_tout_et_n_achete_plus():
    c = calme()
    b = bougies(c, T0)
    fin = b[-1][0] + timedelta(hours=1)
    e = rf.neuf(fin)
    for n in rf.STRATEGIES:
        rf.acheter(e, n, "BTC", marche(b), 300, "essai", fin, 0.9, 99)
    rf.tour(e, marche(b, c[-1] * 0.7), fin)
    assert e["arret"] and not any(e["poches"][n]["positions"] for n in rf.STRATEGIES)
    chute = bougies(c + [c[-1] * 0.95], T0)
    t = chute[-1][0] + timedelta(hours=1)
    assert not seul(rf.tour(e, marche(chute), t), "rebond_v1")


def test_perte_du_jour_et_pause():
    c = calme()
    b = bougies(c + [c[-1] * 0.95], T0)
    t = b[-1][0] + timedelta(hours=1)
    e = rf.neuf(t)
    e["jour"], e["valeur_debut_jour"] = t.date().isoformat(), 700.0
    assert not seul(rf.tour(e, marche(b), t), "rebond_v1")
    e = rf.neuf(t)
    e["poches"]["rebond_v1"].update(trades=30, gain_trades=-1.0)
    assert not seul(rf.tour(e, marche(b), t), "rebond_v1") and e["poches"]["rebond_v1"]["pause"]


def test_main_garde_l_etat_et_refuse_un_etat_casse(tmp_path, monkeypatch):
    monkeypatch.setattr(rf, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(rf, "COPIE", tmp_path / "r")
    monkeypatch.setattr(sys, "argv", ["robot"])
    m = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    monkeypatch.setattr(rf, "lire_marche", lambda t: marche(bougies(calme(), m - timedelta(hours=240))))
    assert rf.main() == 0 and rf.main() == 0
    r = json.loads((tmp_path / "r" / "robot_fictif.json").read_text(encoding="utf-8"))
    assert r["tours"] == 2 and r["argent_reel"] is False and "Argent fictif" in (tmp_path / "v" / "tableau.html").read_text(encoding="utf-8")

    def panne(t):
        raise OSError("coupé")
    monkeypatch.setattr(rf, "lire_marche", panne)
    assert rf.main() == 1 and "coupé" in json.loads((tmp_path / "v" / "etat.json").read_text(encoding="utf-8"))["derniere_erreur"]
    (tmp_path / "v" / "etat.json").write_text("{", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        rf.main()
    assert not (tmp_path / "v" / "verrou").exists()


def test_lecture_kraken(monkeypatch):
    t = datetime(2027, 1, 14, 12, 30, tzinfo=timezone.utc)
    h = int(datetime(2027, 1, 14, 12, tzinfo=timezone.utc).timestamp())
    ohlc = [[h - 3600, "99", "101", "98", "100", "1", "1", 1], [h, "100", "120", "100", "110", "1", "1", 1]]
    monkeypatch.setattr(rf.time, "sleep", lambda s: None)
    monkeypatch.setattr(rf, "demander", lambda c: {"XXBTZEUR": ohlc, "last": 1} if "OHLC" in c else {"X": {"a": ["100.1"], "b": ["100"]}})
    r = rf.lire_marche(t)
    assert len(r["BTC"]["bougies"]) == 1 and r["BTC"]["achat"] == 100.1      # la bougie en cours est jetée


def test_aucun_moyen_de_passer_un_ordre_reel():
    code = Path(rf.__file__).read_text(encoding="utf-8")
    assert code.count("https://") == 1 and rf.API.endswith("/0/public/")
    assert not any(x in code for x in ("/private", "API-Key", "API-Sign", "getenv", "environ", "dotenv", "brokers"))


def ventes(nom, bruts):
    """Trades de 100 € engagés, frais compris ; bruts = variation du prix en %."""
    r = []
    for x in bruts:
        recu = 100 / (1 + rf.FRAIS) * (1 + x / 100)
        r.append({"poche": nom, "action": "VENTE", "montant": recu * (1 - rf.FRAIS), "frais": recu * rf.FRAIS,
                  "gain_net": recu * (1 - rf.FRAIS) - 100})
    return r


@pytest.mark.parametrize("bruts, jours, avis", [
    ([3.0, 4.0] * 15, 89, "trop tôt"), ([3.0, 4.0] * 14, 200, "trop tôt"), ([-1.0, 0.5] * 15, 90, "perd même sans"),
    ([0.5, 1.5] * 15, 90, "gagne avant frais"), ([-20.0, 25.0] * 15, 90, "la chance"), ([3.0, 4.0] * 15, 90, "candidate")])
def test_jugement_automatique(bruts, jours, avis):
    o = ventes("rebond_v1", bruts) + ventes("hasard", [-1.0, 1.0] * 15)
    assert avis in rf.bilan(o, T0.isoformat(), T0 + timedelta(days=jours))["rebond_v1"]["avis"]


def test_jugement_pas_mieux_que_le_hasard():
    o = ventes("rebond_v1", [3.0, 4.0] * 15) + ventes("hasard", [5.0, 6.0] * 15)
    assert "hasard" in rf.bilan(o, T0.isoformat(), T0 + timedelta(days=90))["rebond_v1"]["avis"]


def test_temps_sans_surveillance():
    b = marche(bougies(calme(), T0))
    t = T0 + timedelta(days=10)
    e = rf.neuf(t)
    for m in (0, 5, 65, 70):
        rf.tour(e, b, t + timedelta(minutes=m))
    assert rf.resume(e, b, t)["minutes_sans_surveillance"] == 60


def test_une_regle_rejetee_n_achete_plus(monkeypatch):
    c = calme()
    b = bougies(c + [c[-1] * 0.95], T0)
    t = b[-1][0] + timedelta(hours=1)
    monkeypatch.setattr(rf, "ARRETEES", {"rebond_v1": "rejetée"})
    e = rf.neuf(t)
    assert not seul(rf.tour(e, marche(b), t), "rebond_v1") and e["poches"]["rebond_v1"]["pause"] == "rejetée"


@pytest.fixture
def robot(tmp_path, monkeypatch):
    """Un faux PC. Rend une fonction qui fait un tour (avec une panne si on la donne) et relit le fichier public."""
    monkeypatch.setattr(rf, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(rf, "COPIE", tmp_path / "r")
    monkeypatch.setattr(sys, "argv", ["robot"])
    debut = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=240)

    def un_tour(erreur=None):
        def lire(t):
            if erreur:
                raise erreur
            return marche(bougies(calme(), debut))
        monkeypatch.setattr(rf, "lire_marche", lire)
        rf.main()
        return json.loads((tmp_path / "r" / "robot_fictif_panne.json").read_text(encoding="utf-8"))
    un_tour.dossier = tmp_path
    return un_tour


def test_panne_de_prix_visible_puis_effacee(robot):
    assert robot() == {"panne": None, "depuis": None, "tours_rates": 0}
    un = robot(OSError("Kraken coupé"))
    deux = robot(OSError("Kraken coupé"))
    assert un["panne"] == "OSError : Kraken coupé" and un["depuis"] == deux["depuis"] and deux["tours_rates"] == 2
    assert robot() == {"panne": None, "depuis": None, "tours_rates": 2}      # la panne est finie, le compte reste


def test_robot_plante_visible_et_etat_non_touche(robot):
    robot()
    (robot.dossier / "v" / "etat.json").write_text("{", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        robot()
    note = json.loads((robot.dossier / "r" / "robot_fictif_panne.json").read_text(encoding="utf-8"))
    assert note["panne"].startswith("JSONDecodeError") and note["tours_rates"] == 1
    assert (robot.dossier / "v" / "etat.json").read_text(encoding="utf-8") == "{"


def test_panne_sans_nom_d_utilisateur(robot):
    note = robot(PermissionError(13, "refusé", r"C:\Users\Jean Dupont\x.csv"))
    etat = (robot.dossier / "v" / "etat.json").read_text(encoding="utf-8")
    assert "<chemin>" in note["panne"] and "Dupont" not in note["panne"] + etat


@pytest.mark.parametrize("contenu", ["{", "[]", "{}", '{"panne": null, "depuis": null, "tours_rates": null}'])
def test_note_illisible_refaite(robot, contenu):
    robot()
    (robot.dossier / "r" / "robot_fictif_panne.json").write_text(contenu, encoding="utf-8")
    assert robot()["tours_rates"] == 0


def test_note_impossible_ne_gene_pas_le_robot(robot, monkeypatch):
    robot()
    vrai = rf.ecrire

    def refuse(chemin, texte):
        if chemin.name == "robot_fictif_panne.json":
            raise PermissionError("refusé")
        vrai(chemin, texte)
    monkeypatch.setattr(rf, "ecrire", refuse)
    robot(OSError("coupé"))
    assert json.loads((robot.dossier / "v" / "etat.json").read_text(encoding="utf-8"))["derniere_erreur"].endswith("coupé")


def test_limites_accordees_par_bob():
    assert (rf.PERTE_JOUR, rf.BAISSE_MAX, rf.RISQUE_FAMILLE) == (0.01, 0.05, 0.005)
    assert set(rf.FAMILLES) == set(rf.STRATEGIES)


def _chute():
    c = calme()
    b = bougies(c + [c[-1] * 0.95], T0)
    return b, b[-1][0] + timedelta(hours=1, minutes=1)


def test_une_famille_partage_une_seule_limite(monkeypatch):
    b, t = _chute()
    monkeypatch.setattr(rf, "PART_MAX", 1.0)          # la taille n'est plus freinée que par le risque
    monkeypatch.setattr(rf, "RISQUE", 0.05)
    e = rf.neuf(t)
    ordres = seul(rf.tour(e, marche(b), t), "rebond_v1")
    assert len(ordres) == 1 and rf.risque_famille(e, rf.FAMILLES["rebond_v1"]) == pytest.approx(650 * 0.005, rel=1e-6)
    assert [(x["monnaie"], x["pourquoi"]) for x in e["rates_ouverts"]] == [("ETH", "limite de la famille")]
    pos = e["poches"]["rebond_v1"]["positions"]["BTC"]
    rf.tour(e, marche(b, pos["stop"]), t + timedelta(minutes=5))
    assert e["poches"]["rebond_v1"]["gain_trades"] == pytest.approx(-650 * 0.005, rel=1e-6)


def test_signal_rate_suivi_sans_toucher_au_portefeuille():
    b, t = _chute()
    e = rf.neuf(t)
    e["jour"], e["valeur_debut_jour"] = t.date().isoformat(), 660.0          # −1,5 % dans la journée
    assert not seul(rf.tour(e, marche(b), t), "rebond_v1")
    assert {x["pourquoi"] for x in e["rates_ouverts"]} == {"perte du jour"}
    avant = json.dumps(e["poches"])
    prix = b[-1][4]
    assert rf.suivre_rates(e, marche(b, prix * 1.001), t + timedelta(hours=1)) == []
    finis = rf.suivre_rates(e, marche(b, prix * 1.05), t + timedelta(hours=24))
    assert len(finis) == 2 and finis[0]["net_pct"] == pytest.approx((1.05 * 0.992 / 1.008 - 1) * 100, abs=0.001)
    assert list(finis[0]) == rf.CHAMPS_RATES and not e["rates_ouverts"] and e["rates_finis"] == 2
    assert json.dumps(e["poches"]) == avant


def test_signal_vu_trop_tard_est_note(monkeypatch):
    b, t = _chute()
    e = rf.neuf(t)
    rf.tour(e, marche(b), t + timedelta(hours=1))
    assert {x["pourquoi"] for x in e["rates_ouverts"]} == {"vu trop tard"}
    monkeypatch.setattr(rf, "ARRETEES", {"rebond_v1": "rejetée"})      # une idée rejetée n'est plus suivie, même imaginée
    e = rf.neuf(t)
    rf.tour(e, marche(b), t)
    assert not e.get("rates_ouverts")


def test_ancien_etat_du_pc_accepte():
    b, t = _chute()
    e = rf.neuf(t)
    rf.acheter(e, "cassure_v1", "BTC", marche(b), 40, "essai", t, 0.02, 5)
    assert "rates_ouverts" not in e
    rf.suivre_rates(e, marche(b), t)
    rf.tour(e, marche(b), t)
    assert rf.resume(e, marche(b), t)["signaux_rates"]["finis"] == 0
