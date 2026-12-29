"""
Évite tout clic à Bob. Toutes les 30 minutes, regarde si GitHub a du nouveau pour le PC (dossier societe/ :
robot, épreuves à passer). Si oui, demande à Windows de lancer la routine habituelle, celle de 22h47.

Ne télécharge et n'exécute rien lui-même : journee.py reste le seul chemin (mise à jour, tests, épreuves, envoi).
Une même version n'est demandée qu'une fois ; en cas d'échec, la routine du soir prend le relais.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent.parent
NOTE = RACINE / "journal" / "robot" / "derniere_version_demandee.txt"
VERROU = RACINE / ".git" / "journee.verrou"
TACHE = "Bacame Corp - journee"
ATTENTE = 30 * 60


def commande(*c: str) -> str:
    r = subprocess.run(c, cwd=RACINE, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise OSError(r.stderr.strip()[:200])
    return r.stdout.strip()


def verifier(lancer=commande, maintenant: float | None = None) -> str:
    maintenant = maintenant or time.time()
    if NOTE.exists() and maintenant - NOTE.stat().st_mtime < ATTENTE:
        return "trop tôt"
    if VERROU.exists() and maintenant - VERROU.stat().st_mtime < 3 * 3600:
        return "routine en cours"
    deja = NOTE.read_text(encoding="utf-8") if NOTE.exists() else ""
    NOTE.parent.mkdir(parents=True, exist_ok=True)
    NOTE.write_text(deja, encoding="utf-8")         # remet le compteur des 30 minutes à zéro, même si la suite échoue
    lancer("git", "fetch", "-q", "origin", "main")
    version = lancer("git", "rev-parse", "FETCH_HEAD")
    if version == deja or not lancer("git", "diff", "--name-only", "HEAD...FETCH_HEAD", "--", "societe"):
        return "rien de neuf"
    lancer("schtasks", "/Run", "/TN", TACHE)
    NOTE.write_text(version, encoding="utf-8")
    return "routine lancée"


def sans_risque() -> None:
    """Une panne ici ne doit jamais gêner le robot."""
    if sys.platform != "win32":
        return
    try:
        verifier()
    except Exception as e:
        try:
            (NOTE.parent / "mise_a_jour_erreur.txt").write_text(f"{time.ctime()} {type(e).__name__} {e}", encoding="utf-8")
        except OSError:
            pass
