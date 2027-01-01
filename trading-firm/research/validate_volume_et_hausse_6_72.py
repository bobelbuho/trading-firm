"""
Épreuve unique de `volume_et_hausse_6_72` sur 15 monnaies jamais lues, en contrats perpétuels (PROTOCOLE.md, vague 7).
Aucun ordre, aucun argent, aucun levier. La règle vient de l'usine, sans aucun réglage. Pas avant le 04/01/2027.
Usage: python research/validate_volume_et_hausse_6_72.py
"""

import csv
import gzip
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from math import erfc
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(RACINE / "trading-firm"), str(RACINE / "societe" / "robot")]

import numpy as np
import pandas as pd

import usine
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.labo import controles_evenement
from research.reports.research_log import ResearchLog

ID, OUVERTURE = "volume_et_hausse_6_72", date(2027, 1, 4)
MONNAIES = ("DOT", "BNB", "LINK", "BSV", "XMR", "EOS", "TRX", "THETA", "XTZ", "UNI", "LEO", "ATOM", "CRO", "CEL", "VET")
SANS_CONTRAT_POSSIBLE = ("BSV", "LEO", "CRO", "CEL")          # absentes ou tardives : 0 trade sans contrat, jamais remplacées
CHARGE, DEBUT, FIN, RECENT = "2020-12-01", "2021-01-01", "2027-01-01", "2024-01-01"      # FIN exclue
VOLUME, DUREE = 6, 72
COUT, COUT_FORT, FINANCEMENT = 0.0007, 0.0014, 0.15           # par ordre, écart compris ; par an si le vrai taux manque
TRADES_MIN, P_MAX, BAISSE_MAX, TROU_MAX = 100, 0.05, 20.0, 0.005
ESSAIS, ESSAIS_USINE = 29, 342
TIRAGES, GRAINE = 5000, 20270104
ARCHIVE = "https://data.binance.vision/data/futures/um/monthly"
COMPTANT = "https://data-api.binance.vision/api/v3/klines"
GARDES, TRADES = RACINE / "journal" / "epreuve_volume_et_hausse", RACINE / "resultats" / f"trades_{ID}.csv"
MS_H = 3_600_000


class Panne(Exception):
    """Prix inutilisables : l'épreuve s'annule, rien n'est consommé."""


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Suivre 72 h une heure de hausse à volume 6 fois normal, 15 monnaies, contrats perpétuels sans levier",
        raison="Une nouvelle importante attire beaucoup d'acheteurs d'un coup ; les autres réagissent plus lentement, pendant quelques jours.",
        prediction="Après ce signal, le prix monte assez en 72 h pour payer 0,07 % par ordre et le financement, mieux qu'une position constante.",
        criteres_echec={"trades_min": TRADES_MIN, "net_par_trade_min": 0.0, "p_max": P_MAX, "net_depuis_2024_min": 0.0,
                        "net_frais_doubles_min": 0.0, "net_sans_la_meilleure_monnaie_min": 0.0, "pire_baisse_max_pct": BAISSE_MAX,
                        "controles_evenement": "aucun échec"},
        donnees_test=f"{', '.join(MONNAIES)} : contrats USDT de Binance heure par heure, 01/01/2021 au 31/12/2026, jamais lus par une règle. "
                     "Règle choisie parmi 342 essais sur BTC, ETH, XRP, LTC, ADA 2018-2020. Marché crypto d'ensemble déjà connu.",
    )


# ---------- Prix ----------
def lire_url(url: str) -> bytes | None:
    """None si le fichier n'existe pas (404). Toute autre erreur, blocage compris, remonte après trois essais."""
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bacame"}), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (400, 401, 403, 451) or essai == 2:
                raise
        except OSError:
            if essai == 2:
                raise
        time.sleep(2 * (essai + 1))


def lignes_zip(brut: bytes) -> tuple[list[str] | None, list[list[str]]]:
    """(titres ou None, lignes). Les fichiers anciens n'ont pas de ligne de titres."""
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        x = [l for l in csv.reader(io.StringIO(z.read(z.namelist()[0]).decode("utf-8-sig"))) if l]
    return (x[0], x[1:]) if x and not x[0][0].isdigit() else (None, x)


def en_ms(x: str) -> int:
    v = int(float(x))
    return v // 1000 if v > 10**14 else v                     # certains fichiers récents sont en microsecondes


def mois() -> list[str]:
    return [str(m) for m in pd.period_range(CHARGE, pd.Timestamp(FIN) - pd.Timedelta(days=1), freq="M")]


def bougies(points: dict) -> pd.DataFrame:
    d = pd.DataFrame.from_dict(points, orient="index", columns=list("ohlcv"))
    d.index = pd.to_datetime(d.index, unit="ms")
    d = d.sort_index()
    return d[(d.index >= CHARGE) & (d.index < FIN)]


def charger_contrat(m: str, lire=lire_url) -> tuple[pd.DataFrame, pd.Series]:
    """(bougies, taux de financement à chaque paiement). Vide si aucun contrat n'a existé."""
    liste = mois()
    with ThreadPoolExecutor(6) as pool:
        prix = list(pool.map(lambda x: lire(f"{ARCHIVE}/klines/{m}USDT/1h/{m}USDT-1h-{x}.zip"), liste))
        taux = list(pool.map(lambda x: lire(f"{ARCHIVE}/fundingRate/{m}USDT/{m}USDT-fundingRate-{x}.zip"), liste))
    la = [i for i, x in enumerate(prix) if x is not None]
    if la and len(la) != la[-1] - la[0] + 1:
        raise Panne(f"{m} : il manque un mois au milieu")
    points, paiements = {}, {}
    for i in la:
        for x in lignes_zip(prix[i])[1]:
            points[en_ms(x[0])] = [float(v) for v in x[1:6]]
    for brut in taux:
        if brut is None:
            continue
        titres, lignes = lignes_zip(brut)
        if titres is not None and not {"calc_time", "last_funding_rate"} <= set(titres):
            raise Panne(f"{m} : colonnes du financement inconnues")
        a, b = (titres.index("calc_time"), titres.index("last_funding_rate")) if titres else (0, -1)
        for x in lignes:
            paiements[pd.Timestamp(en_ms(x[a]), unit="ms").round("h")] = float(x[b])
    t = pd.Series(paiements, dtype=float, index=pd.DatetimeIndex(list(paiements))).sort_index()
    if len(t) and t.abs().max() > 0.1:
        raise Panne(f"{m} : taux de financement impossible ({t.abs().max()})")
    return bougies(points), t


def charger_comptant(m: str, lire=lire_url) -> tuple[pd.DataFrame, pd.Series]:
    """Secours : prix au comptant, aucun vrai taux, donc 15 % par an partout."""
    (debut, fin), points = (int(pd.Timestamp(x).timestamp() * 1000) for x in (CHARGE, FIN)), {}
    while debut < fin:
        try:
            brut = lire(f"{COMPTANT}?symbol={m}USDT&interval=1h&limit=1000&startTime={debut}&endTime={fin - 1}")
        except urllib.error.HTTPError as e:
            if e.code == 400 and not points:                  # symbole inconnu
                break
            raise
        lot = json.loads(brut) if brut else []
        points |= {x[0]: [float(v) for v in x[1:6]] for x in lot}
        if len(lot) < 1000:
            break
        debut = lot[-1][0] + MS_H
    return bougies(points), pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def verifier(m: str, d: pd.DataFrame) -> pd.DataFrame | None:
    """Heures absentes répétées à la dernière clôture, sans volume. None si aucun contrat n'a existé."""
    if len(d) == 0:
        if m in SANS_CONTRAT_POSSIBLE:
            print(f"  {m} : aucun contrat, 0 trade")
            return None
        raise Panne(f"{m} : aucun prix")
    if m not in SANS_CONTRAT_POSSIBLE and d.index[0] > pd.Timestamp(CHARGE) + pd.Timedelta(days=2):
        raise Panne(f"{m} : prix attendus dès {CHARGE}, premiers le {d.index[0]}")
    if m == "BNB" and d.index[-1] < pd.Timestamp(FIN) - pd.Timedelta(hours=1):
        raise Panne(f"archive pas encore complète, arrêtée au {d.index[-1]}")
    heures = pd.date_range(d.index[0], d.index[-1], freq="h")
    manque = len(heures) - len(d)
    if manque > TROU_MAX * len(heures) or not d.index.isin(heures).all() or not (d[list("ohlc")] > 0).all().all():
        raise Panne(f"{m} : {len(d)} heures sur {len(heures)}, ou prix nul")
    print(f"  {m} : {len(d)} heures, {manque} absentes, du {d.index[0]:%d/%m/%Y} au {d.index[-1]:%d/%m/%Y}")
    d = d.reindex(heures)
    c = d.c.ffill()
    return d.assign(c=c, o=d.o.fillna(c), h=d.h.fillna(c), l=d.l.fillna(c), v=d.v.fillna(0))


def charger_tout(lire=lire_url) -> tuple[str, dict]:
    """Tout sur contrats, ou tout au comptant si l'archive ne répond pas dès le premier fichier. Jamais un mélange."""
    try:
        contrats = lire(f"{ARCHIVE}/klines/BNBUSDT/1h/BNBUSDT-1h-2021-01.zip") is not None
    except OSError as e:
        print(f"  archive des contrats injoignable ({type(e).__name__}) : secours au comptant")
        contrats = False
    source, charger = ("contrats", charger_contrat) if contrats else ("comptant", charger_comptant)
    sortie = {}
    for m in MONNAIES:
        brut, taux = charger(m, lire)
        d = verifier(m, brut)
        if d is not None:
            sortie[m] = d.assign(f=financement(d.index, taux))
    return source, sortie


def financement(index: pd.DatetimeIndex, taux: pd.Series) -> np.ndarray:
    """Part du prix payée par l'acheteur qui tient la position à chaque heure. Sans paiement connu à 8 h près : 15 % par an."""
    f = taux.reindex(index)
    connu = f.notna().astype(float)
    proche = (connu.rolling(8, min_periods=1).max() > 0) | (connu[::-1].rolling(9, min_periods=1).max()[::-1] > 0)
    return np.where(proche, f.fillna(0.0), FINANCEMENT / 8766)


# ---------- Règle et trades ----------
def debuts(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(heures i dont la clôture ouvre un trade, durée de chaque trade en heures), décision de l'usine telle quelle."""
    voulu = np.nan_to_num(np.asarray(usine.volume_et_hausse(d, VOLUME, DUREE), float))
    voulu[d.index < DEBUT] = 0.0
    saut = np.diff(voulu, prepend=0.0, append=0.0)
    a, b = np.flatnonzero(saut > 0), np.flatnonzero(saut < 0)
    garde = a + 1 < len(d)                                     # achat impossible après la dernière heure
    return a[garde], (b - a)[garde]


def un_trade(a: dict, i: int, duree: int, cout: float) -> tuple[float, int]:
    """Achat à l'ouverture de l'heure i+1. Gain net rapporté à la somme engagée, frais et financement compris."""
    o, entree = a["o"], i + 1
    sortie = min(entree + duree, len(o))                       # au bout des prix : vendu à la dernière clôture
    vendu = o[sortie] if sortie < len(o) else a["c"][-1]
    paye = float((a["f"][entree:sortie] * o[entree:sortie]).sum())
    return (vendu - paye - cout * (o[entree] + vendu)) / o[entree] - 1, sortie - entree


def trades(prix: dict, cout: float = COUT) -> pd.DataFrame:
    lignes = []
    for m, d in prix.items():
        a = {k: d[k].to_numpy() for k in "ocf"}
        for i, n in zip(*debuts(d)):
            g, tenu = un_trade(a, i, n, cout)
            lignes.append((m, d.index[i + 1], tenu, g))
    return pd.DataFrame(lignes, columns=["monnaie", "entree", "heures", "net"]).sort_values(["entree", "monnaie"], ignore_index=True)


def portefeuille(prix: dict) -> tuple[pd.Series, pd.Series]:
    """(gain net heure par heure, même chose moins une exposition constante). 15 poches égales, les vides rapportent 0."""
    index, net, ecart = pd.date_range(DEBUT, FIN, freq="h", inclusive="left"), 0.0, 0.0
    for d in prix.values():
        pos, (a, n) = np.zeros(len(d)), debuts(d)
        for i, k in zip(a, n):
            pos[i + 1:i + 1 + k] = 1.0
        o, garde = d.o.to_numpy(), d.index >= DEBUT
        r = np.r_[o[1:], d.c.iloc[-1]] / o - 1 - d.f.to_numpy()
        ordres = np.abs(np.diff(pos, prepend=0.0))
        ordres[-1] += pos[-1]                                  # contrat retiré : la vente forcée paie aussi
        x = pos * r - ordres * COUT
        net = net + pd.Series(x, index=d.index).reindex(index, fill_value=0.0) / len(MONNAIES)
        ecart = ecart + pd.Series(x - pos[garde].mean() * r, index=d.index).reindex(index, fill_value=0.0) / len(MONNAIES)
    return net, ecart


# ---------- Verdict ----------
def p_semaines(t: pd.DataFrame) -> float:
    """Chance que la moyenne soit due au hasard. Les trades d'une même semaine sont tirés ensemble."""
    g = t.groupby(t["entree"].dt.to_period("W"))["net"].agg(["sum", "size"]).to_numpy(float)
    centre = g[:, 0] - t["net"].mean() * g[:, 1]
    k = np.random.default_rng(GRAINE).integers(0, len(g), (TIRAGES, len(g)))
    m = centre[k].sum(1) / g[k, 1].sum(1)
    return float((np.sum(m >= t["net"].mean()) + 1) / (TIRAGES + 1))


def p_exposition(ecart: pd.Series) -> float:
    s = ecart.resample("W").sum()
    return 0.5 * erfc(s.mean() / s.std() * len(s) ** 0.5 / 2 ** 0.5) if s.std() > 0 else 1.0


def controler(prix: dict) -> dict:
    """Toutes les monnaies bout à bout, séparées par du vide, pour les contrôles communs à toute épreuve."""
    vide, morceaux, place, durees, base = DUREE + 100, [], [], {}, 0
    for d in prix.values():
        a, n = debuts(d)
        e = np.zeros(len(d) + vide, bool)
        e[a] = True
        durees |= {base + i: k for i, k in zip(a, n)}
        morceaux.append(e)
        place.append((base, len(d), {k: d[k].to_numpy() for k in "ocf"}))
        base += len(e)
    bornes = np.array([x[0] for x in place])

    def simuler(entrees: np.ndarray) -> np.ndarray:
        gains = []
        for i in np.flatnonzero(entrees):
            n = next(durees[i - h] for h in (0, controles_evenement.RETARD, controles_evenement.DECALAGE, -controles_evenement.DECALAGE)
                     if i - h in durees)                       # deux trades sont séparés de 72 h au moins : jamais ambigu
            b, longueur, a = place[np.searchsorted(bornes, i, side="right") - 1]
            if i - b + 1 < longueur:
                gains.append(un_trade(a, i - b, n, COUT)[0])
        return np.array(gains)

    return controles_evenement.controler(simuler, np.concatenate(morceaux), DUREE, False)


def juger(prix: dict) -> dict:
    t = trades(prix) if prix else pd.DataFrame(columns=["monnaie", "entree", "heures", "net"])
    out = {"trades": len(t), "monnaies_avec_contrat": len(prix)}
    if len(t) < TRADES_MIN:
        return out | {"echecs": [f"{len(t)} trades, {TRADES_MIN} requis"]}
    pc = lambda x: round(float(x) * 100, 3)
    net, ecart = portefeuille(prix)
    somme = net.cumsum()
    par = t.groupby("monnaie")["net"]
    meilleure = par.sum().idxmax()
    recents = t[t["entree"] >= RECENT]["net"]
    out |= {"net_par_trade_pct": pc(t["net"].mean()), "gagnants_pct": round(float((t["net"] > 0).mean() * 100), 1),
            "p_semaines": round(p_semaines(t), 5), "p_exposition": round(p_exposition(ecart), 5)}
    out["p"] = max(out["p_semaines"], out["p_exposition"])
    out |= {"p_corrigee": round(min(1.0, out["p"] * ESSAIS), 4), "info_p_avec_usine": round(min(1.0, out["p"] * (ESSAIS + ESSAIS_USINE)), 4),
            "net_depuis_2024_pct": pc(recents.mean()) if len(recents) else None, "trades_depuis_2024": len(recents),
            "net_frais_doubles_pct": pc(trades(prix, COUT_FORT)["net"].mean()),
            "meilleure_monnaie": meilleure, "net_sans_la_meilleure_pct": pc(t[t["monnaie"] != meilleure]["net"].mean()),
            "pire_baisse_pct": pc((somme.cummax().clip(lower=0) - somme).max())}
    c = controler(prix)
    out |= {f"controle_{k}": v for k, v in c.items() if k != "echecs"}
    out |= {"info_gain_an_pct": pc(net.sum() / (len(net) / 8766)),
            "info_par_monnaie": {m: [len(x), pc(x.mean())] for m, x in par},
            "info_par_an": {int(a): [len(x), pc(x.mean())] for a, x in t.groupby(t["entree"].dt.year)["net"]}}
    positif = lambda x: x is not None and x > 0                # « pas un nombre » compte comme un échec
    echecs = []
    for cle, texte in (("net_par_trade_pct", "ne gagne pas après frais"), ("net_depuis_2024_pct", "ne gagne pas depuis 2024"),
                       ("net_frais_doubles_pct", "ne gagne plus avec des frais doublés"),
                       ("net_sans_la_meilleure_pct", f"ne gagne plus sans {meilleure}")):
        if not positif(out[cle]):
            echecs.append(f"{texte} ({out[cle]} % par trade)")
    if not out["p"] < P_MAX:
        echecs.append(f"p = {out['p']}, requis moins de {P_MAX}")
    if not out["pire_baisse_pct"] <= BAISSE_MAX:
        echecs.append(f"pire baisse {out['pire_baisse_pct']} %, maximum {BAISSE_MAX}")
    return out | {"echecs": echecs + c["echecs"]}


def garder(source: str, prix: dict, dossier: Path = GARDES, sortie: Path = TRADES) -> None:
    """Prix gardés sur le PC seulement (conditions de Binance). Publiés : l'empreinte et la liste des trades."""
    dossier.mkdir(parents=True, exist_ok=True)
    for m, d in prix.items():
        texte = d.to_csv(float_format="%.10g", lineterminator="\n").encode()
        (dossier / f"{source}_{m}.csv.gz").write_bytes(gzip.compress(texte, mtime=0))
        print(f"  {m} : empreinte {hashlib.sha256(texte).hexdigest()[:12]}")
    sortie.parent.mkdir(exist_ok=True)
    trades(prix).to_csv(sortie, index=False, float_format="%.6f", lineterminator="\n")


def main() -> None:
    if date.today() < OUVERTURE:
        raise SystemExit(f"Pas avant le {OUVERTURE:%d/%m/%Y} : une seule nouvelle hypothèse par semaine.")
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    try:
        source, prix = charger_tout()
    except (Panne, OSError, zipfile.BadZipFile) as e:
        raise SystemExit(f"{type(e).__name__} {e}. Épreuve annulée, rien n'a été consommé.")
    print(f"Source des prix : {source}")
    garder(source, prix)
    r = juger(prix) | {"source": source}
    passed = not r["echecs"]
    log.log("STAGE_PASSED" if passed else "STAGE_FAILED", ID, {"stage": "vague 7", "metrics": r})
    registry.update_statut(ID, Statut.VALIDEE if passed else Statut.REJETEE)
    if not passed:
        Graveyard(research_log=log).bury(registry.get(ID), " ; ".join(r["echecs"]), r)
    print("\n" + "\n".join(f"{k} : {v}" for k, v in r.items() if k != "echecs"))
    if passed:
        print("\nVERDICT : VALIDÉE POUR LA DÉMO SEULEMENT" + (", statistiquement prouvée" if r["p_corrigee"] < 0.05 else ", pas encore prouvée"))
    else:
        print("\nVERDICT : REJETÉE —", " ; ".join(r["echecs"]))


if __name__ == "__main__":
    main()
