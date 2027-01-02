"""
Moteur commun des épreuves groupées (essais 30 et 31), corrigé après les 13e et 14e passages du Contrôle. Aucun ordre, aucun argent.

Par rapport à la version d'avant : un vendeur à découvert ne reçoit rien quand le vrai financement est inconnu ; pas de secours au comptant ;
jumeaux 24 h ; p corrigée affichée ; part du vrai financement affichée. L'année cachée n'est calculée que si TOUT le reste est réussi.
"""

import gzip
import hashlib
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from research import validate_grande_epreuve_2027_01 as v1
from research import validate_volume_et_hausse_6_72 as base
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.reports.research_log import ResearchLog

RACINE = base.RACINE
DEBUT, ANNEE, FIN = base.DEBUT, "2025-12-01", "2026-12-01"    # examen de DEBUT à ANNEE ; année cachée d'ANNEE à FIN, exclue
COUT, COUT_FORT = 0.0007, 0.0014
TRADES_MIN, P_MAX, BAISSE_MAX, GAIN_MIN = 100, 0.01, 20.0, 10.0
TAUX_INCONNU = base.FINANCEMENT / 8766
POCHES = len(base.MONNAIES)


@dataclass
class Strategie:
    nom: str
    regle: object                                              # regle(prix d'une monnaie) -> position voulue à chaque clôture
    calendrier: bool = False                                   # vrai : le jumeau 24 h plus tôt compte aussi


def tenue(s: Strategie, d: pd.DataFrame, retard: int = 0) -> np.ndarray:
    """Position réellement tenue heure par heure : décidée à la clôture, prise à l'ouverture suivante (+ retard, qui peut être négatif)."""
    voulu, k = np.nan_to_num(np.asarray(s.regle(d), float)), 1 + retard
    pos = np.r_[np.zeros(k), voulu[:-k]] if k > 0 else np.r_[voulu[-k:], np.zeros(-k)]
    return np.where(d.index >= DEBUT, pos, 0.0)


def rendement(signe: np.ndarray, d: pd.DataFrame) -> np.ndarray:
    """Gain de l'heure pour un acheteur, financement compris. Taux inconnu : l'acheteur paie 15 % par an, le vendeur ne reçoit RIEN."""
    o, f = d.o.to_numpy(), d.f.to_numpy()
    return np.r_[o[1:], d.c.iloc[-1]] / o - 1 - np.where((f == TAUX_INCONNU) & (signe < 0), 0.0, f)


def gains(s: Strategie, prix: dict, cout: float, retard: int = 0) -> pd.DataFrame:
    index, out = pd.date_range(DEBUT, FIN, freq="h", inclusive="left"), {}
    for m, d in prix.items():
        pos = tenue(s, d, retard)
        ordres = np.abs(np.diff(pos, prepend=0.0))
        ordres[-1] += abs(pos[-1])                             # contrat retiré : sortie forcée, frais comptés
        out[m] = pd.Series(pos * rendement(pos, d) - ordres * cout, d.index).reindex(index, fill_value=0.0) / POCHES
    return pd.DataFrame(out)


def constante(s: Strategie, prix: dict, debut: str, fin: str) -> pd.Series:
    """La même position moyenne, tenue tout le temps et sans frais."""
    index, somme = pd.date_range(debut, fin, freq="h", inclusive="left"), 0.0
    for d in prix.values():
        garde = np.asarray((d.index >= debut) & (d.index < fin))
        if garde.any():
            moyenne = tenue(s, d)[garde].mean()
            r = rendement(np.full(len(d), moyenne), d)[garde]
            somme = somme + pd.Series(moyenne * r, d.index[garde]).reindex(index, fill_value=0.0) / POCHES
    return somme


def entrees(s: Strategie, prix: dict) -> int:
    """Nombre d'entrées en position pendant l'examen, achat ou vente."""
    n = 0
    for d in prix.values():
        p = tenue(s, d)[np.asarray(d.index < ANNEE)]
        avant = np.r_[0.0, p[:-1]]
        n += int(((p != 0) & (np.sign(p) != np.sign(avant))).sum())
    return n


def examiner(prix: dict, strategies: list[Strategie], essais: int) -> list[dict]:
    prix = v1.usine.enrichir(prix, None)
    pc, fiches, semaines = lambda x: round(float(x) * 100, 2), [], []
    examen = slice(None, pd.Timestamp(ANNEE) - pd.Timedelta(hours=1))
    total = lambda s, cout=COUT, retard=0: pc(gains(s, prix, cout, retard).loc[examen].sum().sum())
    for s in strategies:
        g = gains(s, prix, COUT).loc[examen]
        net = g.sum(axis=1)
        semaines.append((net - constante(s, prix, DEBUT, ANNEE)).resample("W").sum().to_numpy())
        cumul = net.cumsum()
        baisse, an = pc((cumul.cummax().clip(lower=0) - cumul).max()), pc(net.sum() / (len(net) / 8766))
        taille = round(min(1.0, BAISSE_MAX / baisse), 2) if baisse > 0 else 1.0
        fiches.append({"id": s.nom, "trades": entrees(s, prix), "net_an_pct": an, "net_pct": pc(net.sum()), "frais_doubles_pct": total(s, COUT_FORT),
                       "sans_la_meilleure_pct": pc(net.sum() - g.sum().max()), "une_heure_plus_tard_pct": total(s, retard=1),
                       "sans_3_semaines_pct": pc(np.sort(net.resample("W").sum().to_numpy())[:-3].sum()),
                       "jumeau_apres_pct": total(s, retard=24), "jumeau_avant_pct": total(s, retard=-24), "pire_baisse_pct": baisse,
                       "taille": taille, "net_an_a_cette_taille_pct": round(an * taille, 2)})
    for s, x, p in zip(strategies, fiches, v1.p_ensemble(np.column_stack(semaines))):
        x |= {"p_ensemble": round(float(p), 5), "p_corrigee": round(min(1.0, float(p) * essais), 4)}
        tests = [(f"{x['trades']} trades", x["trades"] >= TRADES_MIN), ("perd après frais", x["net_pct"] > 0), (f"p = {x['p_ensemble']}", p < P_MAX),
                 ("perd avec frais doublés", x["frais_doubles_pct"] > 0), ("perd sans la meilleure monnaie", x["sans_la_meilleure_pct"] > 0),
                 ("perd une heure plus tard", x["une_heure_plus_tard_pct"] > 0), ("perd sans ses 3 meilleures semaines", x["sans_3_semaines_pct"] > 0),
                 ("ne bat pas son jumeau 24 h plus tard", x["net_pct"] > x["jumeau_apres_pct"]),
                 ("ne bat pas son jumeau 24 h plus tôt", not s.calendrier or x["net_pct"] > x["jumeau_avant_pct"]),
                 (f"{x['net_an_a_cette_taille_pct']} % par an à taille prudente", x["net_an_a_cette_taille_pct"] >= GAIN_MIN)]
        rate = [t for t, ok in tests if not ok]
        x |= {"cachee_net_pct": None, "cachee_contre_constante_pct": None, "cachee_frais_doubles_pct": None}
        if not rate:
            a = gains(s, prix, COUT).loc[ANNEE:].sum().sum()
            x |= {"cachee_net_pct": pc(a), "cachee_contre_constante_pct": pc(a - constante(s, prix, ANNEE, FIN).sum()),
                  "cachee_frais_doubles_pct": pc(gains(s, prix, COUT_FORT).loc[ANNEE:].sum().sum())}
            rate = [f"année cachée : {k}" for k in ("cachee_net_pct", "cachee_contre_constante_pct", "cachee_frais_doubles_pct") if not x[k] > 0]
        x["avis"] = " ; ".join(rate) or "REÇUE"
    return fiches


def charger(monnaies=base.MONNAIES, lire=base.lire_url) -> dict:
    """Contrats seulement. L'archive ne répond pas, ou novembre 2026 manque : Panne, rien de consommé."""
    avant, base.FIN = base.FIN, FIN
    try:
        sortie = {}
        for m in monnaies:
            brut, taux = base.charger_contrat(m, lire)
            d = base.verifier(m, brut)
            if d is None:
                continue
            if d.index[-1] == pd.Timestamp("2026-10-31 23:00"):
                raise base.Panne(f"novembre 2026 absent pour {m}")
            sortie[m] = d.assign(f=base.financement(d.index, taux))
            print(f"    vrai financement connu : {100 * (sortie[m].f != TAUX_INCONNU).mean():.1f} % des heures")
        return sortie
    finally:
        base.FIN = avant


def garder(prix: dict, dossier: Path) -> None:
    """Prix sur le PC seulement ; empreintes affichées."""
    dossier.mkdir(parents=True, exist_ok=True)
    for m, d in prix.items():
        texte = d.to_csv(float_format="%.10g", lineterminator="\n").encode()
        (dossier / f"{m}.csv.gz").write_bytes(gzip.compress(texte, mtime=0))
        print(f"  {m} : empreinte {hashlib.sha256(texte).hexdigest()[:12]}")


def passer(hypothese: Hypothesis, preparer, essais: int) -> None:
    """Une seule fois. `preparer()` charge les prix et rend (prix, stratégies) ; une panne annule sans rien consommer."""
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(hypothese.id)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{hypothese.id}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(hypothese)
    try:
        prix, strategies = preparer()
    except (base.Panne, OSError, zipfile.BadZipFile) as e:
        raise SystemExit(f"{type(e).__name__} {e}. Épreuve annulée, rien n'a été consommé.")
    garder(prix, RACINE / "journal" / hypothese.id)
    fiches = examiner(prix, strategies, essais)
    tableau = pd.DataFrame(fiches).sort_values("p_ensemble")
    (RACINE / "resultats").mkdir(exist_ok=True)
    tableau.to_csv(RACINE / "resultats" / f"{hypothese.id}.csv", index=False, lineterminator="\n")
    recues = [x["id"] for x in fiches if x["avis"] == "REÇUE"]
    r = {"strategies": len(fiches), "gagnent_apres_frais": sum(x["net_pct"] > 0 for x in fiches), "plus_petite_p_ensemble": min(x["p_ensemble"] for x in fiches),
         "p_corrigee": min(x["p_corrigee"] for x in fiches), "essais": essais, "recues": recues}
    log.log("STAGE_PASSED" if recues else "STAGE_FAILED", hypothese.id, {"stage": "épreuve groupée", "metrics": r})
    registry.update_statut(hypothese.id, Statut.VALIDEE if recues else Statut.REJETEE)
    if not recues:
        Graveyard(research_log=log).bury(registry.get(hypothese.id), "aucune stratégie reçue", r)
    print("\n" + "\n".join(f"{k} : {v}" for k, v in r.items()))
    for x in tableau.to_dict("records"):
        print("\n" + " | ".join(f"{k} {v}" for k, v in x.items()))
    print("\nVERDICT : " + ("REÇUE, POUR LE SUIVI FICTIF SEULEMENT" if recues else "REJETÉE"))


CRITERES = {"p_ensemble_max": P_MAX, "trades_min": TRADES_MIN, "net_min": 0.0, "net_frais_doubles_min": 0.0, "net_sans_la_meilleure_monnaie_min": 0.0,
            "net_une_heure_plus_tard_min": 0.0, "net_sans_les_3_meilleures_semaines_min": 0.0, "bat_son_jumeau_24h": 1,
            "pire_baisse_max_pct_apres_reduction": BAISSE_MAX, "gain_an_min_pct_apres_reduction": GAIN_MIN,
            "annee_cachee_net_min": 0.0, "annee_cachee_contre_exposition_constante_min": 0.0, "annee_cachee_frais_doubles_min": 0.0}
