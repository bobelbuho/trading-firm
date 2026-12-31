import csv
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "societe" / "robot"))
import usine


def marche(graine, rebond=0.0):
    i = pd.date_range(usine.CHARGE, usine.FIN, freq="h", inclusive="left")
    rng = np.random.default_rng(graine)
    r = rng.standard_t(4, len(i)) / 2**.5 * 0.007
    if rebond:
        for k in np.flatnonzero(r > 0.02):
            r[k + 2:k + 14] += rebond / 12
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[100, c[:-1]]
    return pd.DataFrame({"o": o, "h": np.maximum(o, c) * 1.002, "l": np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.012, len(i)))), "c": c,
                         "v": rng.lognormal(0, 1, len(i))}, index=i)


def activite(graine):
    i = pd.date_range("2017-06-01", "2020-12-31")
    rng = np.random.default_rng(100 + graine)
    x = lambda s: np.exp(np.cumsum(rng.normal(0, s, len(i))))
    return pd.DataFrame({"adr": 1e5 * x(0.05), "sol": 1e6 * x(0.002), "cap": 1e9 * x(0.04)}, index=i)


def reseau(graine):
    i = pd.date_range("2018-01-01", "2020-12-31")
    rng = np.random.default_rng(200 + graine)
    x = lambda: 1e4 * np.exp(rng.normal(0, 0.1, len(i)))
    return pd.DataFrame({"HashRate": 1e6 * np.exp(np.cumsum(rng.normal(0, 0.03, len(i)))), "FlowInExNtv": x(), "FlowOutExNtv": x()}, index=i)


def monde(rebond=0.0):
    return usine.enrichir({m: marche(k, rebond) for k, m in enumerate("ABCDE")}, {m: activite(k) for k, m in enumerate("ABCDE")},
                          {m: reseau(k) for k, m in enumerate("ABCDE")})


def test_catalogue_sans_doublon():
    noms = [usine.nom(f, p) for f, p in usine.CATALOGUE]
    assert len(noms) == len(set(noms)) and len(noms) >= 100


@pytest.mark.parametrize("f, p", {f: (f, p) for f, p in usine.CATALOGUE}.values(), ids=lambda x: getattr(x, "__name__", ""))
def test_aucune_famille_ne_voit_le_futur(f, p):
    d = monde()["B"].iloc[2000:8000]
    faux = d.copy()
    faux.iloc[5000:] *= 3
    a, b = np.asarray(f(d, *p), float)[:5000], np.asarray(f(faux, *p), float)[:5000]
    assert np.array_equal(a, b) and 0 <= a.min() and a.max() == 1


def test_comptes_exacts():
    d = marche(2)
    p = usine.essayer(lambda x: np.ones(len(x)), (), {"A": d})
    o = d.o[usine.DEBUT:]
    attendu = (o.iloc[1:].to_numpy() / o.iloc[:-1].to_numpy() - 1).sum()
    assert p["trades"] == 1 and p["net_an_pct"] == pytest.approx((attendu - usine.COUT) / (len(o) / 8766) * 100, abs=0.1)


def test_hasard_rejete_et_vrai_avantage_trouve():
    faux = monde()
    assert sum("CANDIDATE" in usine.essayer(f, p, faux)["avis"] for f, p in usine.CATALOGUE) <= 1
    vrai = {m: marche(k, 0.06) for k, m in enumerate("ABCDE")}
    assert "CANDIDATE" in usine.essayer(usine.hausse_brutale, (3, 24), vrai)["avis"]


def test_tour_compte_tout_ne_refait_rien_et_ne_demande_rien_apres_2020(tmp_path, monkeypatch):
    monkeypatch.setattr(usine, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(usine, "COPIE", tmp_path / "r")
    monkeypatch.setattr(usine, "CATALOGUE", usine.CATALOGUE[:5])
    monkeypatch.setattr(usine, "PAR_TOUR", 3)
    d = marche(3)
    t = d.index.astype("datetime64[ms]").astype("int64").to_numpy()
    fin, urls = int(pd.Timestamp("2021-01-01").timestamp() * 1000), []

    def lire(url):
        urls.append(url)
        assert int(url.split("endTime=")[1]) < fin
        k = int(np.searchsorted(t, int(url.split("startTime=")[1].split("&")[0])))
        return [[int(a), *map(str, b)] for a, b in zip(t[k:k + 1000], d[list("ohlcv")].to_numpy()[k:k + 1000])]
    assert usine.tour(lire).startswith("3 ")
    n = len(urls)
    assert usine.tour(lire).startswith("2 ") and usine.tour(lire) == "catalogue fini" and len(urls) == n
    lignes = list(csv.DictReader((tmp_path / "r" / "usine.csv").open(encoding="utf-8")))
    assert [x["essai"] for x in lignes] == list("12345") and len({x["id"] for x in lignes}) == 5
    (tmp_path / "v" / "usine.csv").unlink()                    # journal effacé : rien n'est refait ni perdu
    assert usine.tour(lire) == "catalogue fini"
    assert len((tmp_path / "v" / "usine.csv").read_text(encoding="utf-8").splitlines()) == 6


def test_activite_connue_avec_un_jour_entier_de_retard():
    prix, act = {m: marche(k) for k, m in enumerate("AB")}, {m: activite(k) for k, m in enumerate("AB")}
    vrai = usine.enrichir(prix, act)["A"]
    coupe = {m: a.copy() for m, a in act.items()}
    for a in coupe.values():
        a.loc["2019-06-10":] *= 7
    faux = usine.enrichir(prix, coupe)["A"]
    colonnes = [c for c in vrai if c[:4] in ("adr_", "sol_", "val_")]
    pareil = (vrai[colonnes] == faux[colonnes]).all(axis=1)
    assert len(colonnes) == 9 and vrai.loc[usine.DEBUT:, colonnes].notna().all().all()
    assert pareil[usine.DEBUT:"2019-06-11 23:00"].all() and not pareil["2019-06-12 00:00"]


def test_les_autres_ne_regardent_pas_le_futur():
    prix = {m: marche(k) for k, m in enumerate("ABC")}
    faux = {m: d.copy() for m, d in prix.items()}
    for d in faux.values():
        d.loc["2019-06-10":] *= 3
    a, b = (usine.enrichir(x, None)["A"].autres_72[:"2019-06-09"] for x in (prix, faux))
    assert a.equals(b)
    attendu = np.mean([prix[m].c.pct_change(72)["2019-06-01 05:00"] for m in "BC"])
    assert usine.enrichir(prix, None)["A"].autres_72["2019-06-01 05:00"] == pytest.approx(attendu)


def test_une_decision_par_semaine():
    m = monde()
    for f, p in usine.CATALOGUE:
        if "hebdo" in f.__code__.co_names:
            x = pd.Series(np.asarray(f(m["C"], *p), float), index=m["C"].index)
            bouge = x.index[x.diff().fillna(0) != 0]
            assert (len(bouge) > 5 or (f is usine.suiveuse and p[-1] == 5)) and set(bouge.dayofweek) <= {6} and set(bouge.hour) <= {23}


def source_activite(url, lues):
    a = activite(len(url))
    yield "time,AdrActCnt,AdrBalCnt,CapMrktCurUSD\n"
    for j, x in zip(a.index.strftime("%Y-%m-%d"), a.to_numpy()):
        yield f"{j},{x[0]},{x[1]},{x[2]}\n"
    for j in ("2021-01-01", "2021-01-02"):
        lues.append(j)
        yield f"{j},1,1,1\n"


def test_lecture_activite_arretee_en_2021(tmp_path, monkeypatch):
    monkeypatch.setattr(usine, "VIVANT", tmp_path)
    lues = []
    r = usine.charger_activite(lambda u: source_activite(u, lues))
    assert set(lues) == {"2021-01-01"} and all(str(a.index[-1].date()) == "2020-12-31" for a in r.values())
    assert usine.charger_activite(None)["BTC"].equals(r["BTC"])            # gardé, pas redemandé


def test_panne_activite_ne_bloque_pas_les_autres(tmp_path, monkeypatch):
    monkeypatch.setattr(usine, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(usine, "COPIE", tmp_path / "r")
    monkeypatch.setattr(usine, "charger", lambda lire: {m: marche(k) for k, m in enumerate(usine.MONNAIES)})
    monkeypatch.setattr(usine, "CATALOGUE", [(usine.adresses, (7, 0)), (usine.suiveuse, (24, 0))])

    def panne(url):
        raise OSError("panne")
    assert usine.tour(None, panne).startswith("1 ")
    with pytest.raises(OSError):
        usine.tour(None, panne)
    assert usine.tour(None, lambda u: source_activite(u, [])).startswith("1 ")
    assert usine.tour(None, panne) == "catalogue fini"


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """Un faux PC : une stratégie essayée, les prix d'une monnaie et son usage."""
    monkeypatch.setattr(usine, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(usine, "COPIE", tmp_path / "r")
    (tmp_path / "v" / "prix_tri").mkdir(parents=True)
    (tmp_path / "v" / "usine.csv").write_text(f"essai,id\n1,{usine.nom(*usine.CATALOGUE[0])}\n", encoding="utf-8")
    (tmp_path / "v" / "prix_tri" / "BTC.csv").write_bytes(b",o,h,l,c,v\r\n1,2,3,4,5,6\r\n")
    (tmp_path / "v" / "prix_tri" / "BTC_activite.csv").write_bytes(b"jour,adr,sol,cap\n2018-01-01,1,2,3\n")
    return tmp_path


def test_rapport_avancement_et_prix_gardes(pc):
    e = usine.rapporter()
    assert (e["essais_comptes"], e["restantes"], e["panne"]) == (1, len(usine.CATALOGUE) - 1, None)
    assert e["prix"]["BTC"]["lignes"] == 1 and e["prix"]["BTC"]["copie_conforme"]
    assert gzip.decompress((pc / "r" / "prix_tri_BTC.csv.gz").read_bytes()) == b",o,h,l,c,v\n1,2,3,4,5,6\n"
    assert "empreinte" in e["prix"]["BTC_activite"]
    assert sorted(x.name for x in (pc / "r").iterdir()) == ["prix_tri_BTC.csv.gz", "usine_etat.json"]    # usage non copié
    assert json.loads((pc / "r" / "usine_etat.json").read_text(encoding="utf-8")) == e


def test_rapport_inchange_non_reecrit(pc, monkeypatch):
    usine.rapporter()
    monkeypatch.setattr(usine, "deposer", lambda *a: pytest.fail("réécrit sans raison"))
    usine.rapporter()


def test_prix_modifies_signales_sans_remplacer_la_copie(pc):
    usine.rapporter()
    avant = (pc / "r" / "prix_tri_BTC.csv.gz").read_bytes()
    (pc / "v" / "prix_tri" / "BTC.csv").write_bytes(b",o,h,l,c,v\n1,2,3,4,5,7\n")
    assert usine.rapporter()["prix"]["BTC"]["copie_conforme"] is False
    assert (pc / "r" / "prix_tri_BTC.csv.gz").read_bytes() == avant


def test_panne_visible_sans_nom_d_utilisateur(pc):
    win = r"C:\Users\Jean Dupont\bacame\x.csv"
    for e in (PermissionError(13, "refusé", win), OSError(win), OSError("/home/dupont/x.csv"), OSError(r"\\serveur\Dupont\x")):
        assert "upont" not in usine.sans_chemin(str(e)) and "<chemin>" in usine.sans_chemin(str(e))
    assert usine.sans_chemin("BTC : 3 heures sur 23424") == "BTC : 3 heures sur 23424"
    (pc / "v" / "usine_erreur.txt").write_text(f"mardi OSError {win}", encoding="utf-8")
    assert usine.rapporter()["panne"] == "mardi OSError <chemin>"


def test_sans_risque_rapporte_la_panne_et_ne_casse_jamais_le_robot(pc, monkeypatch):
    monkeypatch.setattr(usine.sys, "platform", "win32")

    def rate(*a):
        raise OSError("source en panne")
    monkeypatch.setattr(usine, "tour", rate)
    usine.sans_risque()
    assert "source en panne" in json.loads((pc / "r" / "usine_etat.json").read_text(encoding="utf-8"))["panne"]
    monkeypatch.setattr(usine, "tour", lambda: pytest.fail("réessayé avant une heure"))
    monkeypatch.setattr(usine, "rapporter", rate)
    usine.sans_risque()


def test_panne_effacee_apres_un_tour_reussi(pc, monkeypatch):
    panne = pc / "v" / "usine_erreur.txt"
    panne.write_text("ancienne", encoding="utf-8")
    usine.os.utime(panne, (0, 0))
    monkeypatch.setattr(usine, "tour", lambda: "ok")
    usine.essayer_un_tour()
    assert not panne.exists() and usine.rapporter()["panne"] is None


def test_reseau_connu_avec_un_jour_entier_de_retard_et_absent_sans_donnee():
    prix, res = {m: marche(k) for k, m in enumerate("AB")}, {"A": reseau(0)}
    vrai = usine.enrichir(prix, None, res)
    coupe = res["A"].copy()
    coupe.loc["2019-06-10":] *= [7, 7, 9]
    faux = usine.enrichir(prix, None, {"A": coupe})
    colonnes = [c for c in vrai["A"] if c.startswith(("calcul_", "sortie_"))]
    pareil = (vrai["A"][colonnes] == faux["A"][colonnes]).all(axis=1)
    assert len(colonnes) == 7 and vrai["A"].loc[usine.DEBUT:, colonnes].notna().all().all()
    assert pareil[usine.DEBUT:"2019-06-11 23:00"].all() and not pareil["2019-06-12 00:00"]
    for f, p in usine.CATALOGUE:
        if f in usine.SUR_RESEAU:
            assert np.asarray(f(vrai["B"], *p)).sum() == 0 < np.asarray(f(vrai["A"], *p)).sum()


def test_sens_des_regles_de_risque():
    """Une monnaie agitée puis calme est achetée pendant le calme ; beaucoup de sorties des plateformes déclenche l'achat."""
    d = marche(4)
    r = d.c.pct_change().fillna(0).to_numpy().copy()
    r[8000:10000] *= 5
    d = d.assign(c=100 * np.cumprod(1 + r))
    x = np.asarray(usine.periode_calme(d, 7, 50))
    assert x[8400:9000].mean() < 0.1 < 0.9 < x[10400:11500].mean()
    a = reseau(1).assign(FlowOutExNtv=1.0, FlowInExNtv=2.0)
    a.loc["2019-06-01":, "FlowOutExNtv"] = 3.0
    e = usine.enrichir({"A": d}, None, {"A": a})["A"]
    x = pd.Series(np.asarray(usine.sorties_des_plateformes(e, 7, 0)), index=e.index)
    assert x[:"2019-06-01"].sum() == 0 and x["2019-06-20":].all()


def test_lecture_reseau_arretee_en_2021_et_panne_isolee(tmp_path, monkeypatch):
    monkeypatch.setattr(usine, "VIVANT", tmp_path / "v")
    monkeypatch.setattr(usine, "COPIE", tmp_path / "r")
    lues = []

    def source(url):
        a = reseau(1)
        yield "time,HashRate,FlowInExNtv,FlowOutExNtv\n"
        for j, x in zip(a.index.strftime("%Y-%m-%d"), a.to_numpy()):
            yield f"{j},{x[0]},{x[1]},{x[2]}\n"
        for j in ("2021-01-01", "2021-01-02"):
            lues.append(j)
            yield f"{j},1,1,1\n"
    monkeypatch.setattr(usine, "charger", lambda lire: {m: marche(k) for k, m in enumerate(usine.MONNAIES)})
    monkeypatch.setattr(usine, "CATALOGUE", [(usine.mineurs, (7, 28)), (usine.periode_calme, (7, 50))])

    def panne(url):
        raise OSError("panne")
    assert usine.tour(None, panne).startswith("1 ")
    assert usine.tour(None, source).startswith("1 ") and set(lues) == {"2021-01-01"}
    assert usine.tour(None, panne) == "catalogue fini"
    assert usine.charger_reseau(None)["LTC"].columns.tolist() == ["HashRate"]
    assert "empreinte" in usine.garder_prix()["BTC_reseau"]
    assert not list((tmp_path / "r").glob("*reseau*"))
