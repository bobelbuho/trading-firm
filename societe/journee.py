"""
La journée de la société sur le PC de Bob. Lancée chaque soir par Windows.

1. récupère la dernière version   2. lance les tests   3. passe les épreuves en attente
4. note le suivi fictif, s'il en reste un   5. télécharge les prix   6. envoie les résultats sur GitHub

Aucun ordre au courtier, aucun argent, aucun mot de passe lu. Si les tests ratent,
rien d'autre n'est lancé et l'erreur est envoyée.
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
RESULTATS = RACINE / "resultats"
VERROU = RACINE / ".git" / "journee.verrou"
ENV = {**os.environ, "PYTHONUTF8": "1", "GIT_TERMINAL_PROMPT": "0"}
SUIVI = "trois_baisses_v1"      # hypothèse suivie sans argent par observation.py
A_ENVOYER = ["resultats", "trading-firm/research/data/hypotheses.json",
             "trading-firm/research/data/graveyard.json", "trading-firm/research/data/research_log.jsonl"]


def lancer(commande: list[str], dossier: Path = RACINE, minutes: int = 20) -> tuple[bool, str]:
    try:
        r = subprocess.run(commande, cwd=dossier, env=ENV, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=minutes * 60)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, f"arrêté après {minutes} minutes"
    except OSError as e:
        return False, str(e)


def fin(texte: str, taille: int = 400) -> str:
    """Les dernières lignes, sans le chemin personnel : le dépôt est public."""
    texte = re.sub(r"//[^/@\s]+@", "//", texte)      # aucun identifiant dans une adresse
    for chemin, nom in ((str(RACINE), "<projet>"), (str(Path.home()), "<perso>")):
        # Le même dossier peut s'écrire C:\\Users, C:\\\\Users (message Python) ou C:/Users, en majuscules ou non.
        motif = r"[\\/]+".join(re.escape(m) for m in re.split(r"[\\/]+", chemin) if m)
        texte = re.sub(r"[\\/]*" + motif, nom, texte, flags=re.IGNORECASE) if motif else texte
    return texte[-taille:]


def statuts() -> dict[str, str]:
    chemin = RACINE / "trading-firm" / "research" / "data" / "hypotheses.json"
    if not chemin.exists():
        return {}
    return {h["id"]: h["statut"] for h in json.loads(chemin.read_text(encoding="utf-8"))}


def en_attente(epreuves: list[dict], connus: dict[str, str]) -> list[dict]:
    """Une épreuve ne se passe qu'une fois : seules les absentes et les PROPOSEE restent."""
    return [e for e in epreuves if connus.get(e["id"], "PROPOSEE").upper() == "PROPOSEE"]


def suivre(connus: dict[str, str]) -> bool:
    """Une hypothèse rejetée n'est plus suivie : ses lignes ne prouveraient plus rien."""
    return connus.get(SUIVI, "").upper() != "REJETEE"


def script_valide(script: str) -> bool:
    dossier = RACINE / "trading-firm" / "research"
    chemin = (RACINE / "trading-firm" / script).resolve()
    return chemin.parent == dossier.resolve() and chemin.name.startswith("validate_") and chemin.is_file()


def travailler(etat: dict) -> None:
    python = sys.executable
    exig = RACINE / "societe" / "requirements-pc.txt"
    avant = exig.read_bytes()
    ok, sortie = lancer(["git", "pull", "--rebase", "--autostash"])
    if not ok:
        lancer(["git", "rebase", "--abort"])
        etat["erreurs"].append("mise à jour impossible : " + fin(sortie))
    if exig.read_bytes() != avant:
        ok, sortie = lancer([python, "-m", "pip", "install", "-q", "-r", str(exig)])
        if not ok:
            etat["erreurs"].append("installation : " + fin(sortie))

    ok, sortie = lancer([python, "-m", "pytest", "-q"], RACINE / "trading-firm")
    etat["tests"] = "réussis" if ok else "ratés"
    if not ok:
        etat["erreurs"].append("tests ratés, rien d'autre n'est lancé : " + fin(sortie, 1500))
        return

    epreuves = json.loads((RACINE / "societe" / "epreuves.json").read_text(encoding="utf-8"))
    for e in en_attente(epreuves, statuts()):
        if not script_valide(e["script"]):
            etat["erreurs"].append(f"épreuve refusée : {e['script']}")
            continue
        ok, sortie = lancer([python, e["script"]], RACINE / "trading-firm", 40)
        (RESULTATS / f"epreuve_{Path(e['script']).stem}.txt").write_text(fin(sortie, 6000) + "\n", encoding="utf-8")
        etat["epreuves"][e["id"]] = statuts().get(e["id"], "pas passée")
        if not ok:
            etat["erreurs"].append(f"épreuve {e['id']} : " + fin(sortie))

    if suivre(statuts()):
        ok, sortie = lancer([python, "societe/observation.py"])
        if ok:
            etat["observation"] = json.loads(sortie.splitlines()[-1])
        else:
            etat["erreurs"].append("suivi fictif : " + fin(sortie))
    else:
        etat["observation"] = f"arrêté, {SUIVI} est REJETEE"

    ok, sortie = lancer([python, "research/collecter_prix.py"], RACINE / "trading-firm", 30)
    etat["prix"] = fin(sortie, 200).splitlines()[-1] if ok and sortie else "échec"
    if etat["prix"] == "échec":
        etat["erreurs"].append("prix : " + (fin(sortie) or "aucune réponse de la collecte"))


def envoyer() -> bool:
    lancer(["git", "add", "--", *[c for c in A_ENVOYER if (RACINE / c).exists()]])
    propre, _ = lancer(["git", "diff", "--cached", "--quiet"])
    if not propre:
        lancer(["git", "commit", "-m", f"Résultats du PC, {datetime.now():%d/%m/%Y}"])
    for _ in range(2):
        ok, sortie = lancer(["git", "push", "origin", "HEAD:main"], minutes=5)
        if ok:
            return True
        ok, _ = lancer(["git", "pull", "--rebase", "--autostash"], minutes=5)
        if not ok:
            lancer(["git", "rebase", "--abort"])
    print("ENVOI IMPOSSIBLE :", fin(sortie))
    return False


def main() -> int:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    if VERROU.exists() and datetime.now().timestamp() - VERROU.stat().st_mtime < 3 * 3600:
        print("Déjà en cours.")
        return 0
    VERROU.write_text("en cours")
    RESULTATS.mkdir(exist_ok=True)
    etat = {"debut": datetime.now(timezone.utc).isoformat(timespec="minutes"), "tests": "non lancés",
            "epreuves": {}, "observation": None, "prix": None, "argent_reel": False, "erreurs": []}
    try:
        try:
            travailler(etat)
        except Exception as e:
            etat["erreurs"].append(f"imprévu : {type(e).__name__} {fin(str(e))}")
        etat["fin"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
        (RESULTATS / "etat.json").write_text(json.dumps(etat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(etat, ensure_ascii=False, indent=2))
        envoye = envoyer()
        print("Résultats envoyés sur GitHub." if envoye else "Résultats gardés sur le PC, nouvel essai demain.")
        return 0 if envoye and not etat["erreurs"] else 1
    finally:
        VERROU.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
