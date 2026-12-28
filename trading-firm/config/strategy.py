"""La stratégie que le robot exécute, et le VERROU qui autorise ses ordres.

Aucune stratégie en vie : `trend_vol_multi_v1` a été REJETÉE le 19/12/2026,
`trois_baisses_v1` le 27/12/2026. Sans stratégie, le robot s'arrête au démarrage."""

from research.hypotheses.hypothesis import Statut
from research.hypotheses.registry import HypothesisRegistry

STRATEGY_ID: str | None = None
STRATEGY_SYMBOLS: list[str] = []
DECIDE = PARAMS = None


def strategy_is_validated(registry: HypothesisRegistry | None = None) -> bool:
    """Vrai seulement si l'hypothèse a passé TOUTES les étapes de validation."""
    if STRATEGY_ID is None:
        return False
    hypothesis = (registry or HypothesisRegistry()).get(STRATEGY_ID)
    return hypothesis is not None and hypothesis.statut == Statut.VALIDEE
