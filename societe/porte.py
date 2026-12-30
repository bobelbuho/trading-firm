"""
La porte : dit si un changement peut partir sur main sans Bob.

    python societe/porte.py origin/main HEAD

Code 0 = porte ouverte. Code 1 = un fichier sensible change : demande de fusion.
"""

import re
import subprocess
import sys

SENSIBLES = (
    ".env", ".github/", ".gitignore",
    "societe/porte.py", "societe/journee.py", "societe/journee.bat", "societe/installer.bat",
    "societe/robot/mise_a_jour.py", "societe/robot/installer-robot.bat",
    "societe/requirements-pc.txt", "societe/outils-approuves.txt",
    "trading-firm/config/settings.py", "trading-firm/config/strategy.py",
    "trading-firm/core/risk_logic.py", "trading-firm/core/lot_sizing.py",
    "trading-firm/agents/risk_manager.py", "trading-firm/agents/execution_agent.py",
    "trading-firm/agents/daily_strategy_agent.py", "trading-firm/agents/supervisor.py",
    "trading-firm/brokers/", "trading-firm/main.py",
    "trading-firm/research/data/", "trading-firm/research/hypotheses/", "trading-firm/research/validation/",
    "trading-firm/tests/test_securite.py", "trading-firm/tests/test_societe.py",
    "resultats/",
)


def bloquants(fichiers: list[str]) -> list[str]:
    return [f for f in fichiers if f.startswith(SENSIBLES)]


def changements(base: str, tete: str) -> list[tuple[str, str]]:
    """(statut, fichier). --no-renames : un fichier déplacé compte comme supprimé puis ajouté."""
    r = subprocess.run(["git", "diff", "--no-renames", "--name-status", "-z", f"{base}...{tete}"],
                       capture_output=True, text=True, encoding="utf-8", check=True)
    morceaux = [m for m in r.stdout.split("\0") if m]
    return list(zip(morceaux[::2], morceaux[1::2]))


def contenu(version: str, chemin: str) -> list[str]:
    r = subprocess.run(["git", "show", f"{version}:{chemin}"], capture_output=True, text=True, encoding="utf-8")
    lignes = r.stdout.splitlines() if r.returncode == 0 else []
    return [l.strip() for l in lignes if l.strip() and not l.strip().startswith("#")]


def ajouts_approuves(avant: list[str], apres: list[str], approuves: list[str]) -> bool:
    """Vrai si on ne fait qu'AJOUTER des outils de la liste, sous la forme nom ou nom>=version (ou ==)."""
    if any(l not in apres for l in avant):
        return False
    for ligne in (l for l in apres if l not in avant):
        m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)((>=|==)[0-9][0-9A-Za-z.]*)?", ligne)
        if not m or m.group(1).lower() not in {a.lower() for a in approuves}:
            return False
    return True


def main() -> int:
    base, tete = sys.argv[1], sys.argv[2]
    liste = changements(base, tete)
    fichiers = [f for _, f in liste]
    exig = "societe/requirements-pc.txt"
    # La liste approuvée est lue dans la version de départ : un changement ne peut pas s'approuver lui-même.
    if exig in fichiers and ajouts_approuves(contenu(base, exig), contenu(tete, exig),
                                             contenu(base, "societe/outils-approuves.txt")):
        fichiers.remove(exig)
    # Une épreuve déjà écrite ne se retouche pas : seuls les nouveaux scripts passent.
    retouches = [f for s, f in liste if s != "A" and f.startswith("trading-firm/research/validate_")]
    bloque = bloquants(fichiers) + retouches
    if bloque:
        print("PORTE FERMÉE, Bob doit accepter :", *bloque, sep="\n  ")
        return 1
    print(f"PORTE OUVERTE ({len(fichiers)} fichiers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
