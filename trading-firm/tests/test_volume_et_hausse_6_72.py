import io
import json
import urllib.error
import zipfile

import numpy as np
import pandas as pd
import pytest

from research import validate_volume_et_hausse_6_72 as ep


def monde(graine=0, bonus=0.0, debut="2020-12-01", jours=900, financement=0.0):
    """Prix inventés : agitation par vagues, volume qui suit l'agitation, pics de volume rares. bonus = hausse totale des 72 h d'après."""
    rng = np.random.default_rng(graine)
    index = pd.date_range(debut, periods=jours * 24, freq="h")
    n = len(index)
    vague = np.exp(pd.Series(rng.normal(0, 0.05, n)).ewm(halflife=200).mean().to_numpy() * 10)
    r, pic = rng.normal(0, 0.008, n) * vague, rng.random(n) < 1 / 300
    v = 1000 * vague * rng.lognormal(0, 0.4, n) * np.where(pic, 15, 1)
    if bonus:
        for i in np.flatnonzero(pic & (r > 0)):
            r[i + 2:i + 74] += bonus / 72                      # seulement après l'achat
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[100, c[:-1]]
    d = pd.DataFrame({"o": o, "h": np.maximum(o, c) * 1.001, "l": np.minimum(o, c) * 0.999, "c": c, "v": v}, index=index)
    return d.assign(f=financement)


def test_liste_et_regle_figees():
    assert len(set(ep.MONNAIES)) == 15 and not set(ep.MONNAIES) & {"BTC", "ETH", "XRP", "LTC", "ADA", "BCH", "XLM", "XEM", "DASH", "IOTA", "WBTC"}
    assert (ep.VOLUME, ep.DUREE, ep.COUT, ep.FINANCEMENT, ep.ESSAIS) == (6, 72, 0.0007, 0.15, 29)
    assert ep.build_hypothesis().is_complete()


def test_trades_refaits_heure_par_heure():
    """Même règle réécrite sans pandas ni usine, avec un financement qui change de signe."""
    d = monde(3, jours=300)
    d["f"] = np.where(d.index.hour % 8 == 0, np.sin(np.arange(len(d))) * 0.001, 0.0)
    o, c, v, f = (d[k].tolist() for k in "ocvf")
    attendus, fin, entree = [], -1, None
    for i in range(len(d)):
        if i >= 168 and v[i] > 6 * sum(v[i - 168:i]) / 168 and c[i] > o[i]:
            fin = i + 72                                       # dernière heure tenue
        voulu = i < fin and d.index[i] >= pd.Timestamp(ep.DEBUT)
        if voulu and entree is None and i + 1 < len(d):
            entree = i + 1
        if entree is not None and i >= entree and not voulu and i + 1 < len(d):
            paye = sum(f[k] * o[k] for k in range(entree, i + 1))
            attendus.append((o[i + 1] - o[entree] - paye - 0.0007 * (o[entree] + o[i + 1])) / o[entree])
            entree = None
    if entree is not None:
        paye = sum(f[k] * o[k] for k in range(entree, len(d)))
        attendus.append((c[-1] - o[entree] - paye - 0.0007 * (o[entree] + c[-1])) / o[entree])
    obtenus = ep.trades({"DOT": d})["net"].to_numpy()
    assert len(attendus) == 10
    np.testing.assert_allclose(obtenus, attendus, atol=1e-12)


def test_aucune_donnee_du_futur():
    d = monde(4, jours=400)
    coupe = pd.Timestamp("2021-08-01")
    abime = d.copy()
    abime.loc[coupe:, list("ohlcv")] *= np.random.default_rng(1).uniform(0.5, 9, (int((d.index >= coupe).sum()), 1))
    a, b = ep.trades({"DOT": d}), ep.trades({"DOT": abime})
    finis = a.entree + pd.to_timedelta(a.heures, "h") < coupe
    assert finis.sum() > 5
    pd.testing.assert_frame_equal(a[finis], b[:finis.sum()])


def test_hasard_rejete_vrai_suivi_accepte():
    noms = ep.MONNAIES[:8]
    assert ep.juger({m: monde(i) for i, m in enumerate(noms)})["echecs"]
    r = ep.juger({m: monde(i, bonus=0.12, jours=2200) for i, m in enumerate(noms)})
    assert not r["echecs"], r["echecs"]
    assert r["p_corrigee"] == round(min(1, r["p"] * 29), 4)


def test_portefeuille_et_trades_concordent():
    """Un trade finit par la même somme, à l'effet près de la taille gardée constante heure par heure."""
    d = monde(5, jours=700, financement=0.15 / 8766)
    net, _ = ep.portefeuille({"DOT": d})
    assert abs(net.sum() * 15 - ep.trades({"DOT": d})["net"].sum()) < 0.25
    assert ep.trades({"DOT": d}, 0.0014)["net"].mean() == pytest.approx(ep.trades({"DOT": d})["net"].mean() - 0.0014, abs=2e-4)


def test_contrat_retire_vendu_frais_comptes():
    d = monde(6, jours=300)
    a, n = ep.debuts(d)
    k = a[3] + 1 + 10
    t = ep.trades({"EOS": d[:k]}).iloc[-1]
    x = d.c.iloc[k - 1] / d.o.iloc[a[3] + 1]
    assert t.heures == 10 and t.net == pytest.approx(x - 1 - 0.0007 * (1 + x))


def test_trop_peu_de_trades_ou_rien():
    assert ep.juger({})["echecs"] and ep.juger({"DOT": monde(1, jours=90)})["echecs"]


def test_financement_reel_ou_quinze_pour_cent():
    index = pd.date_range("2021-01-01", periods=72, freq="h")
    taux = pd.Series(0.0002, index=index[:25:8])
    f = ep.financement(index, taux)
    assert f[0] == f[24] == 0.0002 and f[1] == f[31] == 0 and f[32] == f[71] == pytest.approx(0.15 / 8766)
    assert (ep.financement(index, taux[:0]) > 0).all()


# ---------- Chargement, avec un faux Binance ----------
def zippe(lignes, titres=None) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", "\n".join(",".join(map(str, l)) for l in ([titres] if titres else []) + lignes))
    return b.getvalue()


def faux_binance(prix: dict, trou=None, archive=True):
    par_mois = {(m, str(k)): d for m, x in prix.items() for k, d in x.groupby(x.index.to_period("M"))}

    def lire(url):
        if "data-api" in url:
            p = dict(x.split("=") for x in url.split("?")[1].split("&"))
            m = p["symbol"][:-4]
            if m not in prix:
                raise urllib.error.HTTPError(url, 400, "Invalid symbol", None, None)
            d = prix[m]
            d = d[(ms(d.index) >= int(p["startTime"])) & (ms(d.index) <= int(p["endTime"]))][:1000]
            return json.dumps([[int(t), *map(str, x)] for t, x in zip(ms(d.index), d[list("ohlcv")].to_numpy())]).encode()
        if not archive:
            raise urllib.error.URLError("bloqué")
        m, quand = url.split("/")[-1].split("USDT")[0], url[-11:-4]
        d = par_mois.get((m, quand))
        if d is None or url.split("/")[-1] == trou:
            return None
        recent = quand >= "2022-01"
        if "fundingRate" in url:
            return zippe([[int(t) + 3, 8, 0.0001] for t in ms(d.index[d.index.hour % 8 == 0])], ["calc_time", "funding_interval_hours", "last_funding_rate"])
        unite = 1000 if recent else 1
        lignes = [[int(t) * unite, *x, 0] for t, x in zip(ms(d.index), d[list("ohlcv")].to_numpy())]
        return zippe(lignes, ["open_time", "open", "high", "low", "close", "volume", "close_time"] if recent else None)
    return lire


def ms(index):
    return ((index - pd.Timestamp("1970-01-01")) // pd.Timedelta(milliseconds=1)).to_numpy()


@pytest.fixture
def court(monkeypatch):
    monkeypatch.setattr(ep, "FIN", "2022-03-01")
    jours = (pd.Timestamp("2022-03-01") - pd.Timestamp("2020-12-01")).days
    prix = {m: monde(i, jours=jours) for i, m in enumerate(ep.MONNAIES) if m not in ep.SANS_CONTRAT_POSSIBLE}
    prix["EOS"] = prix["EOS"][:"2021-06-10"]                   # contrat retiré en route
    prix["BSV"] = monde(99, debut="2021-09-15", jours=(pd.Timestamp("2022-03-01") - pd.Timestamp("2021-09-15")).days)
    return prix


def test_chargement_des_contrats(court):
    source, prix = ep.charger_tout(faux_binance(court))
    assert source == "contrats" and set(prix) == set(ep.MONNAIES) - {"LEO", "CRO", "CEL"}
    np.testing.assert_allclose(prix["BNB"][list("ohlcv")], court["BNB"][list("ohlcv")])
    assert prix["EOS"].index[-1] == court["EOS"].index[-1] and prix["BSV"].index[0] == pd.Timestamp("2021-09-15")
    assert set(np.unique(prix["DOT"].f)) == {0.0, 0.0001}


def test_secours_au_comptant_pour_tout_le_monde(court):
    source, prix = ep.charger_tout(faux_binance(court, archive=False))
    assert source == "comptant" and len(prix["BNB"]) == len(court["BNB"])
    assert all(np.allclose(d.f, 0.15 / 8766) for d in prix.values())


def test_mois_manquant_ou_monnaie_absente_annule(court):
    with pytest.raises(ep.Panne):
        ep.charger_tout(faux_binance(court, trou="DOTUSDT-1h-2021-05.zip"))
    with pytest.raises(ep.Panne):
        ep.charger_tout(faux_binance(court, trou="BNBUSDT-1h-2022-02.zip"))
    with pytest.raises(ep.Panne):
        ep.charger_tout(faux_binance({k: v for k, v in court.items() if k != "VET"}))


def test_passage_complet_une_seule_fois(court, monkeypatch, tmp_path, capsys):
    from research.hypotheses.graveyard import Graveyard
    from research.hypotheses.registry import HypothesisRegistry
    from research.reports.research_log import ResearchLog
    monkeypatch.setattr(ep, "ResearchLog", lambda: ResearchLog(tmp_path / "log.jsonl"))
    monkeypatch.setattr(ep, "HypothesisRegistry", lambda research_log: HypothesisRegistry(tmp_path / "h.json", research_log))
    monkeypatch.setattr(ep, "Graveyard", lambda research_log: Graveyard(tmp_path / "g.json", research_log))
    garder, charger = ep.garder, ep.charger_tout
    monkeypatch.setattr(ep, "garder", lambda s, p: garder(s, p, tmp_path / "prix", tmp_path / "trades.csv"))

    monkeypatch.setattr(ep, "OUVERTURE", ep.date(2999, 1, 1))
    with pytest.raises(SystemExit, match="Pas avant"):
        ep.main()
    assert not (tmp_path / "h.json").exists()
    monkeypatch.setattr(ep, "OUVERTURE", ep.date(2000, 1, 1))

    monkeypatch.setattr(ep, "charger_tout", lambda: charger(faux_binance(court, trou="DOTUSDT-1h-2021-05.zip")))
    with pytest.raises(SystemExit, match="rien n'a été consommé"):
        ep.main()
    assert json.loads((tmp_path / "h.json").read_text(encoding="utf-8"))[0]["statut"] == "PROPOSEE"

    monkeypatch.setattr(ep, "charger_tout", lambda: charger(faux_binance(court)))
    ep.main()
    assert "VERDICT : REJETÉE" in capsys.readouterr().out
    assert (tmp_path / "trades.csv").read_text().startswith("monnaie,entree,heures,net\n")
    with pytest.raises(SystemExit, match="ne se refait pas"):
        ep.main()
