"""
Télécharge sur le PC les prix minute par minute, avec la part des achats, puis les donne à l'outil de prévision.
Archives publiques de Binance, sans compte ni clé. Quelques fichiers par tour de robot, reprise automatique.

Les fichiers restent dans journal/ (jamais publiés : conditions de Binance). resultats/ ne reçoit que l'avancement et les scores.
2018-2020 sert à apprendre. 2021 et la suite sont seulement STOCKÉS : aucune ligne de ce programme ne les ouvre.
"""

import csv
import hashlib
import io
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

import usine

RACINE = Path(__file__).resolve().parent.parent.parent
DOSSIER, COPIE = RACINE / "journal" / "minutes", RACINE / "resultats"
SITE = "https://data.binance.vision/data"
TRI = usine.MONNAIES
AUTRES = ("DOT", "BNB", "LINK", "BSV", "XMR", "EOS", "TRX", "THETA", "XTZ", "UNI", "LEO", "ATOM", "CRO", "CEL", "VET")
SECONDES, DISQUE_LIBRE, TAILLE_MAX = 100, 20e9, 8e9          # par tour ; on s'arrête avant de gêner le PC
HORIZONS, RETARDS = (1, 24), (0, 1, 5)                       # heures ; minutes d'attente avant d'entrer


def mois(debut: str, fin: str) -> list[str]:
    a, m = map(int, debut.split("-"))
    out = []
    while f"{a}-{m:02}" <= fin:
        out.append(f"{a}-{m:02}")
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return out


def dernier_mois(jour: date) -> str:
    """Dernier mois dont l'archive est sûrement publiée : dix jours après sa fin."""
    a, m = (jour.year, jour.month - 1) if jour.day > 10 else (jour.year, jour.month - 2)
    return f"{a}-{m:02}" if m > 0 else f"{a - 1}-{m + 12:02}"


def plan(jour: date) -> list[tuple[str, str, str]]:
    """(marché, monnaie, mois), le plus utile d'abord."""
    suite = mois("2021-01", dernier_mois(jour))
    return ([("spot", m, x) for x in mois("2018-05", "2020-12") for m in TRI]
            + [("futures/um", m, x) for x in reversed(suite) for m in TRI + AUTRES])


def chemin(marche: str, m: str, x: str) -> Path:
    return DOSSIER / marche.replace("/", "_") / m / f"{m}-{x}.zip"


def lire_url(url: str) -> bytes | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bacame"}), timeout=40) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def telecharger(jour: date, lire=lire_url, secondes: float = SECONDES) -> int:
    """Nombre de fichiers reçus. L'empreinte donnée par Binance est vérifiée. Un fichier absent est noté, jamais redemandé."""
    debut, recus = time.time(), 0
    for marche, m, x in plan(jour):
        c = chemin(marche, m, x)
        if c.exists() or c.with_suffix(".absent").exists():
            continue
        if time.time() - debut > secondes:
            break
        c.parent.mkdir(parents=True, exist_ok=True)
        if recus % 20 == 0 and (shutil.disk_usage(DOSSIER).free < DISQUE_LIBRE
                                or sum(f.stat().st_size for f in DOSSIER.rglob("*.zip")) > TAILLE_MAX):
            raise OSError("place réservée atteinte, téléchargement arrêté")
        url = f"{SITE}/{marche}/monthly/klines/{m}USDT/1m/{m}USDT-1m-{x}.zip"
        brut = lire(url)
        if brut is None:
            c.with_suffix(".absent").touch()
            continue
        attendu = (lire(url + ".CHECKSUM") or b"").split()
        if not attendu or hashlib.sha256(brut).hexdigest() != attendu[0].decode():
            raise OSError(f"{m} {x} : empreinte fausse")
        tmp = c.with_suffix(".tmp")
        tmp.write_bytes(brut)
        tmp.replace(c)
        recus += 1
    return recus


# ---------- De la minute à l'heure, 2018-2020 seulement ----------
def resumer(brut: bytes):
    """Ce que la minute ajoute à l'heure. Tout est connu à la fin de l'heure, sauf o0, o1, o5 : prix d'entrée 0, 1 et 5 minutes après son début."""
    import numpy as np
    import pandas as pd
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        x = [l[:10] for l in csv.reader(io.StringIO(z.read(z.namelist()[0]).decode())) if l and l[0].isdigit()]
    d = pd.DataFrame(x, columns=["t", "o", "h", "l", "c", "v", "_", "q", "n", "achats"]).astype(float)
    d.index = pd.to_datetime(d.t, unit="ms")
    if not (d.index.year <= 2020).all():
        raise ValueError("prix réservés")
    r, heure = np.log(d.c / d.o), d.index.floor("h")
    g, minute = d.groupby(heure), d.index.minute
    signe = np.sign(r) * d.v
    out = pd.DataFrame({
        "part_achats": g.achats.sum() / g.v.sum(), "part_achats_15": d.achats[minute >= 45].groupby(heure[minute >= 45]).sum() / d.v[minute >= 45].groupby(heure[minute >= 45]).sum(),
        "agitation_minute": (r ** 2).groupby(heure).sum() ** 0.5, "pire_minute": r.groupby(heure).min(), "meilleure_minute": r.groupby(heure).max(),
        "fin_15": r[minute >= 45].groupby(heure[minute >= 45]).sum(), "fin_5": r[minute >= 55].groupby(heure[minute >= 55]).sum(),
        "pression": signe.groupby(heure).sum() / g.v.sum(), "taille_ordre": g.q.sum() / g.n.sum(), "ordres": g.n.sum()})
    for k in RETARDS:
        out[f"o{k}"] = d.o[minute == k].set_axis(heure[minute == k])
    return out.replace([np.inf, -np.inf], np.nan)


def heures() -> dict | None:
    """{monnaie: tableau par heure}. None tant qu'il manque un mois."""
    import pandas as pd
    out = {}
    for m in TRI:
        morceaux = []
        for x in mois("2018-05", "2020-12"):
            c = chemin("spot", m, x)
            r = c.with_suffix(".csv")
            if not c.exists():
                return None
            if not r.exists():
                tmp = c.with_suffix(".tmp")
                resumer(c.read_bytes()).to_csv(tmp)
                tmp.replace(r)
            morceaux.append(pd.read_csv(r, index_col=0, parse_dates=True))
        out[m] = pd.concat(morceaux)
    return out


def prevoir_un() -> str:
    """Un seul calcul par tour. Chaque score n'est calculé qu'une fois et reste publié, bon ou mauvais."""
    sortie = COPIE / "prevision_minutes.csv"
    faits = {(x["heures"], x["retard_min"]) for x in csv.DictReader(sortie.open(encoding="utf-8"))} if sortie.exists() else set()
    reste = [(h, k) for h in HORIZONS for k in RETARDS if (str(h), str(k)) not in faits]
    if not reste:
        return "scores déjà calculés"
    minutes = heures()
    if minutes is None:
        return "prix incomplets"
    sys.path.insert(0, str(RACINE / "trading-firm"))
    from research.labo import prevision
    (h, k), lignes = reste[0], []
    for nom, plus in (("heure", None), ("minute", minutes)):     # même jour, mêmes prix d'entrée, avec et sans les minutes
        p = prevision.prevoir(prevision.prix_du_depot(), h, "arbres", plus, minutes, k)
        lignes += [{"heures": h, "retard_min": k, "donnees": nom} | x for x in prevision.bilan(p, h)]
    nouveau = not sortie.exists()
    with sortie.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(lignes[0]), lineterminator="\n")
        if nouveau:
            w.writeheader()
        w.writerows(lignes)
    return f"score {h} h, entrée {k} min"


def rapporter(jour: date, panne: str | None) -> None:
    tout = plan(jour)
    la = [c for c in (chemin(*x) for x in tout) if c.exists()]
    etat = {"fichiers_voulus": len(tout), "recus": len(la), "absents": sum(chemin(*x).with_suffix(".absent").exists() for x in tout),
            "apprentissage_2018_2020": f"{sum(chemin(*x).exists() for x in tout if x[0] == 'spot')}/{len(TRI) * 32}",
            "go": round(sum(c.stat().st_size for c in la) / 1e9, 1), "panne": usine.sans_chemin(panne) if panne else None}
    texte, sortie = json.dumps(etat, ensure_ascii=False, indent=2) + "\n", COPIE / "minutes_etat.json"
    if not sortie.exists() or sortie.read_text(encoding="utf-8") != texte:
        sortie.write_text(texte, encoding="utf-8")


def sans_risque() -> None:
    """Une panne ici ne gêne jamais le robot. Après une panne, nouvel essai une heure plus tard."""
    if sys.platform != "win32":
        return
    note, jour = DOSSIER / "erreur.txt", date.today()
    if note.exists() and time.time() - note.stat().st_mtime < 3600:
        return
    try:
        # Le calcul passe avant le téléchargement : un tour fait l'un OU l'autre, pour rester sous 5 minutes.
        if not prevoir_un().startswith("score"):
            telecharger(jour)
        note.unlink(missing_ok=True)
        rapporter(jour, None)
    except Exception as e:
        try:
            DOSSIER.mkdir(parents=True, exist_ok=True)
            note.write_text(f"{time.ctime()} {type(e).__name__} {e}", encoding="utf-8")
            rapporter(jour, f"{type(e).__name__} {e}")
        except OSError:
            pass
