"""
Résumé de l'épreuve `volume_et_hausse_6_72`, pour que le Contrôle puisse la juger sans avoir les prix.
Lancé par collecter_prix.py, sur le PC, APRÈS le verdict. Aucun téléchargement, aucun ordre.

L'épreuve n'est ni relancée ni modifiée : on relit les prix qu'elle a gardés dans journal/, si leur empreinte est
celle qu'elle a publiée. Écrit une seule fois deux fichiers, sans aucun prix (le dépôt est public) :
- resume_volume_et_hausse_6_72.csv : par monnaie, dates, trous de financement, nombre de trades ;
- semaines_volume_et_hausse_6_72.csv : gain net par semaine et par monnaie, puis le total et le total moins
  l'exposition constante. Ce dernier n'est donné qu'en total : par monnaie, il permettrait de retrouver ses prix.
"""

import gzip
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

RACINE = Path(__file__).resolve().parent.parent.parent
ID = "volume_et_hausse_6_72"
STATUTS = RACINE / "trading-firm" / "research" / "data" / "hypotheses.json"
RESULTATS, GARDES = RACINE / "resultats", RACINE / "journal" / "epreuve_volume_et_hausse"


def verdict_rendu(statuts: Path) -> bool:
    if not statuts.exists():
        return False
    return any(h["id"] == ID and h["statut"].upper() in ("VALIDEE", "REJETEE") for h in json.loads(statuts.read_text(encoding="utf-8")))


def relire(texte: str, gardes: Path) -> dict:
    """Les prix de l'épreuve, monnaie par monnaie. Erreur si un seul fichier n'a pas l'empreinte publiée."""
    import pandas as pd

    source = re.search(r"^Source des prix : (contrats|comptant)$", texte, re.M)
    empreintes = re.findall(r"^\s*([A-Z]+) : empreinte ([0-9a-f]{12})$", texte, re.M)
    if not source or not empreintes:
        raise ValueError("empreintes non publiées")
    prix = {}
    for m, attendue in empreintes:
        brut = gzip.decompress((gardes / f"{source[1]}_{m}.csv.gz").read_bytes())
        if hashlib.sha256(brut).hexdigest()[:12] != attendue:
            raise ValueError(f"{m}, empreinte différente")
        prix[m] = pd.read_csv(io.BytesIO(brut), index_col=0, parse_dates=True)
    return prix


def calculer(prix: dict) -> tuple:
    """(résumé par monnaie, gains par semaine), avec les fonctions de l'épreuve, telles quelles."""
    import numpy as np
    import pandas as pd

    from research import validate_volume_et_hausse_6_72 as ep

    lignes, semaines = [], {}
    for m, d in prix.items():
        # L'épreuve met exactement 15 % par an quand le vrai taux manque : c'est ce qui le trahit ici.
        vrai = ~np.isclose(d.f.to_numpy(), ep.FINANCEMENT / 8766, rtol=1e-8, atol=0)
        juge, tenu, (debuts, durees) = np.asarray(d.index >= ep.DEBUT), np.zeros(len(d), bool), ep.debuts(d)
        for i, n in zip(debuts, durees):
            tenu[i + 1:i + 1 + n] = True
        part = lambda ou: round(float(vrai[ou].mean() * 100), 2) if ou.any() else ""
        lignes.append({"monnaie": m, "debut": d.index[0], "fin": d.index[-1],
                       "jusqu_au_bout": "oui" if d.index[-1] >= pd.Timestamp(ep.FIN) - pd.Timedelta(hours=1) else "non",
                       "heures_jugees": int(juge.sum()), "vrai_financement_pct": part(juge),
                       "heures_tenues": int(tenu.sum()), "vrai_financement_heures_tenues_pct": part(tenu), "trades": len(debuts)})
        semaines[m] = ep.portefeuille({m: d})[0].resample("W").sum()
    net, ecart = ep.portefeuille(prix)
    semaines |= {"total": net.resample("W").sum(), "total_moins_exposition_constante": ecart.resample("W").sum()}
    return pd.DataFrame(lignes), pd.DataFrame(semaines)


def resumer(statuts: Path = STATUTS, resultats: Path = RESULTATS, gardes: Path = GARDES) -> str | None:
    """None tant qu'il n'y a pas de verdict. Une panne donne un message, jamais une erreur."""
    try:
        if not verdict_rendu(statuts):
            return None
        resume, semaines = (resultats / f"{x}_{ID}.csv" for x in ("resume", "semaines"))
        if resume.exists() and semaines.exists():
            return "déjà publié"
        texte = (resultats / f"epreuve_validate_{ID}.txt").read_text(encoding="utf-8")
        a, b = calculer(relire(texte, gardes))
        publies = (resultats / f"trades_{ID}.csv").read_text(encoding="utf-8").count("\n") - 1
        if publies != a.trades.sum():
            return f"non publié, {a.trades.sum()} trades au lieu de {publies}"
        for chemin, contenu in ((semaines, b.to_csv(index_label="semaine_finie_le", float_format="%.8f", lineterminator="\n")),
                                (resume, a.to_csv(index=False, lineterminator="\n"))):
            temporaire = gardes / (chemin.name + ".tmp")       # hors de resultats/ : un reste de panne n'est jamais envoyé
            temporaire.write_text(contenu, encoding="utf-8", newline="")
            os.replace(temporaire, chemin)
        return f"{len(a)} monnaies publiées"
    except ValueError as e:
        return f"non publié ({str(e)[:60]})"
    except Exception as e:
        return f"non publié ({type(e).__name__})"


if __name__ == "__main__":
    print("Résumé de l'épreuve :", resumer() or "pas encore de verdict")
