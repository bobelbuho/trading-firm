"""
La porte : dit si un changement peut partir sur main sans Bob.

    python societe/porte.py origin/main HEAD

Code 0 = porte ouverte. Code 1 = un fichier sensible change : demande de fusion.
"""

import subprocess
import sys

SENSIBLES = (
    ".env", ".github/", ".gitignore",
    "societe/porte.py", "societe/journee.py", "societe/journee.bat", "societe/installer.bat",
    "societe/requirements-pc.txt",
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


def main() -> int:
    liste = changements(sys.argv[1], sys.argv[2])
    fichiers = [f for _, f in liste]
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
