"""
Épreuve unique de « tendance crypto » (PROTOCOLE.md, vague 5). Aucun ordre, aucun argent.
Usage: python research/validate_tendance_crypto.py
"""

import sys
from datetime import date
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.labo import stats
from research.labo.tendance_crypto import DUREES_LENTES, FRAIS, FRAIS_FORTS, MONNAIES, mesures, portefeuille
from research.reports.research_log import ResearchLog

ID = "tendance_crypto_v1"
DEBUT, FIN, PUBLICATION = "2023-01-01", "2026-12-26", "2025-05-01"
ESSAIS = 22
TICKERS = {m: [f"{m}-USD"] for m in MONNAIES} | {"IOTA": ["IOTA-USD", "MIOTA-USD"]}
SHARPE_MIN, BAISSE_MAX, P_MAX = 0.60, 0.20, 0.05


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Tendance sur 10 cryptos au comptant, durées de 20 à 360 jours",
        raison="Marché jeune, porté par l'arrivée lente de nouveaux acheteurs et par l'imitation : les mouvements durent.",
        prediction="La règle figée sur 2018-2022 reste gagnante après frais de 2023 à 2026.",
        criteres_echec={"sharpe_min": SHARPE_MIN, "baisse_max": BAISSE_MAX, "p_max": P_MAX,
                        "gain_frais_forts_min": 0.0, "sharpe_doit_battre": "même exposition, constante"},
        donnees_test="Yahoo, 10 plus grosses cryptos au 31/12/2017, du 01/01/2023 au 26/12/2026 : période non ouverte.",
    )


def juger(prix: pd.DataFrame) -> dict:
    d = portefeuille(prix, DUREES_LENTES, FRAIS, DEBUT)
    m, forts = mesures(d), mesures(portefeuille(prix, DUREES_LENTES, FRAIS_FORTS, DEBUT))
    apres = d[PUBLICATION:]
    out = {k: round(float(v), 4) for k, v in m.items()}
    out |= {"rendement_an_frais_forts": round(float(forts["rendement_an"]), 4),
            "p": round(stats.p_moyenne_positive(d["net"]), 5), "exposition_max": round(float(d["expose"].max()), 3),
            "gain_total_apres_publication": round(float((1 + apres["net"]).prod() - 1), 4) if len(apres) else None}
    out["p_corrigee"] = round(min(1.0, out["p"] * ESSAIS), 4)
    echecs = []
    if out["sharpe"] < SHARPE_MIN:
        echecs.append(f"Sharpe {out['sharpe']}, requis {SHARPE_MIN}")
    if out["baisse"] > BAISSE_MAX:
        echecs.append(f"pire baisse {out['baisse']:.1%}, maximum {BAISSE_MAX:.0%}")
    if out["p"] >= P_MAX:
        echecs.append(f"p = {out['p']}, requis moins de {P_MAX}")
    if out["rendement_an_frais_forts"] <= 0:
        echecs.append("perd avec les frais forts")
    if out["sharpe"] <= out["sharpe_reference"]:
        echecs.append(f"ne bat pas la même exposition constante (Sharpe {out['sharpe_reference']})")
    out["echecs"] = echecs
    return out


def charger() -> pd.DataFrame:
    from backtesting.data_loader import fetch_history

    series = {}
    for monnaie, tickers in TICKERS.items():
        for ticker in tickers:
            bougies = fetch_history(ticker, "1d", "max")
            s = pd.Series({pd.Timestamp(b["timestamp"].date()): b["close"] for b in bougies}, dtype=float).sort_index()[:FIN]
            if len(s) and s.index[0] <= pd.Timestamp("2018-06-30") and s.index[-1] >= pd.Timestamp("2026-12-20"):
                series[monnaie] = s
                print(f"  {ticker:10s} {len(s)} jours, du {s.index[0].date()} au {s.index[-1].date()}")
                break
        else:
            print(f"  {monnaie:10s} introuvable ou incomplète")
    if len(series) < 10:
        # Continuer sans une perdante gonflerait le résultat : on n'ouvre rien.
        raise SystemExit(f"{len(series)} monnaies sur 10. Épreuve annulée, rien n'a été consommé.")
    prix = pd.DataFrame(series)
    prix = prix.reindex(pd.date_range(prix.index[0], FIN)).ffill(limit=3)
    if prix[DEBUT:].isna().any().any():
        raise SystemExit("Trous de plus de 3 jours dans les prix. Épreuve annulée, rien n'a été consommé.")
    return prix


def main() -> None:
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    print("Chargement des prix...")
    r = juger(charger())
    passed = not r["echecs"]
    log.log("STAGE_PASSED" if passed else "STAGE_FAILED", ID, {"stage": "vague 5", "metrics": r})
    registry.update_statut(ID, Statut.VALIDEE if passed else Statut.REJETEE)
    if not passed:
        Graveyard(research_log=log).bury(registry.get(ID), " ; ".join(r["echecs"]), r)
    print("\n" + "\n".join(f"{k} : {v}" for k, v in r.items() if k != "echecs"))
    if passed:
        print("\nVERDICT : VALIDÉE POUR LA DÉMO" + (" et statistiquement prouvée" if r["p_corrigee"] < 0.05 else ", pas encore prouvée"))
    else:
        print("\nVERDICT : REJETÉE —", " ; ".join(r["echecs"]))


if __name__ == "__main__":
    main()
