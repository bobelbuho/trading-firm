"""
Épreuve unique de la règle `rebond_v1` du robot fictif, corrigée après l'objection du Contrôle du 29/12/2026 (23h12).

Même règle, mêmes frais et mêmes calculs que validate_rebond_horaire.py, qui n'a jamais été passée et ne doit PAS l'être.
Ce qui change : le bitcoin de 07/2024 à 08/2026, déjà vu, est exclu ; 28 essais ; la comparaison au hasard n'est plus une preuve,
seulement une information ; les quatre prix sont gardés pour que le Contrôle puisse tout recalculer.
Usage: python research/validate_rebond_horaire_v2.py
"""

import gzip
import hashlib
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from research import validate_rebond_horaire as base
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.reports.research_log import ResearchLog

ID, ESSAIS = "rebond_horaire_v2", 28
DEJA_VU = {"BTC": ("2024-07-01", "2026-09-01")}
GARDES = Path(__file__).resolve().parent.parent.parent / "resultats"


def build_hypothesis() -> Hypothesis:
    h = base.build_hypothesis()
    return Hypothesis(
        id=ID, nom=h.nom, raison=h.raison, prediction="Achetée une heure de chute, la monnaie remonte assez en 24 h pour payer 1,6 % de frais.",
        criteres_echec={"trades_min": base.TRADES_MIN, "net_par_trade_min": 0.0, "p_max": base.P_MAX,
                        "net_apres_publication_min": 0.0, "chaque_monnaie": "net positif"},
        donnees_test="Binance, BTCUSDT et ETHUSDT heure par heure, 01/01/2021 au 28/12/2026, SANS les achats de bitcoin du 01/07/2024 au "
                     "31/08/2026. Déjà vus avant : bitcoin horaire sur 730 jours (Turtle Soup, 08/2026) et en 5 minutes sur 60 jours "
                     "(cointégration, 07/2026), tous deux dans la partie exclue ; éther journalier jusqu'à fin 2022 avec « acheter après un "
                     "choc de baisse » (analyse du 27/12/2026) ; bitcoin et éther journaliers avec des règles de tendance.",
    )


def achats(b: dict) -> pd.DataFrame:
    morceaux = []
    for m, d in b.items():
        t = base.trades(d, *base.signaux(d)).assign(monnaie=m)
        if m in DEJA_VU:
            debut, fin = DEJA_VU[m]
            t = t[(t["entree"] < debut) | (t["entree"] >= fin)]
        morceaux.append(t)
    return pd.concat(morceaux).sort_values("entree", ignore_index=True)


def juger(b: dict) -> dict:
    t = achats(b)
    out = {"trades": len(t)}
    if len(t) < base.TRADES_MIN:
        return out | {"echecs": [f"{len(t)} trades, {base.TRADES_MIN} requis"]}
    t["net"] = base.net(t["rapport"], base.FRAIS)
    pc = lambda x: round(float(x) * 100, 3)
    out |= {"net_par_trade_pct": pc(t["net"].mean()), "gagnants_pct": round(float((t["net"] > 0).mean() * 100), 1),
            "p": round(base.p_semaines(t), 5)}
    out["p_corrigee"] = round(min(1.0, out["p"] * ESSAIS), 4)
    apres = t[t["entree"] >= base.PUBLICATION]["net"]
    out["net_apres_publication_pct"] = pc(apres.mean()) if len(apres) else None
    out |= {f"net_{m}_pct": pc(x.mean()) for m, x in t.groupby("monnaie")["net"]}
    nombre = {m: int((t["monnaie"] == m).sum()) for m in b}
    out["info_hasard_battu_pct"] = round(float((base.hasard(b, nombre) < t["net"].mean()).mean() * 100), 1)
    out |= {f"info_net_frais_{f:.1%}": pc(base.net(t["rapport"], f).mean()) for f in base.FRAIS_AFFICHES}
    out["info_par_an"] = {int(a): [len(x), pc(x.mean())] for a, x in t.groupby(t["entree"].dt.year)["net"]}
    echecs = []
    if out["net_par_trade_pct"] <= 0:
        echecs.append(f"perd {-out['net_par_trade_pct']} % par trade après frais")
    if out["p"] >= base.P_MAX:
        echecs.append(f"p = {out['p']}, requis moins de {base.P_MAX}")
    if out["net_apres_publication_pct"] is None or out["net_apres_publication_pct"] <= 0:
        echecs.append("ne gagne pas depuis la publication de l'étude")
    echecs += [f"perd sur {m}" for m in b if out.get(f"net_{m}_pct", -1) <= 0]
    return out | {"echecs": echecs}


def garder(monnaie: str, b: pd.DataFrame, dossier: Path = GARDES) -> None:
    texte = b[list("ohlc")].to_csv(float_format="%.8g", lineterminator="\n")
    dossier.mkdir(exist_ok=True)
    (dossier / f"prix_horaires_{monnaie}.csv.gz").write_bytes(gzip.compress(texte.encode(), mtime=1))
    print(f"  {monnaie} : ouverture, haut, bas, clôture gardés, empreinte {hashlib.sha256(texte.encode()).hexdigest()[:12]}")


def main() -> None:
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    prix = {m: base.verifier(m, base.telecharger(m)) for m in base.MONNAIES}
    for m, b in prix.items():
        garder(m, b)
    r = juger(prix)
    passed = not r["echecs"]
    log.log("STAGE_PASSED" if passed else "STAGE_FAILED", ID, {"stage": "vague 6 bis", "metrics": r})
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
