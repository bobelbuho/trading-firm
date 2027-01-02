"""
Épreuve unique de `financement_negatif_v1` : acheter pour 24 h les monnaies dont les vendeurs à découvert paient le plus (PROTOCOLE.md, vague 10).
Aucun ordre, aucun argent, aucun levier, aucun réglage. Pas avant le 05/01/2027. Ne lit aucune monnaie des vagues 7 à 9.
Usage: python research/validate_financement_negatif.py
"""

import csv
import hashlib
import json
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(RACINE / "trading-firm"), str(RACINE / "societe" / "robot")]

import numpy as np
import pandas as pd

from research import validate_grande_epreuve_2027_01 as grande
from research import validate_volume_et_hausse_6_72 as base
from research.hypotheses.graveyard import Graveyard
from research.hypotheses.hypothesis import Hypothesis, Statut
from research.hypotheses.registry import HypothesisRegistry
from research.labo import controles_evenement
from research.reports.research_log import ResearchLog

Panne = base.Panne
ID, OUVERTURE, ESSAIS = "financement_negatif_v1", date(2027, 1, 5), 32
LISTE = RACINE / "trading-firm" / "research" / "labo" / "financement_negatif_monnaies.csv"
CHARGE, DEBUT, FIN = "2020-06-01", "2021-01-01", "2027-01-01"                  # FIN exclue
PASSE, PASSE_MIN, PART = 180, 170, 0.05                       # règle de l'étude : sous zéro ET dans les 5 % les plus bas de ses 180 jours
VOLUME_JOURS, VOLUME_MIN = 30, 5e6                            # dollars échangés par jour, médiane des 30 derniers jours
POCHES, HEURE = 10, 1                                         # 10 poches égales ; achat et vente à 1 h UTC
COUT, COUT_FORT, FINANCEMENT = 0.0010, 0.0020, 0.15           # par ordre ; financement par an si aucun paiement n'est connu ce jour-là
SAUT = 2.0                                                    # hausse d'une heure à l'autre impossible à toucher : changement d'unité
P_MAX, BAISSE_MAX, GAIN_MIN = 0.01, 20.0, 10.0
JOURS_MIN, MONNAIES_MIN, SEMAINES_MIN, CONTRATS_MIN, RETARD_MAX = 300, 20, 100, 60, 0.05
SECOURS = "https://api.bybit.com/v5/market"
NOMS_SECOURS = {"1000SHIB": "SHIB1000", "BEAMX": "BEAM"}
GARDES, TRADES = RACINE / "journal" / ID, RACINE / "resultats" / f"trades_{ID}.csv"


def liste() -> pd.DataFrame:
    """Une ligne par année et par contrat gardé. Top 100 de la veille du 1er janvier, monnaies mortes depuis comprises."""
    with LISTE.open(encoding="utf-8", newline="") as f:
        x = [l for l in csv.DictReader(f) if l["decision"] == "gardee"]
    return pd.DataFrame(x).astype({"annee": int}).drop_duplicates(["annee", "contrat"])


def build_hypothesis() -> Hypothesis:
    return Hypothesis(
        id=ID, nom="Acheter 24 h les contrats où les vendeurs à découvert paient exceptionnellement cher",
        raison="Quand trop de vendeurs à découvert se pressent sur une monnaie, ils paient les acheteurs pour garder leur pari ; celui qui accepte ce risque touche le paiement et profite de leurs rachats forcés.",
        prediction="Après un financement négatif parmi les 5 % les plus bas de 180 jours, le prix et le financement reçu rapportent plus que 0,10 % par ordre, et plus que les autres monnaies le même jour.",
        criteres_echec={"positions_min": JOURS_MIN, "monnaies_min": MONNAIES_MIN, "semaines_min": SEMAINES_MIN, "net_min": 0.0, "p_max": P_MAX,
                        "net_depuis_2024_min": 0.0, "net_2026_min": 0.0, "net_frais_doubles_min": 0.0, "net_sans_la_meilleure_monnaie_min": 0.0,
                        "net_sans_les_3_meilleures_semaines_min": 0.0, "net_monnaies_kraken_seules_min": 0.0,
                        "gain_an_min_pct_apres_reduction_a_20_pct_de_baisse": GAIN_MIN, "controles_evenement": "aucun échec"},
        donnees_test="Contrats USDT de Binance heure par heure, 01/01/2021 au 30/12/2026, top 100 de CoinMarketCap au 31/12 de chaque année précédente, sans les monnaies "
                     "déjà lues, ni celles des vagues 7 à 9, ni celles nommées par l'étude qui donne la règle. Jamais lus chez nous ; des études publiées couvrent ces années.",
    )


# ---------- Prix ----------
def mois_utiles(l: pd.DataFrame) -> dict:
    """{contrat: mois à lire} : l'année où il est dans la liste, et les sept mois d'avant pour connaître son passé."""
    sortie = {}
    for a, c in zip(l.annee, l.contrat):
        sortie.setdefault(c, set()).update(str(m) for m in pd.period_range(f"{a - 1}-06", f"{a}-12", freq="M"))
    return {c: sorted(m) for c, m in sortie.items()}


def lire_archive(l: pd.DataFrame, lire) -> dict:
    """{contrat: (bougies, paiements)}. Un fichier absent = pas de contrat ce mois-là. Toute autre erreur annule l'épreuve."""
    taches = [(c, m, t) for c, ms in mois_utiles(l).items() for m in ms for t in ("prix", "taux")]

    def une(x):
        c, m, t = x
        return lire(f"{base.ARCHIVE}/klines/{c}USDT/1h/{c}USDT-1h-{m}.zip" if t == "prix" else f"{base.ARCHIVE}/fundingRate/{c}USDT/{c}USDT-fundingRate-{m}.zip")

    points, taux = {}, {}
    with ThreadPoolExecutor(16) as pool:
        for (c, _, t), brut in zip(taches, pool.map(une, taches)):
            if brut is None:
                continue
            titres, lignes = base.lignes_zip(brut)
            if t == "prix":
                points.setdefault(c, {}).update({base.en_ms(x[0]): [float(v) for v in x[1:6]] for x in lignes})
                continue
            if titres is not None and not {"calc_time", "last_funding_rate"} <= set(titres):
                raise Panne(f"{c} : colonnes du financement inconnues")
            a, b = (titres.index("calc_time"), titres.index("last_funding_rate")) if titres else (0, -1)
            taux.setdefault(c, {}).update({base.en_ms(x[a]): float(x[b]) for x in lignes})
    return {c: (p, taux.get(c, {})) for c, p in points.items()}


def lire_secours(l: pd.DataFrame, lire) -> dict:
    """Bybit, seulement si l'archive ne répond pas du tout. Jamais un mélange."""
    def pages(c: str, debut: int, fin: int, chemin: str, a: str, b: str, limite: int, date_de) -> list:
        sortie = []
        while fin > debut:
            r = json.loads(lire(f"{SECOURS}/{chemin}?category=linear&symbol={NOMS_SECOURS.get(c, c)}USDT&{a}={debut}&{b}={fin - 1}&limit={limite}") or b"{}")
            if r.get("retCode") == 10001 and not sortie:      # symbole inconnu
                return []
            if r.get("retCode") != 0:
                raise Panne(f"secours : réponse {r.get('retCode')} pour {c}")
            lot = r["result"].get("list") or []
            sortie += lot
            if len(lot) < limite:
                break
            fin = min(date_de(x) for x in lot)
        return sortie

    def une(x):
        c, ms = x
        d, f = (int(pd.Timestamp(t).timestamp() * 1000) for t in (ms[0], pd.Period(ms[-1]).end_time.ceil("D")))
        p = pages(c, d, f, "kline", "interval=60&start", "end", 1000, lambda x: int(x[0]))
        t = pages(c, d, f, "funding/history", "startTime", "endTime", 200, lambda x: int(x["fundingRateTimestamp"])) if p else []
        return c, ({int(x[0]): [float(v) for v in x[1:6]] for x in p}, {int(x["fundingRateTimestamp"]): float(x["fundingRate"]) for x in t})

    with ThreadPoolExecutor(8) as pool:
        return {c: x for c, x in pool.map(une, mois_utiles(l).items()) if x[0]}


def tableaux(brut: dict) -> dict:
    """Tableaux heure x contrat : o (ouverture), c (clôture), q (dollars échangés), f (taux payé à cette heure, vide sinon)."""
    index = pd.date_range(CHARGE, FIN, freq="h", inclusive="left")
    zero, n, noms = int(index[0].timestamp()), len(index), sorted(brut)
    x = {k: np.full((n, len(noms)), np.nan) for k in "ocqf"}
    for j, c in enumerate(noms):
        for t, (o, h, b, d, v) in brut[c][0].items():
            i = (t // 1000 - zero) // 3600
            if 0 <= i < n:
                if min(o, h, b, d) <= 0 or t % base.MS_H:
                    raise Panne(f"{c} : prix nul ou heure décalée")
                x["o"][i, j], x["c"][i, j], x["q"][i, j] = o, d, v * d
        for t, taux in brut[c][1].items():
            i = round((t / 1000 - zero) / 3600)
            if abs(taux) > 0.1:
                raise Panne(f"{c} : taux de financement impossible ({taux})")
            if 0 <= i < n:
                x["f"][i, j] = taux if np.isnan(x["f"][i, j]) else x["f"][i, j] + taux
    return preparer(x | {"index": index, "noms": noms})


def preparer(x: dict) -> dict:
    """Dernier prix connu, financement cumulé en dollars, nombre de paiements et de sauts impossibles depuis le début."""
    dernier = pd.DataFrame(x["c"]).ffill().to_numpy()
    avant = np.vstack([np.full((1, dernier.shape[1]), np.nan), dernier[:-1]])
    prix = np.where(np.isnan(x["o"]), avant, x["o"])
    with np.errstate(invalid="ignore"):
        saut = x["o"] / avant > SAUT
    return x | {"prix": prix, "dernier": dernier, "paye": np.nancumsum(x["f"] * prix, axis=0),
                "fois": np.cumsum(~np.isnan(x["f"]), axis=0), "sauts": np.cumsum(saut, axis=0)}


def verifier(x: dict) -> None:
    """Archive incomplète : rien n'est consommé, l'épreuve repassera."""
    if len(x["noms"]) < CONTRATS_MIN:
        raise Panne(f"{len(x['noms'])} contrats trouvés, {CONTRATS_MIN} requis")
    fin_nov = x["index"].get_loc(pd.Timestamp("2026-11-30 23:00"))
    vivants = ~np.isnan(x["c"][fin_nov])
    sans_prix = vivants & np.isnan(x["c"][fin_nov + 1:]).all(0)
    sans_taux = vivants & ~sans_prix & np.isnan(x["f"][fin_nov + 1:]).all(0)
    for quoi, y in (("prix", sans_prix), ("financement", sans_taux)):
        if not vivants.any() or y.sum() > RETARD_MAX * vivants.sum():
            raise Panne(f"décembre 2026 pas encore publié ({quoi}) pour {y.sum()} contrats sur {vivants.sum()}")


def charger_tout(lire=base.lire_url) -> tuple[str, dict]:
    l = liste()
    try:
        ok = lire(f"{base.ARCHIVE}/fundingRate/ZECUSDT/ZECUSDT-fundingRate-2021-01.zip") is not None
    except OSError as e:
        print(f"  archive Binance injoignable ({type(e).__name__}) : secours Bybit")
        ok = False
    source, brut = ("binance", lire_archive(l, lire)) if ok else ("bybit", lire_secours(l, lire))
    x = tableaux(brut)
    verifier(x)
    return source, x


# ---------- Règle ----------
def decisions(x: dict, contrats: set | None = None) -> dict:
    """Un tableau jour x contrat. La décision du jour e ne connaît que les paiements jusqu'à e 00:00 compris et les volumes de la veille."""
    l = liste()
    jours = pd.date_range(CHARGE, FIN, freq="D", inclusive="left")
    jour_du_paiement = (x["index"] - pd.Timedelta(hours=1)).floor("D")          # ]00:00, 24:00] : le paiement de minuit ferme la journée
    f = pd.DataFrame(x["f"], columns=x["noms"]).groupby(jour_du_paiement).sum(min_count=1).reindex(jours)
    q = pd.DataFrame(x["q"], columns=x["noms"]).groupby(x["index"].floor("D")).sum(min_count=1).reindex(jours)
    seuil = f.shift(1).rolling(PASSE, min_periods=PASSE_MIN).quantile(PART)
    connu = f.shift(1).rolling(PASSE, min_periods=1).count() >= PASSE_MIN
    liquide = q.rolling(VOLUME_JOURS, min_periods=VOLUME_JOURS).median() >= VOLUME_MIN
    permis = pd.DataFrame(False, index=jours, columns=x["noms"])
    for a, c in zip(l.annee, l.contrat):
        if c in permis and (contrats is None or c in contrats):
            permis.loc[permis.index.year == a, c] = True
    veille = lambda t: t.shift(1, fill_value=False).to_numpy(bool)
    cotes = ~np.isnan(x["o"][np.arange(len(jours)) * 24 + HEURE])               # coté à l'heure de l'achat
    eligible = permis.to_numpy() & veille(connu & liquide & f.notna()) & cotes
    eligible[(jours < DEBUT) | (jours >= pd.Timestamp(FIN) - pd.Timedelta(days=1))] = False
    taux = f.shift(1).to_numpy()
    signal = eligible & veille((f < 0) & (f <= seuil))
    rang = np.where(signal, taux, np.inf).argsort(1, kind="stable").argsort(1, kind="stable")
    return {"jours": jours, "eligible": eligible, "tenu": signal & (rang < POCHES)}          # les dix plus négatives


def gains(x: dict, i: np.ndarray, j: np.ndarray, heures) -> np.ndarray:
    """Gain de chaque achat au prix de l'heure i, vendu `heures` plus tard, financement compris, sans frais."""
    k = np.minimum(i + heures, len(x["index"]) - 1)
    achat, vente = x["o"][i, j], x["prix"][k, j]               # contrat retiré : vendu au dernier prix connu
    recu = -(x["paye"][k, j] - x["paye"][i, j])                # paiements de ]achat, vente]
    sans = x["fois"][k, j] == x["fois"][i, j]
    g = (vente + np.where(sans, 0.0, recu)) / achat - 1 - np.where(sans, FINANCEMENT / 8766 * (k - i), 0.0)
    return np.where(x["sauts"][k, j] > x["sauts"][i, j], np.minimum(g, 0.0), g)


def portefeuille(x: dict, d: dict, cout: float = COUT, retard: int = 0) -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    """(gain net par jour, même chose moins la même somme dans toutes les monnaies permises, gain net par jour et par contrat)."""
    def grille(masque):
        e, j = np.nonzero(masque)
        g = np.zeros(masque.shape)
        g[e, j] = np.nan_to_num(gains(x, e * 24 + HEURE + retard, j, 24))
        return g

    tenu, eligible = d["tenu"], d["eligible"]
    ordres = np.abs(np.diff(tenu.astype(float), axis=0, prepend=0.0))
    par = pd.DataFrame((grille(tenu) - ordres * cout) / POCHES, index=d["jours"], columns=x["noms"])
    marche = grille(eligible).sum(1) / np.maximum(eligible.sum(1), 1)
    net = par.sum(axis=1)
    ecart = net - tenu.sum(1) / POCHES * marche
    return net[DEBUT:], ecart[DEBUT:], par[DEBUT:]


def suites(d: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(jour, contrat, nombre de jours) de chaque trade : du premier achat à la vente."""
    t = np.vstack([np.zeros(d["tenu"].shape[1]), d["tenu"], np.zeros(d["tenu"].shape[1])])
    s = np.diff(t, axis=0).T
    (j, a), (_, b) = np.nonzero(s > 0), np.nonzero(s < 0)
    return a, j, b - a


def controler(x: dict, d: dict) -> dict:
    """Contrôles communs à toute épreuve. Un événement = le début d'un trade ; le jumeau garde la durée du vrai trade."""
    a, j, n = suites(d)
    long = len(x["index"]) + 1000                             # du vide entre deux contrats
    places = j * long + a * 24 + HEURE - 1                    # signal à minuit, achat à l'ouverture de l'heure suivante
    durees = dict(zip(places.tolist(), (n * 24).tolist()))
    entrees = np.zeros(len(x["noms"]) * long, bool)
    entrees[places] = True

    def simuler(e: np.ndarray) -> np.ndarray:
        p = np.flatnonzero(e)
        h = np.array([next(durees[k - s] for s in (0, 1, 24, -24) if k - s in durees) for k in p.tolist()], int)
        i, c = p % long + 1, p // long
        bon = i < len(x["index"])
        i, c, h = i[bon], c[bon], h[bon]
        g = gains(x, i, c, h) - 2 * COUT
        return g[~np.isnan(g)]                                # pas coté à cette heure : pas d'achat

    return controles_evenement.controler(simuler, entrees, 24, False)


# ---------- Verdict ----------
def p_semaines(s: pd.Series) -> float:
    """Chance qu'une série sans valeur fasse aussi bien, par blocs de 4 semaines : calcul de la vague 8 avec une seule colonne."""
    x = s.resample("W").sum().to_numpy()
    return float(grande.p_ensemble(x[:, None])[0]) if x.std() > 0 else 1.0


def juger(x: dict) -> dict:
    l, d = liste(), decisions(x)
    net, ecart, par = portefeuille(x, d)
    semaine = lambda s: s.resample("W").sum().to_numpy()
    actifs = d["tenu"].any(0)
    out = {"contrats_trouves": len(x["noms"]), "positions_de_24h": int(d["tenu"].sum()), "trades": len(suites(d)[0]), "monnaies_achetees": int(actifs.sum()),
           "semaines_avec_achat": int((semaine(pd.Series(d["tenu"].sum(1), d["jours"])) > 0).sum()),
           "permises_par_jour": round(float(d["eligible"][d["jours"] >= DEBUT].sum(1).mean()), 1), "argent_investi_pct": round(float(d["tenu"][d["jours"] >= DEBUT].sum(1).mean()) / POCHES * 100, 1)}
    trop_peu = [f"{out[k]} {k}, {m} requis" for k, m in (("positions_de_24h", JOURS_MIN), ("monnaies_achetees", MONNAIES_MIN), ("semaines_avec_achat", SEMAINES_MIN)) if out[k] < m]
    if trop_peu:
        return out | {"echecs": trop_peu}
    pc, annees = lambda v: round(float(v) * 100, 3), len(net) / 365.25
    cumul = net.cumsum()
    baisse = float((cumul.cummax().clip(lower=0) - cumul).max()) * 100
    taille = min(1.0, BAISSE_MAX / baisse) if baisse > 0 else 1.0
    kraken = set(l[l.kraken_eee == "oui"].contrat)
    meilleure = par.sum().idxmax()
    out |= {"net_pct": pc(net.sum()), "net_an_pct": pc(net.sum() / annees), "p_gain": p_semaines(net), "p_contre_les_autres_monnaies": p_semaines(ecart)}
    out["p"] = max(out["p_gain"], out["p_contre_les_autres_monnaies"])
    out |= {"p_corrigee": round(min(1.0, out["p"] * ESSAIS), 4), "net_depuis_2024_pct": pc(net["2024":].sum()), "net_2026_pct": pc(net["2026":].sum()),
            "net_frais_doubles_pct": pc(portefeuille(x, d, COUT_FORT)[0].sum()),
            "meilleure_monnaie": meilleure, "net_sans_la_meilleure_pct": pc(net.sum() - par[meilleure].sum()),
            "net_sans_3_semaines_pct": pc(np.sort(semaine(net))[:-3].sum()),
            "net_monnaies_kraken_pct": pc(portefeuille(x, decisions(x, kraken))[0].sum()),
            "pire_baisse_pct": round(baisse, 2), "taille_prudente": round(taille, 2), "net_an_a_cette_taille_pct": round(net.sum() * 100 / annees * taille, 2)}
    c = controler(x, d)
    out |= {f"controle_{k}": v for k, v in c.items() if k != "echecs"}
    sans_taux = preparer({**x, "f": np.zeros_like(x["f"])})    # taux nul partout : il ne reste que le prix et les frais
    out |= {"info_part_du_prix_pct": pc(portefeuille(sans_taux, d)[0].sum()), "info_portefeuille_une_heure_plus_tard_pct": pc(portefeuille(x, d, retard=1)[0].sum()),
            "info_par_an": {int(a): pc(v) for a, v in net.groupby(net.index.year).sum().items()}}
    echecs = [f"{k} = {out[k]}" for k in ("net_pct", "net_depuis_2024_pct", "net_2026_pct", "net_frais_doubles_pct", "net_sans_la_meilleure_pct",
                                          "net_sans_3_semaines_pct", "net_monnaies_kraken_pct") if not out[k] > 0]
    if not out["p"] < P_MAX:
        echecs.append(f"p = {out['p']:.4f}, requis moins de {P_MAX}")
    if not out["net_an_a_cette_taille_pct"] >= GAIN_MIN:
        echecs.append(f"{out['net_an_a_cette_taille_pct']} % par an à taille prudente, {GAIN_MIN} requis")
    return out | {"echecs": echecs + c["echecs"]}


def garder(source: str, x: dict, dossier: Path = GARDES, sortie: Path = TRADES) -> None:
    """Prix gardés sur le PC seulement (conditions de Binance). Publiés : l'empreinte et la liste des trades, sans prix."""
    dossier.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(dossier / f"{source}.npz", noms=np.array(x["noms"]), **{k: x[k] for k in "ocqf"})
    for k in "ocqf":
        print(f"  empreinte {k} : {hashlib.sha256(x[k].tobytes()).hexdigest()[:12]}")
    d = decisions(x)
    a, j, n = suites(d)
    t = pd.DataFrame({"contrat": np.array(x["noms"])[j], "achat": d["jours"][a], "jours": n, "net": gains(x, a * 24 + HEURE, j, n * 24) - 2 * COUT})
    sortie.parent.mkdir(exist_ok=True)
    t.sort_values(["achat", "contrat"]).to_csv(sortie, index=False, float_format="%.6f", lineterminator="\n")


def main() -> None:
    if date.today() < OUVERTURE:
        raise SystemExit(f"Pas avant le {OUVERTURE:%d/%m/%Y} : les prix de décembre doivent être complets.")
    log = ResearchLog()
    registry = HypothesisRegistry(research_log=log)
    existing = registry.get(ID)
    if existing and existing.statut != Statut.PROPOSEE:
        raise SystemExit(f"'{ID}' est déjà {existing.statut.value}. Le test ne se refait pas.")
    if existing is None:
        registry.register(build_hypothesis())
        print("Hypothèse enregistrée, critères figés.")
    try:
        source, x = charger_tout()
    except (Panne, OSError, zipfile.BadZipFile) as e:
        raise SystemExit(f"{type(e).__name__} {e}. Épreuve annulée, rien n'a été consommé.")
    print(f"Source des prix : {source}")
    garder(source, x)
    r = juger(x) | {"source": source}
    passed = not r["echecs"]
    log.log("STAGE_PASSED" if passed else "STAGE_FAILED", ID, {"stage": "vague 10", "metrics": r})
    registry.update_statut(ID, Statut.VALIDEE if passed else Statut.REJETEE)
    if not passed:
        Graveyard(research_log=log).bury(registry.get(ID), " ; ".join(r["echecs"]), r)
    print("\n" + "\n".join(f"{k} : {v}" for k, v in r.items() if k != "echecs"))
    if passed:
        print("\nVERDICT : VALIDÉE POUR LE SUIVI FICTIF SEULEMENT" + (", statistiquement prouvée" if r["p_corrigee"] < 0.05 else ", pas encore prouvée"))
    else:
        print("\nVERDICT : REJETÉE —", " ; ".join(r["echecs"]))


if __name__ == "__main__":
    main()
