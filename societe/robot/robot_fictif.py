"""
Robot de day trading FICTIF, lancé toutes les 5 minutes par Windows. Vrais prix de Kraken, argent inventé.

Il achète, vend, pose les stops et gère le portefeuille seul. Il ne peut PAS passer d'ordre réel :
il ne lit que deux adresses publiques, sans compte, sans clé et sans mot de passe.

    python societe/robot/robot_fictif.py          un tour
    python societe/robot/robot_fictif.py --sans-page   un tour, sans refaire le tableau

Règles figées le 29/12/2026, avant le premier tour (PROTOCOLE.md). Changer une règle = nouveau nom, nouvelle poche.
Limites de sécurité resserrées le 31/12/2026 avec l'accord de Bob : règles d'achat et de vente inchangées.
"""

import csv
import hashlib
import html
import json
import os
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from usine import sans_chemin

RACINE = Path(__file__).resolve().parent.parent.parent
VIVANT = RACINE / "journal" / "robot"       # état du robot, jamais envoyé sur GitHub
COPIE = RACINE / "resultats"                # copie envoyée chaque soir par journee.py
API = "https://api.kraken.com/0/public/"
MONNAIES = {"BTC": "XBTEUR", "ETH": "ETHEUR"}

FRAIS = 0.008                 # Kraken Pro, ordre immédiat, premier palier (juillet 2026)
POCHE = 325.0                 # deux stratégies x 325 = 650 €
STRATEGIES = ("rebond_v1", "cassure_v1")    # le portefeuille
ARRETEES = {"rebond_v1": "rejetée par l'épreuve sur prix passés le 29/12/2026"}     # plus d'achat ; la poche reste visible
TEMOINS = ("hasard", "garder")              # pour comparer, hors portefeuille
RISQUE = 0.005                # part de la poche perdue si le stop est touché, hors frais (limite de settings.py)
PART_MAX = 0.125              # par monnaie et par poche : 25 % du portefeuille au plus, jamais de levier
ORDRE_MIN = 5.0
PERTE_JOUR = 0.01             # au-delà, plus d'achat jusqu'au lendemain (UTC)
BAISSE_MAX = 0.05             # au-delà, tout est vendu et le robot attend Bob
FAMILLES = {"rebond_v1": "achat après une chute", "cassure_v1": "cassure"}      # idées qui se ressemblent = même famille
RISQUE_FAMILLE = 0.005        # part du portefeuille qu'une famille peut perdre en tout si ses stops sont touchés, frais compris
JOURS_MIN = 90                # jours de suivi avant tout jugement
JUGER_APRES = 30              # trades avant de pouvoir mettre une stratégie en pause
FRAICHEUR = timedelta(minutes=20)           # un signal plus vieux est perdu, jamais rejoué
CHAMPS = ["heure", "poche", "monnaie", "action", "prix", "montant", "frais", "gain_net", "raison"]
CHAMPS_RATES = ["heure", "poche", "monnaie", "pourquoi", "prix", "sortie", "prix_sortie", "net_pct", "raison_sortie"]


# ---------- Règles : bougies d'une heure TERMINÉES [(début, ouv, haut, bas, clôture)] ----------
def _ecart(b: list) -> float:
    """Agitation horaire des 168 heures AVANT la dernière bougie."""
    c = [x[4] for x in b[-170:-1]]
    return statistics.stdev(c[i] / c[i - 1] - 1 for i in range(1, len(c)))


def rebond_v1(monnaie: str, b: list) -> dict | None:
    """Achat après une chute horaire de plus de 3 écarts. Stop 5 écarts plus bas, sortie après 24 h."""
    e = _ecart(b)
    if b[-1][4] / b[-2][4] - 1 < -3 * e:
        return {"stop_pct": 5 * e, "heures": 24, "raison": "chute brutale"}


def cassure_v1(monnaie: str, b: list) -> dict | None:
    """Achat à la 1re clôture au-dessus du plus haut des 2 premières heures du jour (UTC). Sortie à 23 h."""
    jour = b[-1][0].date()
    auj = [x for x in b if x[0].date() == jour]
    if len(auj) < 3 or auj[0][0].hour != 0 or auj[1][0].hour != 1 or auj[-1][0].hour >= 20:
        return None
    haut, bas = max(x[2] for x in auj[:2]), min(x[3] for x in auj[:2])
    if auj[-1][4] > haut and all(x[4] <= haut for x in auj[2:-1]):
        return {"stop_pct": 1 - bas / auj[-1][4], "heures": 22 - auj[-1][0].hour, "raison": "cassure du matin"}


def hasard(monnaie: str, b: list) -> dict | None:
    """Témoin : achat tiré au sort, une heure sur 48, mêmes stop et durée que rebond_v1."""
    n = int(hashlib.sha256(f"bacame {monnaie} {b[-1][0].isoformat()}".encode()).hexdigest(), 16)
    if n % 48 == 0:
        return {"stop_pct": 5 * _ecart(b), "heures": 24, "raison": "tirage au sort"}


REGLES = {"rebond_v1": rebond_v1, "cassure_v1": cassure_v1, "hasard": hasard}


# ---------- Portefeuille ----------
def neuf(maintenant: datetime) -> dict:
    return {"debut": maintenant.isoformat(timespec="minutes"), "arret": None, "sommet": POCHE * len(STRATEGIES),
            "jour": None, "valeur_debut_jour": None, "tours": 0, "vus": {}, "derniere_erreur": None,
            "poches": {n: {"especes": POCHE, "positions": {}, "frais": 0.0, "trades": 0, "gagnants": 0,
                           "gain_trades": 0.0, "pause": None} for n in STRATEGIES + TEMOINS}}


def valeur(poche: dict, marche: dict) -> float:
    """Ce qu'on toucherait en vendant tout maintenant, frais compris."""
    return poche["especes"] + sum(p["quantite"] * marche[m]["vente"] * (1 - FRAIS) for m, p in poche["positions"].items())


def total(etat: dict, marche: dict) -> float:
    return sum(valeur(etat["poches"][n], marche) for n in STRATEGIES)


def acheter(etat, nom, m, marche, montant, raison, maintenant, stop_pct=None, heures=None) -> dict:
    """montant = argent sorti, frais compris."""
    p, prix = etat["poches"][nom], marche[m]["achat"]
    frais = montant - montant / (1 + FRAIS)
    p["especes"] -= montant
    p["frais"] += frais
    p["positions"][m] = {"quantite": (montant - frais) / prix, "prix": prix, "cout": montant,
                         "entree": maintenant.isoformat(timespec="minutes"),
                         "stop": prix * (1 - stop_pct) if stop_pct else None,
                         "sortie": (maintenant + timedelta(hours=heures)).isoformat(timespec="minutes") if heures else None}
    return ligne(maintenant, nom, m, "ACHAT", prix, montant, frais, None, raison)


def vendre(etat, nom, m, marche, raison, maintenant) -> dict:
    p, prix = etat["poches"][nom], marche[m]["vente"]
    pos = p["positions"].pop(m)
    brut = pos["quantite"] * prix
    frais = brut * FRAIS
    gain = brut - frais - pos["cout"]
    p["especes"] += brut - frais
    p["frais"] += frais
    p["trades"] += 1
    p["gagnants"] += gain > 0
    p["gain_trades"] += gain
    return ligne(maintenant, nom, m, "VENTE", prix, brut - frais, frais, gain, raison)


def ligne(maintenant, nom, m, action, prix, montant, frais, gain, raison) -> dict:
    return {"heure": maintenant.isoformat(timespec="minutes"), "poche": nom, "monnaie": m, "action": action,
            "prix": round(prix, 2), "montant": round(montant, 2), "frais": round(frais, 2),
            "gain_net": "" if gain is None else round(gain, 2), "raison": raison}


def risque_famille(etat: dict, famille: str) -> float:
    """Argent perdu, frais compris, si tous les stops de la famille sont touchés à leur prix."""
    return sum(max(0.0, q["cout"] - q["quantite"] * q["stop"] * (1 - FRAIS))
               for n in STRATEGIES if FAMILLES[n] == famille for q in etat["poches"][n]["positions"].values())


def rater(etat, nom, m, marche, s, pourquoi, maintenant) -> None:
    """Signal non suivi : trade IMAGINAIRE, mêmes stop, durée et frais. Ne touche jamais au portefeuille."""
    prix = marche[m]["achat"]
    etat.setdefault("rates_ouverts", []).append(
        {"heure": maintenant.isoformat(timespec="minutes"), "poche": nom, "monnaie": m, "pourquoi": pourquoi, "prix": prix,
         "stop": prix * (1 - s["stop_pct"]), "fin": (maintenant + timedelta(hours=max(s["heures"], 0))).isoformat(timespec="minutes")})


def suivre_rates(etat, marche, maintenant) -> list[dict]:
    """Ferme les trades imaginaires arrivés au stop ou à leur durée. Rend les lignes finies."""
    finis, restent = [], []
    for x in etat.get("rates_ouverts", []):
        v = marche[x["monnaie"]]["vente"]
        raison = "stop" if v <= x["stop"] else "durée atteinte" if maintenant >= datetime.fromisoformat(x["fin"]) else None
        if raison is None:
            restent.append(x)
            continue
        finis.append({"heure": x["heure"], "poche": x["poche"], "monnaie": x["monnaie"], "pourquoi": x["pourquoi"],
                      "prix": round(x["prix"], 2), "sortie": maintenant.isoformat(timespec="minutes"), "prix_sortie": round(v, 2),
                      "net_pct": round((v / x["prix"] * (1 - FRAIS) / (1 + FRAIS) - 1) * 100, 3), "raison_sortie": raison})
    etat["rates_ouverts"] = restent
    etat["rates_finis"] = etat.get("rates_finis", 0) + len(finis)
    return finis


def tour(etat: dict, marche: dict, maintenant: datetime) -> list[dict]:
    """Un tour complet : sorties d'abord, sécurités ensuite, achats en dernier."""
    ordres = []
    etat["tours"] += 1
    if etat.get("dernier"):         # plus de 15 minutes sans tour : PC éteint ou en veille, les stops n'étaient pas surveillés
        trou = (maintenant - datetime.fromisoformat(etat["dernier"])).total_seconds() / 60
        if trou > 15:
            etat["minutes_sans_surveillance"] = etat.get("minutes_sans_surveillance", 0) + round(trou)
    etat["dernier"] = maintenant.isoformat()
    if etat["jour"] != maintenant.date().isoformat():
        etat["jour"], etat["valeur_debut_jour"] = maintenant.date().isoformat(), total(etat, marche)

    for nom in REGLES:
        for m, pos in list(etat["poches"][nom]["positions"].items()):
            if marche[m]["vente"] <= pos["stop"]:
                ordres.append(vendre(etat, nom, m, marche, "stop", maintenant))
            elif maintenant >= datetime.fromisoformat(pos["sortie"]):
                ordres.append(vendre(etat, nom, m, marche, "durée atteinte", maintenant))

    v = total(etat, marche)
    etat["sommet"] = max(etat["sommet"], v)
    if not etat["arret"] and v <= etat["sommet"] * (1 - BAISSE_MAX):
        etat["arret"] = f"baisse de {BAISSE_MAX:.0%} atteinte le {maintenant:%d/%m/%Y}"
        for nom in STRATEGIES:
            for m in list(etat["poches"][nom]["positions"]):
                ordres.append(vendre(etat, nom, m, marche, "arrêt de sécurité", maintenant))
    for nom in STRATEGIES:
        p = etat["poches"][nom]
        if nom in ARRETEES:
            p["pause"] = ARRETEES[nom]
        if not p["pause"] and p["trades"] >= JUGER_APRES and p["gain_trades"] <= 0:
            p["pause"] = f"perdante après {p['trades']} trades"

    g = etat["poches"]["garder"]
    if not g["positions"] and g["especes"] == POCHE:
        for m in MONNAIES:
            ordres.append(acheter(etat, "garder", m, marche, POCHE / len(MONNAIES), "acheter et garder", maintenant))

    jour_rouge = v <= etat["valeur_debut_jour"] * (1 - PERTE_JOUR)
    for nom, regle in REGLES.items():
        p = etat["poches"][nom]
        for m in MONNAIES:
            b = marche[m]["bougies"]
            cle, derniere = f"{nom} {m}", b[-1][0].isoformat()
            if len(b) < 200 or etat["vus"].get(cle) == derniere:
                continue
            etat["vus"][cle] = derniere
            s = regle(m, b)
            if not s or s["stop_pct"] <= 0:
                continue
            capital = valeur(p, marche)
            montant = min(capital * RISQUE / s["stop_pct"], capital * PART_MAX, p["especes"])
            non = None
            if maintenant - (b[-1][0] + timedelta(hours=1)) > FRAICHEUR:
                non = "vu trop tard"
            elif m in p["positions"]:
                non = "déjà en position"
            elif nom in STRATEGIES:
                # Perte au stop par euro dépensé, frais d'achat et de vente compris.
                par_euro = 1 - (1 - s["stop_pct"]) * (1 - FRAIS) / (1 + FRAIS)
                libre = total(etat, marche) * RISQUE_FAMILLE - risque_famille(etat, FAMILLES[nom])
                montant = min(montant, max(0.0, libre) / par_euro)
                non = ("arrêt de sécurité" if etat["arret"] else "stratégie en pause" if p["pause"] else
                       "perte du jour" if jour_rouge else "limite de la famille" if libre / par_euro < ORDRE_MIN else None)
            if non is None and montant < ORDRE_MIN:
                non = "montant trop petit"
            if non is None:
                ordres.append(acheter(etat, nom, m, marche, montant, s["raison"], maintenant, s["stop_pct"], s["heures"]))
            elif nom in STRATEGIES and nom not in ARRETEES:
                rater(etat, nom, m, marche, s, non, maintenant)
    return ordres


# ---------- Prix, fichiers, tableau ----------
def demander(chemin: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(API + chemin, headers={"User-Agent": "bacame-robot-fictif"}),
                                timeout=20) as r:
        d = json.load(r)
    if d.get("error"):
        raise RuntimeError(str(d["error"])[:200])
    return d["result"]


def lire_marche(maintenant: datetime) -> dict:
    marche = {}
    for m, paire in MONNAIES.items():
        r = demander(f"OHLC?pair={paire}&interval=60")
        b = [(datetime.fromtimestamp(int(x[0]), timezone.utc), *map(float, x[1:5]))
             for x in next(v for k, v in r.items() if k != "last")]
        b = [x for x in b if x[0] + timedelta(hours=1) <= maintenant]
        t = next(iter(demander(f"Ticker?pair={paire}").values()))
        achat, vente = float(t["a"][0]), float(t["b"][0])
        if not b or not 0 < vente <= achat <= vente * 1.02 or not 0.7 < vente / b[-1][4] < 1.4:
            raise RuntimeError(f"prix douteux pour {m}, tour annulé")
        marche[m] = {"bougies": b, "achat": achat, "vente": vente}
        time.sleep(1)
    return marche


def ecrire(chemin: Path, texte: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    tmp.write_text(texte, encoding="utf-8")
    os.replace(tmp, chemin)


def ajouter(fichier: Path, champs: list[str], lignes: list[dict]) -> None:
    if lignes:
        nouveau = not fichier.exists()
        with fichier.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, champs)
            if nouveau:
                w.writeheader()
            w.writerows(lignes)


def bilan(ordres: list[dict], debut: str, maintenant: datetime) -> dict:
    """Juge chaque règle sur ses trades finis, en % de l'argent engagé. Ne change jamais une règle."""
    jours = (maintenant - datetime.fromisoformat(debut)).days
    r = {}
    for nom in REGLES:
        net, brut = [], []
        for o in ordres:
            if o["poche"] == nom and o["action"] == "VENTE":
                gain, cout = float(o["gain_net"]), float(o["montant"]) - float(o["gain_net"])
                net.append(gain / cout * 100)
                brut.append((gain + float(o["frais"]) + cout - cout / (1 + FRAIS)) / cout * 100)
        n = len(net)
        t = statistics.mean(net) / statistics.stdev(net) * n ** .5 if n > 1 and statistics.stdev(net) > 0 else 0.0
        r[nom] = {"trades": n, "net_par_trade_pct": round(statistics.mean(net), 3) if n else None,
                  "avant_frais_par_trade_pct": round(statistics.mean(brut), 3) if n else None, "solidite_t": round(t, 2)}
    for nom in STRATEGIES:
        x, h = r[nom], r["hasard"]
        if x["trades"] < JUGER_APRES or jours < JOURS_MIN or h["trades"] < JUGER_APRES:
            x["avis"] = f"trop tôt : {x['trades']}/{JUGER_APRES} trades, {jours}/{JOURS_MIN} jours"
        elif x["avant_frais_par_trade_pct"] <= 0:
            x["avis"] = "à arrêter : perd même sans les frais"
        elif x["net_par_trade_pct"] <= 0:
            x["avis"] = "gagne avant frais, perd après : chercher une exécution moins chère"
        elif x["net_par_trade_pct"] <= h["net_par_trade_pct"]:
            x["avis"] = "à arrêter : pas mieux que le hasard"
        elif x["solidite_t"] < 2:
            x["avis"] = "gagne, mais la chance peut suffire à l'expliquer : continuer"
        else:
            x["avis"] = "candidate à l'épreuve sur prix passés (pas une validation)"
    return r


def resume(etat: dict, marche: dict, maintenant: datetime) -> dict:
    lignes = {}
    for nom, p in etat["poches"].items():
        v = valeur(p, marche)
        lignes[nom] = {"valeur": round(v, 2), "gain_net_pct": round((v / POCHE - 1) * 100, 2),
                       "trades_finis": p["trades"], "gagnants": p["gagnants"], "frais_payes": round(p["frais"], 2),
                       "positions": {m: round(q["cout"], 2) for m, q in p["positions"].items()}, "pause": p["pause"]}
    t, depart = total(etat, marche), POCHE * len(STRATEGIES)
    return {"argent_reel": False, "debut": etat["debut"], "dernier_tour": maintenant.isoformat(timespec="minutes"),
            "tours": etat["tours"], "minutes_sans_surveillance": etat.get("minutes_sans_surveillance", 0), "portefeuille": round(t, 2), "gain_net_pct": round((t / depart - 1) * 100, 2),
            "arret": etat["arret"], "derniere_erreur": etat["derniere_erreur"],
            "limites": {"perte_jour_pct": PERTE_JOUR * 100, "baisse_max_pct": BAISSE_MAX * 100, "risque_famille_pct": RISQUE_FAMILLE * 100},
            "signaux_rates": {"en_cours": len(etat.get("rates_ouverts", [])), "finis": etat.get("rates_finis", 0)}, "poches": lignes}


def page(r: dict, ordres: list[dict]) -> str:
    e = lambda x: html.escape(str(x))
    noms = {"rebond_v1": "Rebond après une chute", "cassure_v1": "Cassure du matin", "hasard": "Témoin : au hasard",
            "garder": "Témoin : acheter et garder"}
    rangs = "".join(f"<tr><td>{noms[n]}</td><td>{p['valeur']:.2f} €</td><td>{p['gain_net_pct']:+.2f} %</td>"
                    f"<td>{p['trades_finis']}</td><td>{p['gagnants']}</td><td>{p['frais_payes']:.2f} €</td>"
                    f"<td>{e(', '.join(p['positions']) or 'aucune')}</td></tr>" for n, p in r["poches"].items())
    hist = "".join("<tr>" + "".join(f"<td>{e(o[c])}</td>" for c in CHAMPS) + "</tr>" for o in reversed(ordres[-30:]))
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8"><meta http-equiv="refresh" content="60">
<title>Robot fictif</title><style>body{{font:16px system-ui;margin:2rem auto;max-width:1000px;padding:0 1rem;color:#1b1f24}}
table{{border-collapse:collapse;width:100%;margin:1rem 0 2rem}}td,th{{text-align:left;padding:.5rem;border-bottom:1px solid #d5dae0}}
.v{{font-size:2.2rem;font-weight:600;margin:.5rem 0}}</style>
<h1>Robot de Bacame Corp</h1><p><b>Argent fictif.</b> Vrais prix de Kraken. Dernier tour : {e(r['dernier_tour'])} (UTC)</p>
<p class="v">{r['portefeuille']:.2f} € ({r['gain_net_pct']:+.2f} %)</p>
<p>Départ : {POCHE * len(STRATEGIES):.0f} €. {e('ARRÊTÉ : ' + r['arret'] if r['arret'] else 'En marche.')}</p>
<table><tr><th>Poche</th><th>Valeur</th><th>Gain net</th><th>Trades finis</th><th>Gagnants</th><th>Frais</th><th>Positions</th></tr>{rangs}</table>
<h2>Jugement automatique</h2><ul>{''.join(f"<li>{noms[n]} : {e(r['bilan'][n]['avis'])}</li>" for n in STRATEGIES)}</ul>
<p>Signaux non suivis, étudiés à part sans argent : {r['signaux_rates']['en_cours']} en cours, {r['signaux_rates']['finis']} finis.</p>
<h2>Derniers ordres fictifs</h2><table><tr>{''.join(f'<th>{c}</th>' for c in CHAMPS)}</tr>{hist}</table></html>"""


def noter_panne(erreur: Exception | None, maintenant: datetime) -> None:
    """Écrit resultats/robot_fictif_panne.json, sinon un robot bloqué ne se verrait pas sur GitHub. Ne gêne jamais le robot."""
    fichier = COPIE / "robot_fictif_panne.json"
    try:
        try:
            avant = json.loads(fichier.read_text(encoding="utf-8"))
            note = {"panne": avant["panne"], "depuis": avant["depuis"], "tours_rates": int(avant["tours_rates"])}
        except (OSError, ValueError, KeyError, TypeError):
            avant, note = None, {"panne": None, "depuis": None, "tours_rates": 0}
        if erreur is None:
            note.update(panne=None, depuis=None)
        else:
            note.update(panne=f"{type(erreur).__name__} : {sans_chemin(str(erreur))[:150]}",
                        depuis=note["depuis"] or maintenant.isoformat(timespec="minutes"), tours_rates=note["tours_rates"] + 1)
        if note != avant:
            ecrire(fichier, json.dumps(note, ensure_ascii=False, indent=2) + "\n")
    except Exception as e:
        print(f"panne non notée : {type(e).__name__}", file=sys.stderr)


def main() -> int:
    maintenant = datetime.now(timezone.utc)
    f_etat, f_ordres, verrou = VIVANT / "etat.json", VIVANT / "ordres.csv", VIVANT / "verrou"
    f_rates = VIVANT / "rates.csv"
    VIVANT.mkdir(parents=True, exist_ok=True)
    if verrou.exists() and time.time() - verrou.stat().st_mtime > 600:
        verrou.unlink()
    try:
        os.close(os.open(verrou, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return 0
    try:
        # Un état illisible arrête le robot : repartir de zéro effacerait des pertes.
        etat = json.loads(f_etat.read_text(encoding="utf-8")) if f_etat.exists() else neuf(maintenant)
        try:
            marche = lire_marche(maintenant)
        except Exception as e:
            etat["derniere_erreur"] = f"{maintenant:%d/%m/%Y %H:%M} UTC, {type(e).__name__} : {sans_chemin(str(e))[:150]}"
            ecrire(f_etat, json.dumps(etat, ensure_ascii=False, indent=1))
            noter_panne(e, maintenant)
            return 1
        finis = suivre_rates(etat, marche, maintenant)
        ordres = tour(etat, marche, maintenant)
        ajouter(f_ordres, CHAMPS, ordres)
        ajouter(f_rates, CHAMPS_RATES, finis)
        ecrire(f_etat, json.dumps(etat, ensure_ascii=False, indent=1))
        r = resume(etat, marche, maintenant)
        tous = []
        if f_ordres.exists():
            texte = f_ordres.read_text(encoding="utf-8")
            ecrire(COPIE / "robot_fictif_ordres.csv", texte)
            tous = list(csv.DictReader(texte.splitlines()))
        if f_rates.exists():
            ecrire(COPIE / "robot_fictif_rates.csv", f_rates.read_text(encoding="utf-8"))
        r["bilan"] = bilan(tous, etat["debut"], maintenant)
        ecrire(COPIE / "robot_fictif.json", json.dumps(r, ensure_ascii=False, indent=2) + "\n")
        if "--sans-page" not in sys.argv:
            ecrire(VIVANT / "tableau.html", page(r, tous))
        noter_panne(None, maintenant)
        return 0
    except Exception as e:
        noter_panne(e, maintenant)
        raise
    finally:
        verrou.unlink(missing_ok=True)


if __name__ == "__main__":
    import conditions_pc
    import minutes
    import mise_a_jour
    import usine
    try:
        code = main()
    finally:
        mise_a_jour.sans_risque()
        usine.sans_risque()
        minutes.sans_risque()
        conditions_pc.sans_risque()
    sys.exit(code)
