"""
Épreuve unique de la règle `rebond_v1` du robot fictif, sur prix horaires passés (PROTOCOLE.md, vague 6).
Aucun ordre, aucun argent. Signal, stop et durée viennent du robot lui-même, sans aucun réglage.
Usage: python research/validate_rebond_horaire.py
"""

import hashlib
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.reports.research_log import ResearchLog

ID = "rebond_horaire_v1"
MONNAIES = ("BTC", "ETH")
CHARGE, DEBUT, FIN, PUBLICATION = "2020-12-01", "2021-01-01", "2026-12-28", "2023-01-01"
FENETRE, SEUIL, STOP, DUREE = 168, 3.0, 5.0, 24
FRAIS, ECART = 0.008, 0.0002        # par ordre : Kraken Pro ; 0,02 % d'écart ou de glissement
FRAIS_AFFICHES = (0.004, 0.001, 0.0)
ESSAIS, TRADES_MIN, P_MAX, HASARD_MIN = 27, 100, 0.05, 95.0
TIRAGES, GRAINE = 5000, 20261229
BINANCE = "https://data-api.binance.vision/api/v3/klines"
H_MS = 3_600_000


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Rebond après une chute horaire de plus de 3 écarts, bitcoin et éther, 24 h au plus",
        raison="Les ventes forcées (positions à levier liquidées) font tomber le prix trop bas ; celui qui achète est payé pour ce service.",
        prediction="Achetée une heure de chute, la monnaie remonte assez en 24 h pour payer 1,6 % de frais et battre des entrées au hasard.",
        criteres_echec={"trades_min": TRADES_MIN, "net_par_trade_min": 0.0, "p_max": P_MAX, "hasard_battu_min": HASARD_MIN,
                        "net_apres_publication_min": 0.0, "chaque_monnaie": "net positif"},
        donnees_test="Binance, BTCUSDT et ETHUSDT heure par heure, 01/01/2021 au 28/12/2026. Règle fixée sans voir ces prix horaires. "
                     "Les prix JOURNALIERS du bitcoin et de l'éther ont déjà servi à des règles de tendance.",
    )


def signaux(b: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(chute sur l'heure terminée, écart horaire des 168 heures d'avant) : même calcul que robot_fictif.rebond_v1."""
    r = b["c"].pct_change()
    e = r.rolling(FENETRE).std().shift(1)
    return (r < -SEUIL * e).to_numpy(), e.to_numpy()


def issue(b: dict, i: int, e: float) -> tuple[int, float, float]:
    """Achat à l'ouverture de l'heure i. Rend (heure de sortie, prix d'entrée, prix de sortie), écart compris."""
    entree = b["o"][i] * (1 + ECART)
    stop = entree * (1 - STOP * e)
    fin = min(i + DUREE, len(b["o"]) - 1)
    for j in range(i, fin):
        if b["l"][j] <= stop:           # si l'heure ouvre déjà sous le stop, on vend à l'ouverture, plus bas
            return j, entree, min(b["o"][j], stop) * (1 - ECART)
    return fin, entree, b["o"][fin] * (1 - ECART)


def trades(b: pd.DataFrame, entrees: np.ndarray, e: np.ndarray) -> pd.DataFrame:
    """entrees[i] vrai = signal à la clôture i, achat à l'ouverture i+1. Une seule position à la fois."""
    a, lignes, libre = {k: b[k].to_numpy() for k in "ohlc"}, [], 0
    for i in np.flatnonzero(entrees):
        if i + 1 < libre or i + 1 >= len(b) or not e[i] > 0 or b.index[i] < pd.Timestamp(DEBUT):
            continue
        j, x, y = issue(a, i + 1, e[i])
        # Même taille que le robot : 0,5 % de risque, 12,5 % de la poche au plus. Sert de poids.
        lignes.append((b.index[i + 1], y / x, min(0.005 / (STOP * e[i]), 0.125)))
        libre = j + 1
    return pd.DataFrame(lignes, columns=["entree", "rapport", "poids"])


def net(rapport, frais: float):
    return rapport * (1 - frais) / (1 + frais) - 1


def p_semaines(t: pd.DataFrame) -> float:
    """Chance que la moyenne soit due au hasard. Les trades d'une même semaine sont tirés ensemble."""
    g = t.groupby(t["entree"].dt.to_period("W"))["net"].agg(["sum", "size"]).to_numpy(float)
    centre = g[:, 0] - t["net"].mean() * g[:, 1]
    k = np.random.default_rng(GRAINE).integers(0, len(g), (TIRAGES, len(g)))
    m = centre[k].sum(1) / g[k, 1].sum(1)
    return float((np.sum(m >= t["net"].mean()) + 1) / (TIRAGES + 1))


def hasard(b: dict, nombre: dict, tirages: int = 1000) -> np.ndarray:
    """Gain moyen par trade d'entrées tirées au sort : même nombre par monnaie, même stop, même durée."""
    rng, total, n = np.random.default_rng(GRAINE + 1), np.zeros(tirages), sum(nombre.values())
    for m, d in b.items():
        e, a = signaux(d)[1], {k: d[k].to_numpy() for k in "ohlc"}
        ok = np.flatnonzero((d.index >= DEBUT) & (e > 0))[:-DUREE - 1]
        reserve = rng.choice(ok, min(20_000, len(ok)), replace=False)
        g = np.array([net(y / x, FRAIS) for _, x, y in (issue(a, i + 1, e[i]) for i in reserve)])
        total += rng.choice(g, (tirages, nombre[m])).sum(1)
    return total / n


def juger(b: dict) -> dict:
    par = {m: trades(d, *signaux(d)) for m, d in b.items()}
    t = pd.concat([x.assign(monnaie=m) for m, x in par.items()]).sort_values("entree", ignore_index=True)
    out = {"trades": len(t)}
    if len(t) < TRADES_MIN:
        return out | {"echecs": [f"{len(t)} trades, {TRADES_MIN} requis"]}
    t["net"] = net(t["rapport"], FRAIS)
    pc = lambda x: round(float(x) * 100, 3)
    out |= {"net_par_trade_pct": pc(t["net"].mean()), "gagnants_pct": round(float((t["net"] > 0).mean() * 100), 1),
            "p": round(p_semaines(t), 5)}
    out["p_corrigee"] = round(min(1.0, out["p"] * ESSAIS), 4)
    out["hasard_battu_pct"] = round(float((hasard(b, {m: len(x) for m, x in par.items()}) < t["net"].mean()).mean() * 100), 1)
    apres = t[t["entree"] >= PUBLICATION]["net"]
    out["net_apres_publication_pct"] = pc(apres.mean()) if len(apres) else None
    out |= {f"net_{m}_pct": pc(x.mean()) for m, x in t.groupby("monnaie")["net"]}
    out |= {f"info_net_frais_{f:.1%}": pc(net(t["rapport"], f).mean()) for f in FRAIS_AFFICHES}
    out["info_par_an"] = {int(a): [len(x), pc(x.mean())] for a, x in t.groupby(t["entree"].dt.year)["net"]}
    annees = (pd.Timestamp(FIN) - pd.Timestamp(DEBUT)).days / 365.25
    out["info_gain_an_poche_pct"] = pc((t["net"] * t["poids"]).sum() / annees)
    echecs = []
    if out["net_par_trade_pct"] <= 0:
        echecs.append(f"perd {-out['net_par_trade_pct']} % par trade après frais")
    if out["p"] >= P_MAX:
        echecs.append(f"p = {out['p']}, requis moins de {P_MAX}")
    if out["hasard_battu_pct"] < HASARD_MIN:
        echecs.append(f"bat {out['hasard_battu_pct']} % des tirages au hasard, requis {HASARD_MIN}")
    if out["net_apres_publication_pct"] is None or out["net_apres_publication_pct"] <= 0:
        echecs.append("ne gagne pas depuis la publication de l'étude")
    echecs += [f"perd sur {m}" for m in b if out.get(f"net_{m}_pct", -1) <= 0]
    return out | {"echecs": echecs}


def telecharger(monnaie: str, lire=None) -> pd.DataFrame:
    if lire is None:
        from research.validate_tendance_crypto_v2_sources import lire_url as lire
    lignes, debut, fin = {}, int(pd.Timestamp(CHARGE).timestamp() * 1000), int(pd.Timestamp(FIN).timestamp() * 1000)
    while debut < fin:
        lot = lire(f"{BINANCE}?symbol={monnaie}USDT&interval=1h&limit=1000&startTime={debut}")
        for x in lot:
            if x[0] < fin:
                lignes[pd.Timestamp(x[0], unit="ms")] = [float(v) for v in x[1:5]]
        if len(lot) < 1000:
            break
        debut = lot[-1][0] + H_MS
    return pd.DataFrame.from_dict(lignes, orient="index", columns=list("ohlc")).sort_index()


def verifier(monnaie: str, b: pd.DataFrame) -> pd.DataFrame:
    attendu = pd.date_range(CHARGE, FIN, freq="h", inclusive="left")
    manque = len(attendu) - len(b)
    if len(b) == 0 or manque > 0.005 * len(attendu) or not b.index.isin(attendu).all() or b.index[-1] < attendu[-1]:
        raise SystemExit(f"{monnaie} : prix incomplets ({len(b)} heures sur {len(attendu)}). Épreuve annulée, rien n'a été consommé.")
    h = hashlib.sha256("|".join(f"{v:.8g}" for v in b["c"]).encode()).hexdigest()[:12]
    print(f"  {monnaie} : {len(b)} heures, {manque} manquantes, empreinte {h}")
    # Une heure absente répète la dernière clôture : le stop et la durée restent comptés en vraies heures.
    b = b.reindex(attendu)
    c = b["c"].ffill()
    return b.assign(c=c, o=b["o"].fillna(c), h=b["h"].fillna(c), l=b["l"].fillna(c))


def main() -> None:
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    r = juger({m: verifier(m, telecharger(m)) for m in MONNAIES})
    passed = not r["echecs"]
    log.log("STAGE_PASSED" if passed else "STAGE_FAILED", ID, {"stage": "vague 6", "metrics": r})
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
