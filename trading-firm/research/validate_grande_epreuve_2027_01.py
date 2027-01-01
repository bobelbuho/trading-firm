"""
Grande épreuve de janvier 2027 : 60 stratégies de l'usine jugées la même nuit, sur 15 monnaies jamais lues (PROTOCOLE.md, vague 8).
2021-2025 : examen, avec UNE correction du hasard pour les 60 ensemble. 2026 : année de confirmation, lue pour les seules reçues.
Aucun ordre, aucun argent, aucun levier, aucun réglage. Pas avant le 05/01/2027.
Usage: python research/validate_grande_epreuve_2027_01.py
"""

import csv
import sys
import zipfile
from datetime import date
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(RACINE / "trading-firm"), str(RACINE / "societe" / "robot")]

import numpy as np
import pandas as pd

import usine
from research import validate_volume_et_hausse_6_72 as base
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.reports.research_log import ResearchLog

ID, OUVERTURE = "grande_epreuve_2027_01", date(2027, 1, 5)
TRI = RACINE / "trading-firm" / "research" / "labo" / "tri_contrats.csv"
NOMBRE = 60
ANNEE = "2026-01-01"                                          # avant : examen ; après : confirmation
COUT, COUT_FORT = 0.0007, 0.0014
TRADES_MIN, P_MAX, BAISSE_MAX, GAIN_MIN = 100, 0.05, 20.0, 10.0   # baisse et gain par an, en %, à taille réduite
TIRAGES, BLOC, GRAINE = 10_000, 4, 20270105                   # blocs de 4 semaines
GARDES, SORTIE = RACINE / "journal" / "grande_epreuve_2027_01", RACINE / "resultats" / "grande_epreuve_2027_01.csv"


def choisies() -> list[tuple]:
    """Gagnantes après frais sur les DEUX moitiés de 2018-2020, 50 trades au moins. Sans `volume_et_hausse`, jugée à part,
    ni les règles qui demandent des données d'usage ou de réseau."""
    tri = {x["id"]: x for x in csv.DictReader(TRI.open(encoding="utf-8"))}
    exclues = (usine.volume_et_hausse, *usine.SUR_ACTIVITE, *usine.SUR_RESEAU)
    sortie = []
    for f, p in usine.CATALOGUE:
        x = tri.get(usine.nom(f, p))
        if x and f not in exclues and int(x["trades"]) >= 50 and all(
                float(x[k]) > 0 for k in ("net_an_pct", "net_1re_moitie_pct", "net_2e_moitie_pct")):
            sortie.append((f, p))
    return sortie


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Au moins une des 60 stratégies gagnantes de 2018-2020 gagne encore sur 15 monnaies jamais lues",
        raison="Les acheteurs de cryptomonnaies réagissent lentement et se suivent : certaines habitudes de prix peuvent durer et passer d'une monnaie à l'autre.",
        prediction="Au moins une règle gagne après frais et financement en 2021-2025, mieux que le hasard pris sur les 60 à la fois, puis encore en 2026.",
        criteres_echec={"strategies": NOMBRE, "trades_min": TRADES_MIN, "p_des_60_ensemble_max": P_MAX, "net_min": 0.0,
                        "net_frais_doubles_min": 0.0, "net_sans_la_meilleure_monnaie_min": 0.0, "net_une_heure_plus_tard_min": 0.0,
                        "net_sans_les_3_meilleures_semaines_min": 0.0, "pire_baisse_max_pct_apres_reduction": BAISSE_MAX,
                        "gain_an_min_pct_apres_reduction": GAIN_MIN, "annee_2026_net_min": 0.0,
                        "annee_2026_contre_exposition_constante_min": 0.0, "annee_2026_frais_doubles_min": 0.0},
        donnees_test=f"{', '.join(base.MONNAIES)} : contrats USDT de Binance heure par heure. Examen 2021-2025, confirmation 2026. "
                     "Prix partagés avec volume_et_hausse_6_72, les deux épreuves étant figées avant toute lecture.",
    )


# ---------- Mesure ----------
def positions(f, p, prix: dict, retard: int = 0) -> dict:
    """Part investie heure par heure. Décidé à la clôture, tenu dès l'ouverture suivante."""
    out = {}
    for m, d in prix.items():
        voulu = np.nan_to_num(np.asarray(f(d, *p), float))
        k = 1 + retard
        pos = np.r_[np.zeros(k), voulu[:-k]]
        out[m] = np.where(d.index >= base.DEBUT, pos, 0.0)
    return out


def gains(pos: dict, prix: dict, cout: float) -> pd.DataFrame:
    """Gain net heure par heure, une colonne par monnaie, déjà divisé par les 15 poches."""
    index, out = pd.date_range(base.DEBUT, base.FIN, freq="h", inclusive="left"), {}
    for m, d in prix.items():
        o = d.o.to_numpy()
        r = np.r_[o[1:], d.c.iloc[-1]] / o - 1 - d.f.to_numpy()
        ordres = np.abs(np.diff(pos[m], prepend=0.0))
        ordres[-1] += pos[m][-1]                               # contrat retiré : vente forcée, frais comptés
        out[m] = pd.Series(pos[m] * r - ordres * cout, index=d.index).reindex(index, fill_value=0.0) / len(base.MONNAIES)
    return pd.DataFrame(out)


def constante(pos: dict, prix: dict, debut: str, fin: str) -> pd.Series:
    """La même part investie en moyenne, mais tout le temps et sans frais : ce que le marché donne seul."""
    index, somme = pd.date_range(debut, fin, freq="h", inclusive="left"), 0.0
    for m, d in prix.items():
        o, garde = d.o.to_numpy(), (d.index >= debut) & (d.index < fin)
        if garde.any():
            r = np.r_[o[1:], d.c.iloc[-1]] / o - 1 - d.f.to_numpy()
            somme = somme + pd.Series(pos[m][garde].mean() * r[garde], index=d.index[garde]).reindex(index, fill_value=0.0) / len(base.MONNAIES)
    return somme


def p_ensemble(semaines: np.ndarray, tirages: int = TIRAGES) -> np.ndarray:
    """Chance qu'AU MOINS UNE des stratégies sans valeur fasse aussi bien. Mêmes semaines tirées pour toutes, par blocs."""
    n, rng = len(semaines), np.random.default_rng(GRAINE)
    t = lambda moy, car: moy / np.sqrt(np.maximum(car - moy ** 2, 1e-18)) * n ** 0.5
    vrai = t(semaines.mean(0), (semaines ** 2).mean(0))
    x = semaines - semaines.mean(0)
    x2, pires = x ** 2, []
    for _ in range(tirages // 500):
        departs = rng.integers(0, n, (500, -(-n // BLOC)))
        k = ((departs[:, :, None] + np.arange(BLOC)) % n).reshape(500, -1)[:, :n]
        poids = np.stack([np.bincount(l, minlength=n) for l in k]) / n
        pires.append(t(poids @ x, poids @ x2).max(1))
    pires = np.concatenate(pires)
    return np.array([(np.sum(pires >= v) + 1) / (len(pires) + 1) for v in vrai])


def examiner(prix: dict, strategies: list[tuple]) -> list[dict]:
    """Examen 2021-2025 des stratégies, puis année 2026 pour les seules reçues."""
    prix = usine.enrichir(prix, None)
    pc, fiches, semaines = lambda x: round(float(x) * 100, 2), [], []
    examen = slice(None, pd.Timestamp(ANNEE) - pd.Timedelta(hours=1))
    for f, p in strategies:
        pos = positions(f, p, prix)
        g = gains(pos, prix, COUT).loc[examen]
        net = g.sum(axis=1)
        s = (net - constante(pos, prix, base.DEBUT, ANNEE)).resample("W").sum()
        semaines.append(s.to_numpy())
        cumul = net.cumsum()
        fiches.append({
            "id": usine.nom(f, p), "trades": sum(int((np.diff(x[prix[m].index < ANNEE], prepend=0.0) > 0).sum()) for m, x in pos.items()),
            "net_an_pct": pc(net.sum() / (len(net) / 8766)),
            "frais_doubles": pc(gains(pos, prix, COUT_FORT).loc[examen].sum().sum()),
            "sans_la_meilleure": pc(net.sum() - g.sum().max()),
            "une_heure_plus_tard": pc(gains(positions(f, p, prix, 1), prix, COUT).loc[examen].sum().sum()),
            "sans_3_semaines": pc(np.sort(net.resample("W").sum().to_numpy())[:-3].sum()),
            "pire_baisse_pct": pc((cumul.cummax().clip(lower=0) - cumul).max())})
    for x, v in zip(fiches, p_ensemble(np.column_stack(semaines))):
        x["p_ensemble"] = round(float(v), 4)
    for (f, p), x in zip(strategies, fiches):
        # Part à investir pour que la pire baisse passée ne dépasse pas 20 %. Jamais plus que l'argent disponible.
        x["taille"] = round(min(1.0, BAISSE_MAX / x["pire_baisse_pct"]), 2) if x["pire_baisse_pct"] > 0 else 1.0
        x["net_an_a_cette_taille_pct"] = round(x["net_an_pct"] * x["taille"], 2)
        rate = [t for t, ok in (
            (f"{x['trades']} trades", x["trades"] >= TRADES_MIN), ("perd après frais", x["net_an_pct"] > 0),
            (f"p = {x['p_ensemble']}", x["p_ensemble"] < P_MAX), ("perd avec frais doublés", x["frais_doubles"] > 0),
            ("perd sans la meilleure monnaie", x["sans_la_meilleure"] > 0), ("perd une heure plus tard", x["une_heure_plus_tard"] > 0),
            ("perd sans ses 3 meilleures semaines", x["sans_3_semaines"] > 0),
            (f"{x['net_an_a_cette_taille_pct']} % par an à taille prudente", x["net_an_a_cette_taille_pct"] >= GAIN_MIN)) if not ok]
        x |= {"net_2026_pct": None, "contre_constante_2026_pct": None, "frais_doubles_2026_pct": None}
        if not rate:                                           # 2026 n'est calculé que pour une reçue
            pos = positions(f, p, prix)
            a = gains(pos, prix, COUT).loc[ANNEE:].sum(axis=1)
            x["net_2026_pct"] = pc(a.sum())
            x["contre_constante_2026_pct"] = pc(a.sum() - constante(pos, prix, ANNEE, base.FIN).sum())
            x["frais_doubles_2026_pct"] = pc(gains(pos, prix, COUT_FORT).loc[ANNEE:].sum().sum())
            rate = [f"2026 : {k}" for k in ("net_2026_pct", "contre_constante_2026_pct", "frais_doubles_2026_pct") if not x[k] > 0]
        x["avis"] = " ; ".join(rate) or "REÇUE"
    return fiches


def dernier_mois_complet(prix: dict) -> None:
    """Un fichier de décembre pas encore publié ferait finir une monnaie le 30/11 : l'épreuve attend au lieu de conclure."""
    en_retard = [m for m, d in prix.items() if d.index[-1] == pd.Timestamp("2026-11-30 23:00")]
    if en_retard:
        raise base.Panne(f"décembre 2026 pas encore publié pour {', '.join(en_retard)}")


def main() -> None:
    if date.today() < OUVERTURE:
        raise SystemExit(f"Pas avant le {OUVERTURE:%d/%m/%Y} : les prix de décembre doivent être complets.")
    strategies = choisies()
    if len(strategies) != NOMBRE:
        raise SystemExit(f"{len(strategies)} stratégies au lieu de {NOMBRE} : le catalogue a changé. Épreuve annulée.")
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
    try:
        source, prix = base.charger_tout()
        dernier_mois_complet(prix)
    except (base.Panne, OSError, zipfile.BadZipFile) as e:
        raise SystemExit(f"{type(e).__name__} {e}. Épreuve annulée, rien n'a été consommé.")
    base.garder(source, prix, GARDES, GARDES / "trades_volume.csv")       # prix sur le PC seulement ; affiche les empreintes
    fiches = examiner(prix, strategies)
    SORTIE.parent.mkdir(exist_ok=True)
    pd.DataFrame(fiches).sort_values("p_ensemble").to_csv(SORTIE, index=False, lineterminator="\n")
    recues = [x for x in fiches if x["avis"] == "REÇUE"]
    r = {"source": source, "strategies": len(fiches), "gagnent_apres_frais": sum(x["net_an_pct"] > 0 for x in fiches),
         "plus_petite_p_ensemble": min(x["p_ensemble"] for x in fiches), "recues": [x["id"] for x in recues]}
    log.log("STAGE_PASSED" if recues else "STAGE_FAILED", ID, {"stage": "vague 8", "metrics": r})
    registry.update_statut(ID, Statut.VALIDEE if recues else Statut.REJETEE)
    if not recues:
        Graveyard(research_log=log).bury(registry.get(ID), "aucune des 60 stratégies reçue", r)
    print("\n" + "\n".join(f"{k} : {v}" for k, v in r.items()))
    print(pd.DataFrame(fiches).sort_values("p_ensemble").head(5).to_string(index=False))
    print("\nVERDICT : " + (f"{len(recues)} REÇUE(S), POUR LE SUIVI FICTIF SEULEMENT" if recues else "REJETÉE, aucune des 60"))


if __name__ == "__main__":
    main()
