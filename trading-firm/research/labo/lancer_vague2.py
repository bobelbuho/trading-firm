"""Vague 2 de PROTOCOLE.md. Usage: python -m research.labo.lancer_vague2"""

import json
from pathlib import Path

from research.labo import stats
from research.labo import strategies as s
from research.labo.donnees import actions_us_journalier, vix_journalier

SORTIE = Path(__file__).with_name("resultats_vague2.json")
PERIODES = {"H7": ("1951", "1988", "1989", "2022"), "H8": ("1990", "2008", "2009", "2022"),
            "H9": ("1990", "2008", "2009", "2022")}
ESSAIS = 19


def mesurer(x) -> dict:
    trades = int(((x != 0) & (x.shift() == 0)).sum())
    return {"gain_net_an": round(stats.cagr(x) * 100, 3), "sharpe": round(stats.sharpe(x, 0 * x), 3),
            "baisse": round(stats.max_drawdown(x) * 100, 2), "trades": trades,
            "jours_investis_pct": round(float((x != 0).mean() * 100), 1), "p": round(stats.p_moyenne_positive(x), 5)}


def ok(m: dict) -> bool:
    return m["gain_net_an"] > 0 and m["sharpe"] >= 0.40


def main() -> None:
    if SORTIE.exists():
        raise SystemExit("Déjà lancé. Voir resultats_vague2.json")
    d = actions_us_journalier()
    series = {"H7": s.h7_fin_de_mois(d), "H8": s.h8_trois_baisses(d), "H9": s.h9_peur(d["1990":], vix_journalier())}
    out = {}
    for nom, x in series.items():
        a, b, c, e = PERIODES[nom]
        m = mesurer(x[a:b])
        out[nom] = {"mise_au_point": m, "reserve": mesurer(x[c:e]) if ok(m) and m["p"] < 0.10 else None, "verdict": "REJETÉE"}
    corrigees = stats.holm({n: v["reserve"]["p"] for n, v in out.items() if v["reserve"]}, ESSAIS)
    for nom, p in corrigees.items():
        out[nom]["p_corrigee"] = round(p, 4)
        if ok(out[nom]["reserve"]):
            out[nom]["verdict"] = "PROUVÉE" if p < 0.05 else "PROMETTEUSE"
    SORTIE.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
