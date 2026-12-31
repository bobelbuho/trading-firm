"""
Usine à tri : essaie toutes les stratégies du catalogue sur d'ANCIENS prix (07/2018 à 12/2020), sur le PC, sans clic.

C'est un tri, jamais une validation. 2021 et la suite ne sont NI téléchargés NI lus ici : ils servent à l'épreuve finale,
une seule candidate par semaine, après relecture du Contrôle. Chaque essai est compté dans resultats/usine.csv,
raté compris, et n'est jamais refait. Achat seulement, sans levier, frais du petit compte. Aucun ordre.
"""

import csv
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from math import erfc
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent.parent
VIVANT, COPIE = RACINE / "journal" / "robot", RACINE / "resultats"
API = "https://data-api.binance.vision/api/v3/klines"
ACTIVITE = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/{}.csv"     # Coin Metrics, usage non commercial
MONNAIES = ("BTC", "ETH", "XRP", "LTC", "ADA")
CHARGE, DEBUT, MILIEU, FIN = "2018-05-01", "2018-07-01", "2019-10-01", "2021-01-01"     # FIN exclue
COUT = 0.0082                   # par ordre : 0,80 % de frais et 0,02 % d'écart
PAR_TOUR = 60                   # Windows arrête un tour après 5 minutes
RESEAU = {"BTC": ("HashRate", "FlowInExNtv", "FlowOutExNtv"), "ETH": ("HashRate", "FlowInExNtv", "FlowOutExNtv"), "LTC": ("HashRate",)}
TRADES_MIN, P_MAX = 50, 0.01
CHAMPS = ["essai", "date", "id", "trades", "investi_pct", "sans_frais_an_pct", "net_an_pct", "net_1re_moitie_pct",
          "net_2e_moitie_pct", "p", "avis"]


# ---------- Familles : décision à la clôture i, avec les prix jusqu'à i seulement ----------
def _np():
    import numpy as np
    import pandas as pd
    return np, pd


def tenir(entree, sortie):
    """1 dès une entrée, 0 dès une sortie (la sortie gagne si les deux arrivent ensemble)."""
    np, pd = _np()
    x = np.where(sortie, 0.0, np.where(entree, 1.0, np.nan))
    return pd.Series(x).ffill().fillna(0).to_numpy()


def garder(entree, heures):
    np, pd = _np()
    return pd.Series(np.asarray(entree, float)).rolling(heures, min_periods=1).max().to_numpy()


def rsi(c, n):
    d = c.diff()
    h, b = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 * h / (h + b)


def ecarts(c, n=168):
    r = c.pct_change()
    return r / r.rolling(n).std().shift(1)


def elan(d, n, seuil):
    return d.c.pct_change(n) > seuil / 100


def moyennes(d, a, b):
    return d.c.rolling(a).mean() > d.c.rolling(b).mean()


def cassure(d, n, m):
    return tenir(d.c > d.h.rolling(n).max().shift(1), d.c < d.l.rolling(m).min().shift(1))


def survente(d, n, bas, haut):
    r = rsi(d.c, n)
    return tenir(r < bas, r > haut)


def bande_basse(d, n, k):
    m, s = d.c.rolling(n).mean(), d.c.rolling(n).std()
    return tenir(d.c < m - k * s, d.c >= m)


def bande_haute(d, n, k):
    m, s = d.c.rolling(n).mean(), d.c.rolling(n).std()
    return tenir(d.c > m + k * s, d.c <= m)


def hausse_brutale(d, k, heures):
    return garder(ecarts(d.c) > k, heures)


def heures_du_jour(d, debut, duree):
    # La position voulue à la clôture i vaut pour l'heure i+1, connue d'avance.
    return ((d.index.hour + 1 - debut) % 24) < duree


def jour_de_semaine(d, jour):
    _, pd = _np()
    return (d.index + pd.Timedelta(hours=1)).dayofweek == jour


def volume_et_hausse(d, k, heures):
    return garder((d.v > k * d.v.rolling(168).mean().shift(1)) & (d.c > d.o), heures)


def volume_et_baisse(d, k, heures):
    return garder((d.v > k * d.v.rolling(168).mean().shift(1)) & (d.c < d.o), heures)


def calme_puis_cassure(d, n, heures):
    large = (d.h.rolling(n).max() - d.l.rolling(n).min()) / d.c
    return garder((large.shift(1) < large.shift(1).rolling(720).quantile(0.2)) & (d.c > d.h.rolling(n).max().shift(1)), heures)


def creux_en_hausse(d, long, n, bas):
    r, m = rsi(d.c, n), d.c.rolling(long).mean()
    return tenir((d.c > m) & (r < bas), (r > 55) | (d.c < m))


def baisses_de_suite(d, n, heures):
    return garder((d.c < d.c.shift(1)).rolling(n).sum() == n, heures)


def macd(d, a, b, s):
    x = d.c.ewm(span=a, adjust=False).mean() - d.c.ewm(span=b, adjust=False).mean()
    return x > x.ewm(span=s, adjust=False).mean()


def meche_basse(d, k, heures):
    corps = (d.c - d.o).abs()
    bas = d[["o", "c"]].min(axis=1) - d.l
    return garder((bas > k * corps) & (bas / d.c > 2 * d.c.pct_change().rolling(168).std().shift(1)), heures)


# ---------- Vague du 30/12/2026 : une décision par semaine, pour payer peu de frais ----------
def hebdo(signal, d):
    """Décide le dimanche soir (clôture de 23 h UTC), puis ne change plus rien pendant une semaine."""
    _, pd = _np()
    x = pd.Series(signal, index=d.index).astype(float)
    return x.where((d.index.dayofweek == 6) & (d.index.hour == 23)).ffill().fillna(0)


def adresses(d, jours, seuil):
    """Plus de monde utilise la monnaie."""
    return hebdo(d[f"adr_{jours}"] > seuil / 100, d)


def detenteurs(d, jours, base):
    """Les adresses qui possèdent la monnaie augmentent plus vite que d'habitude."""
    return hebdo(d[f"sol_{jours}_{base}"] > 0, d)


def valeur(d, base, rang):
    """Beaucoup d'utilisateurs pour le prix de la monnaie, comparé à son propre passé."""
    return hebdo(d[f"val_{base}"] > rang / 100, d)


def usage_devant_prix(d, jours):
    return hebdo(d[f"adr_{jours}"] > d.c.pct_change(jours * 24), d)


def suiveuse(d, heures, seuil):
    """Les autres monnaies ont monté et celle-ci est en retard."""
    autres = d[f"autres_{heures}"]
    return hebdo((autres > seuil / 100) & (d.c.pct_change(heures) < autres), d)


SUR_ACTIVITE = (adresses, detenteurs, valeur, usage_devant_prix)


# ---------- Vague du 31/12/2026 : risque, attention et vendeurs forcés, toujours une décision par semaine ----------
def periode_calme(d, jours, rang):
    """La monnaie bouge peu, comparée à ses 90 derniers jours."""
    v = d.c.pct_change().rolling(jours * 24).std()
    return hebdo(v.rolling(90 * 24).rank(pct=True) < rang / 100, d)


def plus_calme_que_les_autres(d, jours):
    return hebdo(d.c.pct_change().rolling(jours * 24).std() < d[f"agitation_autres_{jours}"], d)


def peu_echangee(d, jours, seuil):
    """Volume des derniers jours sous celui des 30 jours d'avant : personne ne se dispute la monnaie."""
    jour = d.v.rolling(24).sum()
    avant, bruit = (getattr(jour.rolling(30 * 24), f)().shift(jours * 24) for f in ("mean", "std"))
    return hebdo((d.v.rolling(jours * 24).sum() / jours - avant) / bruit < -seuil, d)


def sans_gros_bond(d, jours, seuil):
    """Pas de grands sauts vers le haut récemment : la monnaie n'a pas l'air d'un billet de loterie."""
    return hebdo(d.c.pct_change().rolling(jours * 24).skew() < -seuil, d)


def mineurs(d, court, long):
    """La puissance de calcul remonte : les mineurs ne sont plus forcés de vendre. BTC, ETH et LTC seulement."""
    return hebdo(d[f"calcul_{court}_{long}"] > 0, d)


def sorties_des_plateformes(d, jours, base):
    """Plus de monnaie quitte les plateformes qu'il n'en arrive (base 0), ou plus que d'habitude. BTC et ETH seulement."""
    return hebdo(d[f"sortie_{jours}_{base}"] > 0, d)


SUR_RESEAU = (mineurs, sorties_des_plateformes)


# Tendances de 10 jours au plus : les tendances de 20 à 360 jours en crypto sont déjà REJETÉES (tendance_crypto_v2).
CATALOGUE = [(elan, (n, s)) for n in (6, 12, 24, 72, 168) for s in (0, 2, 5)]
CATALOGUE += [(moyennes, x) for x in ((6, 24), (12, 48), (24, 72), (24, 120), (48, 168), (72, 240))]
CATALOGUE += [(cassure, x) for x in ((12, 6), (24, 12), (48, 24), (72, 24), (120, 48), (168, 72), (240, 120))]
CATALOGUE += [(survente, (n, b, h)) for n in (6, 14, 24) for b in (15, 25, 30) for h in (50, 65)]
CATALOGUE += [(bande_basse, (n, k)) for n in (24, 72, 168) for k in (2, 2.5, 3)]
CATALOGUE += [(bande_haute, (n, k)) for n in (24, 72, 168) for k in (1, 2, 3)]
CATALOGUE += [(hausse_brutale, (k, h)) for k in (2, 3, 4) for h in (6, 24, 72)]
CATALOGUE += [(heures_du_jour, (d, n)) for d in (0, 4, 8, 12, 16, 20) for n in (6, 12)]
CATALOGUE += [(jour_de_semaine, (j,)) for j in range(7)]
CATALOGUE += [(f, (k, h)) for f in (volume_et_hausse, volume_et_baisse) for k in (3, 6) for h in (6, 24, 72)]
CATALOGUE += [(calme_puis_cassure, (n, h)) for n in (12, 24, 72) for h in (24, 72)]
CATALOGUE += [(creux_en_hausse, (m, 14, b)) for m in (72, 168, 240) for b in (30, 40)]
CATALOGUE += [(baisses_de_suite, (n, h)) for n in (4, 6, 8) for h in (6, 24)]
CATALOGUE += [(macd, x) for x in ((12, 26, 9), (24, 52, 18), (48, 104, 36))]
CATALOGUE += [(meche_basse, (k, h)) for k in (2, 4) for h in (6, 24, 72)]

CATALOGUE += [(adresses, (n, s)) for n in (7, 28) for s in (0, 10)]
CATALOGUE += [(detenteurs, (n, b)) for n in (7, 28) for b in (90, 180)]
CATALOGUE += [(valeur, (b, q)) for b in (90, 180) for q in (50, 70)]
CATALOGUE += [(usage_devant_prix, (n,)) for n in (28, 56)]
CATALOGUE += [(suiveuse, (n, s)) for n in (24, 72, 168) for s in (0, 5)]

CATALOGUE += [(periode_calme, (n, q)) for n in (7, 28) for q in (30, 50)]
CATALOGUE += [(plus_calme_que_les_autres, (n,)) for n in (3, 7)]
CATALOGUE += [(peu_echangee, (n, s)) for n in (1, 7) for s in (0, 0.5)]
CATALOGUE += [(sans_gros_bond, x) for x in ((7, 0), (7, 0.5), (28, 0))]
CATALOGUE += [(mineurs, x) for x in ((3, 14), (7, 14), (7, 28))]
CATALOGUE += [(sorties_des_plateformes, (n, b)) for n in (3, 7) for b in (0, 90)]


def nom(f, p) -> str:
    return f.__name__ + "_" + "_".join(str(x) for x in p)


# ---------- Mesure ----------
def essayer(f, p, prix: dict) -> dict:
    np, pd = _np()
    net, brut, ecart, trades, investi = [], [], [], 0, []
    for d in prix.values():
        voulu = np.nan_to_num(np.asarray(f(d, *p), float))
        pos = np.r_[0.0, voulu[:-1]]                          # décidé à la clôture, tenu dès l'ouverture suivante
        o = d.o.to_numpy()
        r = np.r_[o[1:] / o[:-1] - 1, 0.0]
        garde = d.index >= DEBUT
        pos = np.where(garde, pos, 0.0)
        ordres = np.abs(np.diff(pos, prepend=0.0))
        g = pos * r
        n = g - ordres * COUT
        trades += int(((np.diff(pos, prepend=0.0)) > 0).sum())
        investi.append(pos[garde].mean())
        for liste, x in ((net, n), (brut, g), (ecart, n - investi[-1] * r)):
            liste.append(pd.Series(x[garde], index=d.index[garde]))
    net, brut, ecart = (pd.concat(x, axis=1).mean(axis=1) for x in (net, brut, ecart))
    annees = len(net) / 8766
    s = ecart.resample("W").sum()
    t = s.mean() / s.std() * len(s) ** 0.5 if s.std() > 0 else 0.0
    m1, m2 = net[:pd.Timestamp(MILIEU) - pd.Timedelta(hours=1)].sum(), net[MILIEU:].sum()
    p_val = 0.5 * erfc(t / 2 ** 0.5)
    ok = trades >= TRADES_MIN and m1 > 0 and m2 > 0 and p_val < P_MAX
    avis = ("CANDIDATE à l'épreuve" if ok else "trop peu de trades" if trades < TRADES_MIN else
            "perd même sans frais" if brut.sum() <= 0 else "les frais mangent le gain" if net.sum() <= 0 else
            "gagne sur une moitié seulement" if min(m1, m2) <= 0 else "gain explicable par le marché ou la chance")
    pc = lambda x: round(float(x) * 100, 1)
    return {"id": nom(f, p), "trades": trades, "investi_pct": pc(np.mean(investi)), "sans_frais_an_pct": pc(brut.sum() / annees),
            "net_an_pct": pc(net.sum() / annees), "net_1re_moitie_pct": pc(m1), "net_2e_moitie_pct": pc(m2),
            "p": round(p_val, 5), "avis": avis}


# ---------- Prix et fichiers ----------
def lire_url(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bacame"}), timeout=30) as r:
        return json.loads(r.read())


def charger(lire=lire_url) -> dict:
    """Téléchargés une fois, gardés sur le PC. Aucune heure de 2021 ou après n'est demandée."""
    _, pd = _np()
    ms = lambda j: int(pd.Timestamp(j).timestamp() * 1000)
    prix, heures = {}, pd.date_range(CHARGE, FIN, freq="h", inclusive="left")
    for m in MONNAIES:
        chemin = VIVANT / "prix_tri" / f"{m}.csv"
        if not chemin.exists():
            lignes, debut = {}, ms(CHARGE)
            while debut < ms(FIN):
                lot = lire(f"{API}?symbol={m}USDT&interval=1h&limit=1000&startTime={debut}&endTime={ms(FIN) - 1}")
                if not lot:
                    break
                lignes |= {x[0]: [float(v) for v in x[1:6]] for x in lot if x[0] < ms(FIN)}
                debut = lot[-1][0] + 3_600_000
            if len(lignes) < 0.99 * len(heures):
                raise OSError(f"{m} : {len(lignes)} heures sur {len(heures)}")
            chemin.parent.mkdir(parents=True, exist_ok=True)
            tmp = chemin.with_suffix(".tmp")
            pd.DataFrame.from_dict(lignes, orient="index", columns=list("ohlcv")).to_csv(tmp)
            tmp.replace(chemin)
        d = pd.read_csv(chemin, index_col=0)
        d.index = pd.to_datetime(d.index, unit="ms")
        d = d.sort_index().reindex(heures)
        c = d.c.ffill()
        prix[m] = d.assign(c=c, o=d.o.fillna(c), h=d.h.fillna(c), l=d.l.fillna(c), v=d.v.fillna(0))
    return prix


def lire_lignes(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bacame"}), timeout=30) as r:
        yield from io.TextIOWrapper(r, encoding="utf-8", newline="")


def charger_activite(lire=lire_lignes) -> dict:
    """Usage de chaque monnaie, jour par jour. La lecture s'arrête à la première ligne de 2021."""
    _, pd = _np()
    sortie = {}
    for m in MONNAIES:
        chemin = VIVANT / "prix_tri" / f"{m}_activite.csv"
        if not chemin.exists():
            lignes, source = [], lire(ACTIVITE.format(m.lower()))
            for x in csv.DictReader(source):
                if x["time"][:10] >= FIN:
                    break
                if x["time"][:10] >= "2017-06-01":
                    lignes.append([x["time"][:10], x["AdrActCnt"], x["AdrBalCnt"], x["CapMrktCurUSD"]])
            a = pd.DataFrame(lignes, columns=["jour", "adr", "sol", "cap"]).set_index("jour").replace("", None)
            recent = a[a.index >= "2018-01-01"].dropna()
            if len(recent) < 0.99 * len(pd.date_range("2018-01-01", FIN, inclusive="left")):
                raise OSError(f"{m} : {len(recent)} jours d'activité seulement")
            chemin.parent.mkdir(parents=True, exist_ok=True)
            tmp = chemin.with_suffix(".tmp")
            a.to_csv(tmp)
            tmp.replace(chemin)
        a = pd.read_csv(chemin, index_col=0, parse_dates=True).astype(float)
        sortie[m] = a.reindex(pd.date_range(a.index[0], a.index[-1])).ffill()
    return sortie


def charger_reseau(lire=lire_lignes) -> dict:
    """Puissance de calcul et passages par les plateformes. Fichier à part : celui de l'usage, déjà sur le PC, ne change pas."""
    _, pd = _np()
    sortie = {}
    for m, voulues in RESEAU.items():
        chemin = VIVANT / "prix_tri" / f"{m}_reseau.csv"
        if not chemin.exists():
            lignes = []
            for x in csv.DictReader(lire(ACTIVITE.format(m.lower()))):
                if x["time"][:10] >= FIN:
                    break
                if x["time"][:10] >= "2018-01-01":
                    lignes.append([x["time"][:10]] + [x[c] for c in voulues])
            a = pd.DataFrame(lignes, columns=["jour", *voulues]).set_index("jour").replace("", None)
            if len(a.dropna()) < 0.99 * len(pd.date_range("2018-01-01", FIN, inclusive="left")):
                raise OSError(f"{m} : {len(a.dropna())} jours de réseau seulement")
            chemin.parent.mkdir(parents=True, exist_ok=True)
            tmp = chemin.with_suffix(".tmp")
            a.to_csv(tmp)
            tmp.replace(chemin)
        a = pd.read_csv(chemin, index_col=0, parse_dates=True).astype(float)
        sortie[m] = a.reindex(pd.date_range(a.index[0], a.index[-1])).ffill()
    return sortie


def signaux_reseau(a, index):
    """Connus avec un jour entier de retard, comme l'usage. Une monnaie sans la donnée n'est jamais achetée."""
    _, pd = _np()
    j = pd.DataFrame(index=pd.date_range("2018-01-01", FIN, inclusive="left") if a is None else a.index)
    vide = pd.Series(float("nan"), index=j.index)
    calcul = a.HashRate if a is not None else vide
    solde = a.FlowOutExNtv - a.FlowInExNtv if a is not None and "FlowInExNtv" in a else vide
    for c, l in ((3, 14), (7, 14), (7, 28)):
        j[f"calcul_{c}_{l}"] = calcul.rolling(c).mean() / calcul.rolling(l).mean() - 1
    for n in (3, 7):
        s = solde.rolling(n).sum()
        j[f"sortie_{n}_0"], j[f"sortie_{n}_90"] = s, s - s.rolling(90).median()
    j.index = j.index + pd.Timedelta(days=2)
    return {k: x.reindex(index, method="ffill") for k, x in j.items()}


def enrichir(prix: dict, activite: dict | None, reseau: dict | None = None) -> dict:
    """Ajoute à chaque monnaie ce que font les autres, et son usage connu avec un jour entier de retard."""
    _, pd = _np()
    sortie = {}
    for m, d in prix.items():
        plus = {f"autres_{n}": pd.concat([x.c.pct_change(n) for k, x in prix.items() if k != m], axis=1).mean(axis=1)
                for n in (24, 72, 168)} if len(prix) > 1 else {}
        if len(prix) > 1:
            plus |= {f"agitation_autres_{n}": pd.concat([x.c.pct_change().rolling(n * 24).std() for k, x in prix.items() if k != m],
                                                        axis=1).mean(axis=1) for n in (3, 7)}
        if reseau is not None:
            plus |= signaux_reseau(reseau.get(m), d.index)
        if activite:
            a, j = activite[m], {}
            adr = a.adr.rolling(7).mean()
            for n in (7, 28, 56):
                j[f"adr_{n}"] = adr.pct_change(n)
            for n in (7, 28):
                g = a.sol.pct_change(n)
                for b in (90, 180):
                    j[f"sol_{n}_{b}"] = g - g.rolling(b).median()
            for b in (90, 180):
                j[f"val_{b}"] = (adr / a.cap).rolling(b).rank(pct=True)
            j = pd.DataFrame(j)
            j.index = j.index + pd.Timedelta(days=2)           # le jour J finit à J+1 minuit, et sert à partir de J+2 minuit
            plus |= {k: x.reindex(d.index, method="ffill") for k, x in j.items()}
        sortie[m] = d.assign(**plus)
    return sortie


def tour(lire=lire_url, lire_activite=lire_lignes) -> str:
    fichier, copie = VIVANT / "usine.csv", COPIE / "usine.csv"
    # Compteur local effacé ou raccourci : on repart de la copie GitHub. Aucun essai ne disparaît.
    if copie.exists() and (not fichier.exists() or fichier.stat().st_size < copie.stat().st_size):
        VIVANT.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(copie.read_bytes().replace(b"\r\n", b"\n"))
    faits = list(csv.DictReader(fichier.open(encoding="utf-8", newline=""))) if fichier.exists() else []
    connus = {x["id"] for x in faits}
    reste = [(f, p) for f, p in CATALOGUE if nom(f, p) not in connus]
    if not reste:
        return "catalogue fini"
    prix, sources = charger(lire), []
    for familles, charger_source in ((SUR_ACTIVITE, charger_activite), (SUR_RESEAU, charger_reseau)):
        sources.append(None)
        if any(f in familles for f, _ in reste):
            try:
                sources[-1] = charger_source(lire_activite)
            except Exception:
                # Source en panne : les autres stratégies passent quand même, celles-ci attendent.
                reste = [(f, p) for f, p in reste if f not in familles]
                if not reste:
                    raise
    prix, reste = enrichir(prix, *sources), reste[:PAR_TOUR]
    VIVANT.mkdir(parents=True, exist_ok=True)
    jour, neufs = datetime.now(timezone.utc).date().isoformat(), []
    for i, (f, p) in enumerate(reste, len(faits) + 1):
        neufs.append({"essai": i, "date": jour} | essayer(f, p, prix))
    with fichier.open("a", encoding="utf-8", newline="") as sortie:
        w = csv.DictWriter(sortie, CHAMPS, lineterminator="\n")
        if not faits:
            w.writeheader()
        w.writerows(neufs)
    COPIE.mkdir(exist_ok=True)
    copie.write_bytes(fichier.read_bytes())
    return f"{len(neufs)} stratégies essayées"


def sans_chemin(texte: str) -> str:
    """Le dépôt est public : aucun dossier du PC, donc aucun nom d'utilisateur, dans un message."""
    return re.sub(r"[A-Za-z]:[\\/][^'\"\n]*|\\\\[^'\"\n]*|(?<![\w:/])/[^/\s][^'\"\n]*", "<chemin>", texte)[:300]


def deposer(chemin: Path, contenu: bytes) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = VIVANT / (chemin.name + ".tmp")           # hors de resultats/ : un reste de panne n'est jamais envoyé
    VIVANT.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(contenu)
    os.replace(tmp, chemin)


def garder_prix() -> dict:
    """Copie une seule fois les prix du tri dans resultats/, pour que le Contrôle puisse tout recalculer.
    Une copie déjà là n'est jamais remplacée : si les prix du PC ont changé depuis, c'est signalé.
    L'usage des monnaies (Coin Metrics) reste sur le PC : seule son empreinte est publiée."""
    suivi = {}
    for m in MONNAIES:
        for cle, copier in ((m, True), (f"{m}_activite", False), (f"{m}_reseau", False)):
            source = VIVANT / "prix_tri" / f"{cle}.csv"
            if not source.exists():
                continue
            brut = source.read_bytes().replace(b"\r\n", b"\n")
            suivi[cle] = {"lignes": brut.count(b"\n") - 1, "empreinte": hashlib.sha256(brut).hexdigest()[:12]}
            if copier:
                copie = COPIE / f"prix_tri_{m}.csv.gz"
                if not copie.exists():
                    deposer(copie, gzip.compress(brut, mtime=0))
                suivi[cle]["copie_conforme"] = gzip.decompress(copie.read_bytes()) == brut
    return suivi


def rapporter() -> dict:
    """Écrit resultats/usine_etat.json : avancement, panne en cours, empreintes. Rien n'est écrit si rien n'a changé."""
    fichier, panne = VIVANT / "usine.csv", VIVANT / "usine_erreur.txt"
    connus = set()
    if fichier.exists():
        with fichier.open(encoding="utf-8", newline="") as f:
            connus = {x["id"] for x in csv.DictReader(f)}
    etat = {"catalogue": len(CATALOGUE), "essais_comptes": len(connus),
            "restantes": sum(nom(f, p) not in connus for f, p in CATALOGUE),
            "panne": sans_chemin(panne.read_text(encoding="utf-8")) if panne.exists() else None, "prix": garder_prix()}
    texte, sortie = json.dumps(etat, ensure_ascii=False, indent=2) + "\n", COPIE / "usine_etat.json"
    if not sortie.exists() or sortie.read_text(encoding="utf-8") != texte:
        deposer(sortie, texte.encode("utf-8"))
    return etat


def essayer_un_tour() -> None:
    """Après une panne, nouvel essai une heure plus tard."""
    panne = VIVANT / "usine_erreur.txt"
    if panne.exists() and time.time() - panne.stat().st_mtime < 3600:
        return
    try:
        tour()
        panne.unlink(missing_ok=True)
    except Exception as e:
        VIVANT.mkdir(parents=True, exist_ok=True)
        panne.write_text(f"{time.ctime()} {type(e).__name__} {e}", encoding="utf-8")


def sans_risque() -> None:
    """Une panne ici ne gêne jamais le robot."""
    if sys.platform != "win32":
        return
    for etape in (essayer_un_tour, rapporter):
        try:
            etape()
        except Exception as e:
            print(f"usine, {etape.__name__} : {type(e).__name__}", file=sys.stderr)
