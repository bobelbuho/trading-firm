"""
diagnostic_frais.py — la stratégie rejetée perdait-elle à cause des FRAIS ou
faute de signal ? Lecture seule : données d'ENTRAÎNEMENT uniquement, le
verdict REJETÉE ne change pas, les données de test restent intactes.
"""

import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backtesting.trend_vol_engine import TrendVolBacktestEngine
from config.settings import RiskConfig
from research.validate_trend_vol import SPREAD_COST_PCT, load_prices
from research.validation.data_split import DataSplit

CASES = [("sans aucun frais", 0.0, 0.0), ("écart de prix seul", SPREAD_COST_PCT, 0.0),
         ("écart + nuit 2 %/an", SPREAD_COST_PCT, 2.0), ("écart + nuit 5 %/an (test)", SPREAD_COST_PCT, 5.0)]


def report(train: dict) -> None:
    for label, spread, night in CASES:
        r = TrendVolBacktestEngine(RiskConfig(overnight_cost_pct_year=night), 10_000.0, spread).run(train)
        days = sum((t.exit_time - t.entry_time).days for t in r.trades) / max(len(r.trades), 1)
        print(f"{label:28s} PF={r.profit_factor:.2f}  résultat={r.total_return_pct:+.1f}%  "
              f"trades={len(r.trades)}  durée moyenne={days:.0f} jours")


if __name__ == "__main__":
    split = DataSplit()
    split.split(load_prices(), test_ratio=0.2)
    report(split.train_data)
