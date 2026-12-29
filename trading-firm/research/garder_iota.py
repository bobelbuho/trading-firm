"""
Garde les prix IOTA de Binance utilisés par l'épreuve `tendance_crypto_v2`, pour que le Contrôle
puisse la recalculer. Lancé par collecter_prix.py, sur le PC. Aucun compte, aucun ordre.

Rien n'est écrit si les prix ne redonnent pas l'empreinte publiée le soir de l'épreuve
(resultats/epreuve_validate_tendance_crypto_v2_sources.txt). L'épreuve n'est pas relancée.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from research.validate_tendance_crypto_v2 import empreinte
from research.validate_tendance_crypto_v2_sources import binance

EMPREINTE = "1decaa59c636"
SORTIE = Path(__file__).resolve().parent.parent.parent / "resultats" / "prix_iota_binance.csv"


def relire(chemin: Path) -> pd.Series:
    return pd.read_csv(chemin, index_col="jour", parse_dates=["jour"])["cloture_usdt"]


def garder(chemin: Path = SORTIE, telecharger=binance, attendue: str = EMPREINTE) -> str:
    """Écrit le fichier une seule fois. Une panne donne un message, jamais une erreur."""
    temporaire = chemin.with_suffix(".tmp")
    try:
        if chemin.exists():
            return "déjà gardé" if empreinte(relire(chemin)) == attendue else "FICHIER MODIFIÉ, à vérifier"
        s = telecharger("IOTA")
        if empreinte(s) != attendue:
            return f"non gardé, empreinte {empreinte(s)} au lieu de {attendue}"
        s.rename("cloture_usdt").to_csv(temporaire, index_label="jour", date_format="%Y-%m-%d", lineterminator="\n")
        if empreinte(relire(temporaire)) != attendue:
            return "non gardé, relecture différente"
        temporaire.replace(chemin)
        return f"{len(s)} jours gardés, empreinte conforme"
    except Exception as e:
        return f"non gardé ({type(e).__name__})"
    finally:
        temporaire.unlink(missing_ok=True)


if __name__ == "__main__":
    print("IOTA :", garder())
