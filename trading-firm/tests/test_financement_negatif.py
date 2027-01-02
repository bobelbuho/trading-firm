import csv
import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest

from research import validate_financement_negatif as ep
from research import validate_grande_epreuve_2027_01 as grande
from research import validate_volume_et_hausse_6_72 as base
from research.labo.puissance_financement_negatif import monde


@pytest.fixture(scope="module")
def x():
    return monde(1, nombre=40)


def test_liste_figee_sans_prix_reserves_ni_deja_lus():
    with ep.LISTE.open(encoding="utf-8", newline="") as f:
        tout = list(csv.DictReader(f))
    assert len(tout) == 600 and {int(l["rang"]) for l in tout} == set(range(1, 101))
    l = ep.liste()
    interdits = set(base.MONNAIES) | {"BTC", "ETH", "XRP", "LTC", "BCH", "ADA", "XLM", "XEM", "DASH", "IOTA"}            # lues ou réservées
    interdits |= {"DOGE", "SOL", "AVAX", "ETC", "FIL", "NEAR", "AAVE"}                                                    # nommées par l'étude
    assert not interdits & {c.removeprefix("1000") for c in l.contrat}
    assert (l.annee.value_counts() > 50).all() and sorted(l.annee.unique()) == list(range(2021, 2027))
    assert {"LUNA", "FTT"} <= set(l.contrat)                   # les mortes restent
    assert ep.build_hypothesis().is_complete()


def test_signal_refait_a_la_main(x):
    d = ep.decisions(x)
    l = {(a, c) for a, c in zip(*ep.liste()[["annee", "contrat"]].to_numpy().T)}
    f, vus = pd.DataFrame(x["f"], x["index"], x["noms"]), 0
    for j, c in enumerate(x["noms"][:6]):
        paie = f[c]
        somme = lambda e: paie[e - pd.Timedelta(hours=23):e].sum(min_count=1)                # ]veille 00:00, e 00:00]
        for e in range(200, len(d["jours"]) - 1, 37):
            jour = d["jours"][e]
            passe = np.array([somme(jour - pd.Timedelta(days=k)) for k in range(1, 181)])
            attendu = (jour.year, c) in l and jour.year >= 2021 and not np.isnan(paie[jour]) and np.sum(~np.isnan(passe)) >= 170 \
                and somme(jour) < 0 and somme(jour) <= np.nanquantile(passe, 0.05) and not np.isnan(x["o"][e * 24 + 1, j])
            pris = d["tenu"][e, j]
            assert pris == attendu or (attendu and d["tenu"][e].sum() == ep.POCHES), (c, jour)
            vus += attendu
    assert vus > 0
    assert d["tenu"].sum(1).max() <= ep.POCHES


def test_ne_voit_pas_le_futur(x):
    e = 1500
    abime = {k: v.copy() if isinstance(v, np.ndarray) else v for k, v in x.items()}
    h = e * 24 + 1                                             # tout change juste après le paiement de minuit
    abime["f"][h:] = -abime["f"][h:] * 3
    for k in "oc":
        abime[k][h:] *= 1.7
    abime["q"][h:] = 0
    a, b = ep.decisions(x), ep.decisions(ep.preparer(abime))
    assert (a["tenu"][:e + 1] == b["tenu"][:e + 1]).all() and (a["tenu"][e + 1:] != b["tenu"][e + 1:]).any()
    u, v = ep.portefeuille(x, a)[0], ep.portefeuille(ep.preparer(abime), b)[0]
    fin = a["jours"][e - 2]
    assert np.allclose(u[:fin], v[:fin])


def test_comptes_refaits_un_par_un(x):
    d = ep.decisions(x)
    net, _, par = ep.portefeuille(x, d)
    j = int(d["tenu"].sum(0).argmax())
    avant, total = 0, 0.0
    for e in range(len(d["jours"])):
        t = int(d["tenu"][e, j])
        if t:
            i = e * 24 + 1
            recu = sum(-x["f"][h, j] * x["o"][h, j] for h in range(i + 1, i + 25) if not np.isnan(x["f"][h, j]))
            vente = x["o"][i + 24, j] if not np.isnan(x["o"][i + 24, j]) else x["c"][:i + 24, j][~np.isnan(x["c"][:i + 24, j])][-1]
            total += (vente + recu) / x["o"][i, j] - 1
        total -= abs(t - avant) * ep.COUT
        avant = t
    assert par.iloc[:, j].sum() == pytest.approx(total / ep.POCHES, rel=1e-9)
    assert net.sum() == pytest.approx(par.to_numpy().sum())


def petit(o, f=None):
    """Un seul contrat, prix donnés heure par heure."""
    n = len(pd.date_range(ep.CHARGE, ep.FIN, freq="h", inclusive="left"))
    o = np.r_[o, np.full(n - len(o), np.nan)][:, None].astype(float)
    return ep.preparer({"o": o, "c": o.copy(), "q": o.copy(), "f": np.full((n, 1), np.nan) if f is None else f, "index": pd.date_range(ep.CHARGE, periods=n, freq="h"), "noms": ["A"]})


def test_cas_limites_du_gain():
    un = lambda x, i=0, h=24: float(ep.gains(x, np.array([i]), np.array([0]), h)[0])
    charge = ep.FINANCEMENT / 8766 * 24
    assert un(petit(np.full(100, 1.0))) == pytest.approx(-charge)                            # aucun paiement connu : 15 % par an
    assert un(petit(np.r_[np.ones(10), np.full(5, 0.2)])) == pytest.approx(-0.8 - charge)    # contrat retiré en chute : perte comptée
    assert un(petit(np.r_[np.ones(10), np.full(90, 100.0)])) == 0                            # changement d'unité : aucun gain
    assert un(petit(np.r_[np.ones(10), np.full(90, 0.01)])) < -0.98                          # dans l'autre sens, la perte reste
    f = np.full((len(pd.date_range(ep.CHARGE, ep.FIN, freq="h", inclusive="left")), 1), np.nan)
    f[0], f[8], f[24] = -0.01, -0.02, 0.005
    assert un(petit(np.ones(100), f)) == pytest.approx(0.015)   # celui de l'achat n'est pas touché


def test_jumeaux_et_durees(x):
    d = ep.decisions(x)
    a, j, n = ep.suites(d)
    assert n.sum() == d["tenu"].sum() and (n >= 1).all()
    c = ep.controler(x, d)
    attendu = ep.gains(x, a * 24 + 1, j, n * 24) - 2 * ep.COUT
    assert c["net_pct"] == pytest.approx(attendu.mean() * 100, abs=1e-3) and c["jumeau_apres_trades"] > 30


def test_dit_non_sans_achat():
    r = ep.juger(petit(np.ones(3000)))
    assert r["echecs"]


def test_decembre_absent_annule(x):
    with pytest.raises(ep.Panne, match="contrats trouvés"):
        ep.verifier(x)
    grand = {**x, "noms": x["noms"] * 2}
    ep.verifier(grand)
    k = x["index"].get_loc(pd.Timestamp("2026-12-01"))
    for cle, mot in (("c", "prix"), ("f", "financement")):
        y = {**grand, cle: x[cle].copy()}
        y[cle][k:] = np.nan
        with pytest.raises(ep.Panne, match=mot):
            ep.verifier(y)


def zippe(lignes, titres=None) -> bytes:
    b, t = io.BytesIO(), io.StringIO()
    csv.writer(t).writerows(([titres] if titres else []) + lignes)
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", t.getvalue())
    return b.getvalue()


def test_lecture_archive_et_secours(monkeypatch):
    l = pd.DataFrame({"annee": [2021, 2021], "contrat": ["ZEC", "1000SHIB"]})
    monkeypatch.setattr(ep, "liste", lambda: l)
    monkeypatch.setattr(ep, "verifier", lambda x: None)
    heures = pd.date_range("2020-12-01", "2021-01-31 23:00", freq="h")
    ms = lambda t: int(t.timestamp() * 1000)
    prix = {ms(t): 10 + i * 0.01 for i, t in enumerate(heures)}
    taux = {ms(t) + 4: -0.0001 * (1 + i % 3) for i, t in enumerate(heures[heures.hour % 8 == 0])}          # quelques ms de retard, comme en vrai

    def archive(url):
        m = url[-11:-4]
        if "ZEC" not in url or m not in ("2020-12", "2021-01"):
            return None
        dans = lambda t: str(pd.Timestamp(t, unit="ms"))[:7] == m
        if "fundingRate" in url:
            return zippe([[t, 8, r] for t, r in taux.items() if dans(t)], ["calc_time", "funding_interval_hours", "last_funding_rate"])
        return zippe([[t, p, p, p, p, 5, 0] for t, p in prix.items() if dans(t)])

    def bybit(url):
        if url.startswith(base.ARCHIVE):
            raise OSError("bloqué")
        q = dict(x.split("=") for x in url.split("?")[1].split("&"))
        if q["symbol"] == "SHIB1000USDT":
            return json.dumps({"retCode": 10001, "result": {}}).encode()
        if "kline" in url:
            lot = [[str(t), str(p), str(p), str(p), str(p), "5", "0"] for t, p in prix.items() if int(q["start"]) <= t <= int(q["end"])][::-1][:1000]
        else:
            lot = [{"fundingRate": str(r), "fundingRateTimestamp": str(t)} for t, r in taux.items() if int(q["startTime"]) <= t <= int(q["endTime"])][::-1][:200]
        return json.dumps({"retCode": 0, "result": {"list": lot}}).encode()

    (s1, a), (s2, b) = ep.charger_tout(archive), ep.charger_tout(bybit)
    assert (s1, s2) == ("binance", "bybit") and a["noms"] == b["noms"] == ["ZEC"]
    for k in "ocqf":
        assert np.allclose(a[k], b[k], equal_nan=True) and np.isfinite(a[k]).sum() == (len(heures) if k != "f" else len(taux))
    with pytest.raises(ep.Panne):
        ep.charger_tout(lambda url: (_ for _ in ()).throw(OSError()) if url.startswith(base.ARCHIVE) else b'{"retCode": 10006}')


def test_pas_avant_la_date(monkeypatch):
    class Hier(ep.date):
        @classmethod
        def today(cls):
            return cls(2027, 1, 4)
    monkeypatch.setattr(ep, "date", Hier)
    with pytest.raises(SystemExit, match="Pas avant"):
        ep.main()


def test_passage_unique_et_verdict_ecrit(monkeypatch, tmp_path, x):
    class Apres(ep.date):
        @classmethod
        def today(cls):
            return cls(2027, 1, 6)
    registre, note = {}, []

    class Registre:
        def __init__(self, **_): ...
        def get(self, i): return registre.get(i)
        def register(self, h): registre[h.id] = h
        def update_statut(self, i, s): registre[i].statut = s
    monkeypatch.setattr(ep, "date", Apres)
    monkeypatch.setattr(ep, "HypothesisRegistry", Registre)
    monkeypatch.setattr(ep, "ResearchLog", lambda: type("J", (), {"log": lambda s, *a: note.append(a)})())
    monkeypatch.setattr(ep, "Graveyard", lambda **_: type("C", (), {"bury": lambda s, *a: note.append(a)})())
    monkeypatch.setattr(ep, "charger_tout", lambda: ("binance", x))
    monkeypatch.setattr(ep.garder, "__defaults__", (tmp_path / "g", tmp_path / "t.csv"))
    ep.main()
    assert registre[ep.ID].statut in (ep.Statut.VALIDEE, ep.Statut.REJETEE) and note
    assert list(pd.read_csv(tmp_path / "t.csv").columns) == ["contrat", "achat", "jours", "net"]
    with pytest.raises(SystemExit, match="ne se refait pas"):
        ep.main()


def test_p_de_la_vague_8_avec_une_colonne():
    s = pd.Series(np.random.default_rng(2).normal(0, 1, 2190), pd.date_range("2021-01-01", periods=2190))
    s -= s.mean()
    assert 0.3 < ep.p_semaines(s) < 0.7 and ep.p_semaines(s + 0.2) < 0.01
    assert grande.TIRAGES == 10_000
