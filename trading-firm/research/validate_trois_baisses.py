"""
Épreuve finale de « trois baisses » (PROTOCOLE.md, vague 3). Une seule fois.
Aucun ordre, aucun argent.
Usage: python research/validate_trois_baisses.py [--enregistrer]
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
from research.labo.strategies import FRAIS_CFD, h8_position
from research.reports.research_log import ResearchLog

ID = "trois_baisses_v1"
ETRANGER = {"DAX": "^GDAXI", "CAC 40": "^FCHI", "FTSE 100": "^FTSE", "Euro Stoxx 50": "^STOXX50E", "Nikkei": "^N225"}
FIN = date(2026, 12, 18)
FINANCEMENT = 0.06
ESSAIS = 20


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Trois baisses : achat après 3 baisses de suite en marché haussier",
        raison="Celui qui achète quand les autres doivent vendre est payé pour ce service ; l'effet se corrige en quelques jours.",
        prediction="La règle, inchangée, reste gagnante après frais sur 5 indices étrangers et sur le S&P 500 de 2023 à 2026.",
        criteres_echec={"sharpe_etranger_min": 0.40, "indices_positifs_min": 4, "p_max": 0.05, "gain_recent_min": 0.0},
        donnees_test="DAX, CAC 40, FTSE 100, Euro Stoxx 50, Nikkei depuis 1990 et S&P 500 2023-18/12/2026 : jamais regardés.",
    )


def resultat(prix: pd.Series) -> pd.Series:
    """Résultat net journalier, décision à la clôture, position le jour suivant."""
    e = h8_position(prix).shift().fillna(0.0)
    jours = pd.Series(prix.index, index=prix.index).diff().dt.days.fillna(1)
    return e * (prix.pct_change().fillna(0.0) - FINANCEMENT * jours / 365) - e.diff().abs().fillna(e) * FRAIS_CFD


def juger(etranger: dict[str, pd.Series], sp500: pd.Series) -> dict:
    nets = {n: resultat(p)["1990":] for n, p in etranger.items()}
    table = pd.DataFrame(nets).sort_index()
    ensemble = table.mean(axis=1)          # parts égales entre les marchés ouverts ce jour-là
    recent = resultat(sp500)["2023":]
    gains = {n: stats.cagr(x) * 100 for n, x in nets.items()}
    out = {"par_indice": {n: round(g, 2) for n, g in gains.items()},
           "sharpe_etranger": round(stats.sharpe(ensemble, 0 * ensemble), 3),
           "gain_etranger_an": round(stats.cagr(ensemble) * 100, 2),
           "baisse_etranger": round(stats.max_drawdown(ensemble) * 100, 1),
           "p": round(stats.p_moyenne_positive(ensemble), 5),
           "gain_recent_an": round(stats.cagr(recent) * 100, 2), "baisse_recent": round(stats.max_drawdown(recent) * 100, 1),
           "trades_recents": int(((recent != 0) & (recent.shift() == 0)).sum())}
    echecs = []
    if out["sharpe_etranger"] < 0.40:
        echecs.append(f"Sharpe étranger {out['sharpe_etranger']}, requis 0,40")
    if sum(g > 0 for g in gains.values()) < 4:
        echecs.append(f"{sum(g > 0 for g in gains.values())} indices positifs sur 5, requis 4")
    if out["p"] >= 0.05:
        echecs.append(f"p = {out['p']}, requis moins de 0,05")
    if out["gain_recent_an"] <= 0:
        echecs.append(f"S&P 500 depuis 2023 : {out['gain_recent_an']}%/an")
    out["p_corrigee"] = round(min(1.0, out["p"] * ESSAIS), 4)
    out["echecs"] = echecs
    return out


def charger(ticker: str) -> pd.Series:
    from backtesting.data_loader import fetch_history

    bars = fetch_history(ticker, "1d", "max")
    s = pd.Series({pd.Timestamp(b["timestamp"].date()): b["close"] for b in bars}).sort_index()
    s = s[:pd.Timestamp(FIN)]
    print(f"  {ticker:10s} {len(s)} jours, du {s.index[0].date()} au {s.index[-1].date()}")
    if len(s) < 3500 or s.index[-1].date() < date(2026, 12, 1):
        raise SystemExit(f"Données insuffisantes pour {ticker}. Test annulé, rien n'a été consommé.")
    return s


def main() -> None:
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    if "--enregistrer" in sys.argv:
        return
    print("Chargement des prix...")
    etranger = {n: charger(t) for n, t in ETRANGER.items()}
    sp500 = charger("^GSPC")
    r = juger(etranger, sp500)
    passed = not r["echecs"]
    log.log("STAGE_PASSED" if passed else "STAGE_FAILED", ID, {"stage": "vague 3", "metrics": r})
    registry.update_statut(ID, Statut.VALIDEE if passed else Statut.REJETEE)
    if not passed:
        Graveyard(research_log=log).bury(registry.get(ID), " ; ".join(r["echecs"]), r)
    print("\nGain net par an :", ", ".join(f"{n} {g:+.2f}%" for n, g in r["par_indice"].items()))
    print(f"Ensemble étranger : {r['gain_etranger_an']:+.2f}%/an, Sharpe {r['sharpe_etranger']}, "
          f"pire baisse {r['baisse_etranger']}%, p {r['p']} (corrigée {r['p_corrigee']})")
    print(f"S&P 500 depuis 2023 : {r['gain_recent_an']:+.2f}%/an, {r['trades_recents']} trades, pire baisse {r['baisse_recent']}%")
    if passed:
        print("\nVERDICT : VALIDÉE POUR LA DÉMO" + (" et statistiquement prouvée" if r["p_corrigee"] < 0.05 else ", pas encore prouvée"))
    else:
        print("\nVERDICT : REJETÉE —", " ; ".join(r["echecs"]))


if __name__ == "__main__":
    main()
