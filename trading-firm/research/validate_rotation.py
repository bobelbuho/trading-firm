"""
validate_rotation.py — « rotation par versements » contre un simple
portefeuille monde, avec 50 € au départ puis 50 € par mois.

Deux périodes : A (2006-2018), puis B (2019 - 14/06/2026) ouverte UNE SEULE
FOIS et seulement si A réussit. Aucun ordre, aucun argent.

Usage:
  python research/validate_rotation.py --enregistrer
  python research/validate_rotation.py
"""

import random
import sys
from datetime import date
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backtesting.contribution_engine import ContributionResult, run_contributions
from core.rotation_logic import LOOKBACKS, strongest
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.reports.research_log import ResearchLog

HYPOTHESIS_ID = "rotation_versements_v1"
ASSETS = {"actions US": "SPY", "actions pays développés": "EFA", "actions pays émergents": "EEM",
          "or": "GLD", "obligations d'État US": "IEF"}
WORLD = {"actions US": 0.55, "actions pays développés": 0.35, "actions pays émergents": 0.10}
PERIOD_A = (date(2006, 1, 1), date(2018, 12, 31))
PERIOD_B = (date(2019, 1, 1), date(2026, 6, 14))
MIN_EXCESS = 0.5            # point de rendement annuel en plus du portefeuille monde
MIN_RANDOM_BEATEN = 90.0    # % des tirages au hasard à battre
RANDOM_DRAWS = 1000
VARIATIONS = [(6,), (12,), (3, 6), (6, 12)]


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=HYPOTHESIS_ID,
        nom="Rotation par versements : le versement mensuel va vers l'actif le plus fort, sans vente",
        raison=(
            "Les actifs qui montent depuis plusieurs mois ont tendance à continuer, car les grands "
            "investisseurs se repositionnent lentement. Diriger seulement l'argent neuf vers le plus fort "
            "profite de cet effet sans payer de frais de vente, ce qui compte avec 50 € par mois."
        ),
        prediction=(
            "Avec les mêmes versements, rendement annuel supérieur d'au moins 0,5 point au portefeuille "
            "monde, sans baisse maximale plus forte, et meilleur que 90% de choix au hasard."
        ),
        criteres_echec={
            "excess_return_min": MIN_EXCESS, "random_beaten_min": MIN_RANDOM_BEATEN,
            "max_drawdown": "pas pire que le portefeuille monde",
            "variations": "les 4 réglages voisins battent aussi le portefeuille monde (période A)",
        },
        donnees_test=(
            f"Période B, du {PERIOD_B[0]:%d/%m/%Y} au {PERIOD_B[1]:%d/%m/%Y}, ouverte une seule fois si la "
            "période A réussit. Réserve : la forte hausse récente de l'or et des actions US est connue, d'où "
            "la comparaison à des choix au hasard parmi les mêmes actifs."
        ),
    )


def month_table(series: dict[str, dict[date, float]]) -> tuple[list[date], dict, dict]:
    """(fins de mois, clôtures de fin de mois, clôtures du jour suivant)"""
    days = sorted(set.intersection(*(set(s) for s in series.values())))
    ends = [i for i in range(len(days) - 1) if days[i].month != days[i + 1].month]
    closes = {a: [s[days[i]] for i in ends] for a, s in series.items()}
    buys = {a: [s[days[i + 1]] for i in ends] for a, s in series.items()}
    return [days[i] for i in ends], closes, buys


def months_in(ends: list[date], period: tuple[date, date]) -> range:
    chosen = [i for i, d in enumerate(ends) if period[0] <= d <= period[1]]
    return range(chosen[0], chosen[-1] + 1)


def evaluate(closes: dict, buys: dict, months: range, with_variations: bool, draws: int = RANDOM_DRAWS) -> dict:
    def rotation(lookbacks) -> ContributionResult:
        return run_contributions(buys, months, lambda m: {strongest(closes, m, lookbacks): 1.0})

    rng, names = random.Random(20261219), sorted(buys)
    strategy, world = rotation(LOOKBACKS), run_contributions(buys, months, lambda m: WORLD)
    chance = [run_contributions(buys, months, lambda m: {rng.choice(names): 1.0}).final_value for _ in range(draws)]
    beaten = sum(strategy.final_value > v for v in chance) / len(chance) * 100
    variations = [rotation(v).yearly_return_pct - world.yearly_return_pct for v in VARIATIONS] if with_variations else []
    excess = strategy.yearly_return_pct - world.yearly_return_pct
    failures = []
    if excess < MIN_EXCESS:
        failures.append(f"écart de rendement {excess:+.2f} point, requis +{MIN_EXCESS}")
    if strategy.max_drawdown_pct > world.max_drawdown_pct:
        failures.append(f"baisse {strategy.max_drawdown_pct:.1f}% pire que le monde {world.max_drawdown_pct:.1f}%")
    if beaten < MIN_RANDOM_BEATEN:
        failures.append(f"bat {beaten:.0f}% des choix au hasard, requis {MIN_RANDOM_BEATEN:.0f}%")
    if any(v <= 0 for v in variations):
        failures.append("réglages voisins moins bons que le monde : " + ", ".join(f"{v:+.2f}" for v in variations))
    return {"strategy": strategy, "world": world, "beaten": beaten, "excess": excess,
            "variations": variations, "failures": failures}


def show(label: str, r: dict) -> None:
    print(f"\n=== {label} ===")
    for name, x in (("Rotation", r["strategy"]), ("Monde", r["world"])):
        print(f"{name:9s} versé {x.paid:6.0f}   final {x.final_value:6.0f}   "
              f"rendement {x.yearly_return_pct:+.2f}%/an   pire baisse {x.max_drawdown_pct:.1f}%")
    print(f"Écart {r['excess']:+.2f} point/an ; bat {r['beaten']:.0f}% des choix au hasard")
    if r["variations"]:
        print("Réglages voisins, écart avec le monde : " + ", ".join(f"{v:+.2f}" for v in r["variations"]))
    print("RÉUSSI" if not r["failures"] else "ÉCHEC : " + " ; ".join(r["failures"]))


def metrics(r: dict) -> dict:
    return {"rendement_pct": round(r["strategy"].yearly_return_pct, 2), "monde_pct": round(r["world"].yearly_return_pct, 2),
            "final": round(r["strategy"].final_value), "monde_final": round(r["world"].final_value),
            "baisse_pct": round(r["strategy"].max_drawdown_pct, 1), "monde_baisse_pct": round(r["world"].max_drawdown_pct, 1),
            "hasard_battu_pct": round(r["beaten"], 1), "variations": [round(v, 2) for v in r["variations"]]}


def load() -> dict[str, dict[date, float]]:
    from backtesting.data_loader import fetch_history

    series = {}
    for name, ticker in ASSETS.items():
        bars = {b["timestamp"].date(): b["close"] for b in fetch_history(ticker, "1d", "max")}
        days = sorted(d for d in bars if date(2004, 11, 1) <= d <= PERIOD_B[1])
        print(f"  {name:26s} {ticker}  {len(days)} jours, du {days[0] if days else '?'} au {days[-1] if days else '?'}")
        if len(days) < 5200 or days[0] > date(2004, 12, 15):
            raise SystemExit(f"Données insuffisantes pour {name}. Test annulé, rien n'a été consommé.")
        series[name] = {d: bars[d] for d in days}
    return series


def main() -> None:
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(HYPOTHESIS_ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{HYPOTHESIS_ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    if "--enregistrer" in sys.argv:
        return

    print("Chargement des prix...")
    ends, closes, buys = month_table(load())
    hypothesis = registry.get(HYPOTHESIS_ID)

    result = evaluate(closes, buys, months_in(ends, PERIOD_A), with_variations=True)
    stage = "période A (2006-2018)"
    show(stage, result)
    log.log("STAGE_PASSED" if not result["failures"] else "STAGE_FAILED", HYPOTHESIS_ID, {"stage": "A", "metrics": metrics(result)})
    if not result["failures"]:
        log.log("TEST_SET_ACCESSED", HYPOTHESIS_ID, {"access_count": 1})
        registry.update_statut(HYPOTHESIS_ID, Statut.EN_TEST)
        result = evaluate(closes, buys, months_in(ends, PERIOD_B), with_variations=False)
        stage = "période B (2019-2026)"
        show(stage, result)
        log.log("STAGE_PASSED" if not result["failures"] else "STAGE_FAILED", HYPOTHESIS_ID, {"stage": "B", "metrics": metrics(result)})

    passed = not result["failures"]
    registry.update_statut(HYPOTHESIS_ID, Statut.VALIDEE if passed else Statut.REJETEE)
    if not passed:
        Graveyard(research_log=log).bury(hypothesis, f"Échec en {stage} : " + " ; ".join(result["failures"]), metrics(result))
    print("\nVERDICT :", "VALIDÉE sur l'historique — étape suivante : suivi en démo" if passed else f"REJETÉE en {stage}")


if __name__ == "__main__":
    main()
