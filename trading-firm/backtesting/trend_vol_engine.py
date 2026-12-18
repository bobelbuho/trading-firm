"""
Backtest de core/trend_vol_logic.py sur un PORTEFEUILLE de marchés.

- décision à la clôture, exécution à l'OUVERTURE du jour suivant ;
- stop vérifié sur les hauts/bas, au prix d'ouverture en cas de saut ;
- écart de prix et frais de nuit déduits de chaque trade ;
- même limite de positions simultanées que le robot.
"""

from config.settings import RiskConfig
from backtesting.engine import BacktestEngine, BacktestResult
from core.risk_logic import compute_position_size_from_stop
from core.trend_vol_logic import TrendVolParams, decide


class TrendVolBacktestEngine(BacktestEngine):
    def __init__(self, config: RiskConfig, starting_capital: float = 10_000.0, spread_cost_pct: float = 0.0002,
                 **strategy_params) -> None:
        super().__init__(config, starting_capital, spread_cost_pct)
        self.params = TrendVolParams(**strategy_params)

    def run(self, price_series: dict[str, list[dict]]) -> BacktestResult:
        timeline = sorted(
            ((bar["timestamp"], symbol, bar) for symbol, bars in price_series.items() for bar in bars),
            key=lambda e: (e[0], e[1]),
        )
        history: dict[str, list[dict]] = {s: [] for s in price_series}
        positions: dict[str, dict] = {}
        pending: dict[str, dict] = {}
        last_price: dict[str, float] = {}
        final_bar = {s: bars[-1]["timestamp"] for s, bars in price_series.items() if bars}
        cash, trades, equity_curve = self.starting_capital, [], []

        for timestamp, symbol, bar in timeline:
            order = pending.pop(symbol, None)
            if order and order["exit"] and symbol in positions:
                cash += self._close_position(positions.pop(symbol), symbol, bar["open"], timestamp, "signal_inverse", trades)
            if order and order["entry"] and self._can_open(symbol, positions):
                entry = order["entry"]
                side, distance = entry["side"], entry["stop_distance"]
                price = self._apply_spread(bar["open"], side, closing=False)
                positions[symbol] = {
                    "side": side, "entry_price": price, "entry_time": timestamp,
                    "stop_loss": price - distance if side == "buy" else price + distance,
                    "size": compute_position_size_from_stop(price, distance, self.starting_capital, self.config),
                }

            position = positions.get(symbol)
            if position:
                side, stop = position["side"], position["stop_loss"]
                if (bar["low"] <= stop) if side == "buy" else (bar["high"] >= stop):
                    exit_price = self._gapped_fill_price(bar, side, "stop_loss", stop)
                    cash += self._close_position(positions.pop(symbol), symbol, exit_price, timestamp, "stop_loss", trades)

            history[symbol].append(bar)
            last_price[symbol] = bar["close"]
            if timestamp == final_bar[symbol] and symbol in positions:
                cash += self._close_position(positions.pop(symbol), symbol, bar["close"], timestamp, "fin_backtest", trades)
            held = positions.get(symbol)
            decision = decide(history[symbol][-self.params.bars_needed:], held["side"] if held else None, self.params)
            if decision["exit"] or decision["entry"]:
                pending[symbol] = decision

            equity_curve.append((timestamp, cash + sum(
                self._unrealized_pnl(p, last_price[s]) for s, p in positions.items())))

        return BacktestResult(trades=trades, equity_curve=equity_curve,
                              starting_capital=self.starting_capital, final_equity=cash)
