"""
validate_trend_vol.py — LE test de la stratégie tendance + volatilité.

Les critères d'échec sont écrits dans research/data/hypotheses.json AVANT le
premier test. Le test final ne se lance QU'UNE FOIS : une fois le verdict
rendu, le script refuse de recommencer.

Usage:
  python research/validate_trend_vol.py --enregistrer   (écrit l'hypothèse, ne teste rien)
  python research/validate_trend_vol.py                 (lance le test)
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backtesting.trend_vol_engine import TrendVolBacktestEngine
from config.settings import FirmConfig
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.reports.research_log import ResearchLog
from research.validation.data_split import DataSplit
from research.validation.pipeline import ValidationPipeline

STRATEGY_ID = "trend_vol_multi_v1"
STRATEGY_SYMBOLS = ["GBP/USD", "AUD/USD", "NZD/USD", "XAG/USD", "COPPER/USD", "SP500/USD"]

# Les prix de l'or postérieurs à cette date ont été regardés le 19/12/2026 :
# rien d'après ne doit entrer dans le test.
DATA_END = datetime(2026, 6, 14, tzinfo=timezone.utc)
MIN_BARS = 2500          # environ 10 ans
SPREAD_COST_PCT = 0.0003
WINDOW_DAYS = 5 * 365    # la première année de chaque fenêtre sert à mesurer la volatilité

PARAM_VARIATIONS = [
    {"fast_period": 15, "slow_period": 40},
    {"fast_period": 25, "slow_period": 60},
    {"vol_min_percentile": 40.0},
    {"vol_min_percentile": 60.0},
    {"atr_stop": 2.0},
    {"atr_stop": 4.0},
]


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=STRATEGY_ID,
        nom="Suivi de tendance MM 20/50 en marché agité, achat et vente, 6 marchés",
        raison=(
            "Les gros acteurs ajustent leurs positions lentement et les investisseurs réagissent en retard "
            "aux nouvelles : les tendances durent. Cet effet devrait être plus fort quand le marché est "
            "agité, car c'est là que les positions se réajustent. En marché calme, les croisements de "
            "moyennes sont surtout du bruit payé en frais. Plusieurs marchés peu liés réduisent le "
            "risque qu'un seul mouvement chanceux fasse tout le résultat."
        ),
        prediction=(
            "Net de frais, profit factor d'au moins 1,2 sur les 20% de données les plus récentes, "
            "jamais regardées, avec au moins 40 trades au total et un résultat qui tient quand on "
            "change légèrement les réglages."
        ),
        criteres_echec={
            "profit_factor_min": 1.2, "min_trades": 40, "max_drawdown_max": 15.0,
            "coherence_min": 60.0, "max_degradation_pct": 50.0,
        },
        donnees_test=(
            f"20% les plus récents de {', '.join(STRATEGY_SYMBOLS)} en journalier, arrêtés au "
            f"{DATA_END:%d/%m/%Y}. L'or, l'euro et le bitcoin sont exclus : leurs données de test ont déjà "
            "servi. L'argent a servi à un test de cointégration avec l'or (rejeté), pas à un test de tendance."
        ),
    )


def load_prices() -> dict[str, list[dict]]:
    from backtesting.data_loader import fetch_multiple

    series = {}
    for symbol, bars in fetch_multiple(STRATEGY_SYMBOLS, interval="1d", period="max").items():
        bars = [b for b in bars if b["timestamp"].astimezone(timezone.utc) <= DATA_END]
        print(f"  {symbol:12s} {len(bars)} jours")
        if len(bars) < MIN_BARS:
            raise SystemExit(f"Données insuffisantes pour {symbol}. Test annulé, rien n'a été consommé.")
        series[symbol] = bars
    return series


def main() -> None:
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(STRATEGY_ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{STRATEGY_ID}' est déjà {existing.statut.value}. Un test final ne se refait pas : "
                         "il faudrait une nouvelle hypothèse et de nouvelles données.")
    if existing is None:
        registry.register(build_hypothesis())
        print(f"Hypothèse '{STRATEGY_ID}' enregistrée, critères figés.")
    if "--enregistrer" in sys.argv:
        return

    hypothesis = registry.get(STRATEGY_ID)
    print("Chargement des prix...")
    prices = load_prices()
    config = FirmConfig.default()
    split = DataSplit()
    split.split(prices, test_ratio=0.2)

    registry.update_statut(STRATEGY_ID, Statut.EN_TEST)
    try:
        report = ValidationPipeline(research_log=log).validate(
            hypothesis=hypothesis, data_split=split, risk_config=config.risk,
            starting_capital=config.starting_capital, spread_cost_pct=SPREAD_COST_PCT,
            param_variations=PARAM_VARIATIONS, window_days=WINDOW_DAYS, engine_class=TrendVolBacktestEngine,
        )
    except BaseException:
        # Panne technique AVANT l'ouverture des données de test : rien n'est
        # consommé, le test pourra être relancé.
        if split.test_set_accessed == 0:
            registry.update_statut(STRATEGY_ID, Statut.PROPOSEE)
        raise
    registry.update_statut(STRATEGY_ID, Statut.VALIDEE if report.passed else Statut.REJETEE)
    if not report.passed:
        Graveyard(research_log=log).bury(hypothesis, report.recommended_raison, report.stages[-1].metrics)

    print()
    print(report.summary())
    print("\nVERDICT :", "VALIDÉE — étape suivante : démo" if report.passed else f"REJETÉE à l'étape {report.stopped_at}")


if __name__ == "__main__":
    main()
