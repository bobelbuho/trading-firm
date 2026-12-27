"""
Suivi fictif de « trois baisses » sur le S&P 500 : aucun ordre, aucun argent.

Chaque jour de bourse terminé ajoute UNE ligne à resultats/observation_trois_baisses.csv.
Une ligne écrite n'est jamais modifiée. « direct » = notée le jour même ou le lendemain ;
« rattrape » = notée plus tard, donc moins probante.
"""

import csv
import json
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "trading-firm"))

DEBUT = date(2026, 12, 28)
CHAMPS = ["jour", "cloture", "position_voulue", "gain_net", "note_le", "type"]
NEW_YORK = ZoneInfo("America/New_York")


def jours_termines(prix, maintenant: datetime):
    """Retire la bougie du jour tant que la bourse de New York n'a pas fermé."""
    ny = maintenant.astimezone(NEW_YORK)
    dernier = ny.date() if ny.time() >= time(16, 30) else ny.date() - timedelta(days=1)
    return prix[[d.date() <= dernier for d in prix.index]]


def lire(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def mettre_a_jour(prix, chemin: Path, maintenant: datetime) -> dict:
    from research.labo.strategies import FRAIS_CFD, h8_position
    from research.validate_trois_baisses import FINANCEMENT

    prix = jours_termines(prix, maintenant)
    if len(prix) < 260:
        raise ValueError(f"seulement {len(prix)} jours de prix, 260 nécessaires")
    position = h8_position(prix)
    lignes = lire(chemin)
    connus = {l["jour"] for l in lignes}
    dernier_connu = max(connus, default="")
    nouvelles = []
    for i in range(1, len(prix)):
        jour = prix.index[i].date()
        if jour < DEBUT or jour.isoformat() <= dernier_connu:
            continue
        # La position tenue ce jour-là est celle NOTÉE la veille, pas celle recalculée après coup.
        precedentes = lignes + nouvelles
        tenue = float(precedentes[-1]["position_voulue"]) if precedentes else 0.0
        avant = float(precedentes[-2]["position_voulue"]) if len(precedentes) > 1 else 0.0
        duree = (prix.index[i] - prix.index[i - 1]).days
        gain = tenue * (prix.iloc[i] / prix.iloc[i - 1] - 1 - FINANCEMENT * duree / 365) - abs(tenue - avant) * FRAIS_CFD
        retard = (maintenant.astimezone(NEW_YORK).date() - jour).days
        nouvelles.append({"jour": jour.isoformat(), "cloture": round(float(prix.iloc[i]), 2),
                          "position_voulue": int(position.iloc[i]), "gain_net": round(gain, 6),
                          "note_le": maintenant.isoformat(timespec="minutes"),
                          "type": "direct" if retard <= 1 else "rattrape"})
    if nouvelles or not chemin.exists():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        neuf = not chemin.exists()
        with chemin.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, CHAMPS)
            if neuf:
                w.writeheader()
            w.writerows(nouvelles)
    toutes = lignes + nouvelles
    capital = 1.0
    for l in toutes:
        capital *= 1 + float(l["gain_net"])
    entrees = sum(1 for a, b in zip([{"position_voulue": 0}] + toutes, toutes)
                  if int(b["position_voulue"]) and not int(a["position_voulue"]))
    return {"dernier_jour": prix.index[-1].date().isoformat(), "position_voulue": int(position.iloc[-1]),
            "jours_suivis": len(toutes), "jours_en_direct": sum(l["type"] == "direct" for l in toutes),
            "entrees": entrees, "gain_net_pct": round((capital - 1) * 100, 3), "argent_reel": False}


def main() -> None:
    import pandas as pd
    from backtesting.data_loader import fetch_history

    bougies = fetch_history("^GSPC", "1d", "3y")
    prix = pd.Series({pd.Timestamp(b["timestamp"].date()): b["close"] for b in bougies}).sort_index()
    r = mettre_a_jour(prix, RACINE / "resultats" / "observation_trois_baisses.csv", datetime.now(ZoneInfo("UTC")))
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
