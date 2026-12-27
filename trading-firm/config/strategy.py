"""La stratégie que le robot exécute, et le VERROU qui autorise ses ordres.

`trend_vol_multi_v1` (tendance + volatilité) a été REJETÉE le 19/12/2026.
Le robot observe maintenant `trois_baisses_v1`, seule idée encore en vie."""

from core import dip_logic
from research.hypotheses.hypothesis import Statut
from research.hypotheses.registry import HypothesisRegistry

STRATEGY_ID = "trois_baisses_v1"
STRATEGY_SYMBOLS = ["SP500/USD"]
DECIDE, PARAMS = dip_logic.decide, dip_logic.DipParams()


def strategy_is_validated(registry: HypothesisRegistry | None = None) -> bool:
    """Vrai seulement si l'hypothèse a passé TOUTES les étapes de validation."""
    hypothesis = (registry or HypothesisRegistry()).get(STRATEGY_ID)
    return hypothesis is not None and hypothesis.statut == Statut.VALIDEE
