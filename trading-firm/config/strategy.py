"""La stratégie que le robot exécute, et le VERROU qui autorise ses ordres."""

from research.hypotheses.hypothesis import Statut
from research.hypotheses.registry import HypothesisRegistry

STRATEGY_ID = "trend_vol_multi_v1"
STRATEGY_SYMBOLS = ["GBP/USD", "AUD/USD", "NZD/USD", "XAG/USD", "COPPER/USD", "SP500/USD"]


def strategy_is_validated(registry: HypothesisRegistry | None = None) -> bool:
    """Vrai seulement si l'hypothèse a passé TOUTES les étapes de validation."""
    hypothesis = (registry or HypothesisRegistry()).get(STRATEGY_ID)
    return hypothesis is not None and hypothesis.statut == Statut.VALIDEE
