"""
Après une épreuve groupée qui reçoit une stratégie, calcule seul les conditions fixées d'avance (research/labo/conditions.py).
Une fois par épreuve. Aucun prix publié, aucun ordre. Si rien n'est reçu, rien n'est calculé.
"""

import csv
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent.parent
EPREUVES = (("grande_epreuve_2027_01_v4", "validate_grande_epreuve_2027_01_v4", False), ("prevision_2027_01_v2", "validate_prevision_2027_01_v2", True))


def a_faire(racine: Path = RACINE) -> list[tuple]:
    out = []
    for identifiant, script, huit in EPREUVES:
        resultat, sortie = racine / "resultats" / f"{identifiant}.csv", racine / "resultats" / f"{identifiant}_conditions.csv"
        if resultat.exists() and not sortie.exists():
            recues = [x["id"] for x in csv.DictReader(resultat.open(encoding="utf-8")) if x["avis"] == "REÇUE"]
            if recues:
                out.append((identifiant, script, huit, recues, sortie))
    return out


def calculer(travail: tuple, racine: Path = RACINE) -> None:
    identifiant, script, huit, recues, sortie = travail
    sys.path.insert(0, str(racine / "trading-firm"))
    from importlib import import_module
    conditions, epreuve = import_module("research.labo.conditions"), import_module(f"research.{script}")
    lignes = conditions.verifier(racine / "journal" / identifiant, [s for s in epreuve.strategies() if s.nom in recues], huit)
    tmp = sortie.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(lignes[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    tmp.replace(sortie)


def sans_risque() -> None:
    """Une panne ici ne gêne jamais le robot ; nouvel essai une heure plus tard."""
    if sys.platform != "win32":
        return
    note = RACINE / "journal" / "conditions_erreur.txt"
    if note.exists() and time.time() - note.stat().st_mtime < 3600:
        return
    try:
        for travail in a_faire()[:1]:
            calculer(travail)
        note.unlink(missing_ok=True)
    except Exception as e:
        try:
            note.write_text(f"{time.ctime()} {type(e).__name__} {e}", encoding="utf-8")
        except OSError:
            pass
