"""
Outil de prévision : quelle est la chance que le prix soit plus haut dans 1, 24 ou 72 heures ?
Il apprend sur le passé, prévoit le trimestre suivant, puis recommence (il ne voit jamais le futur).
Prix 2018-2020 du tri seulement. Un essai de laboratoire, jamais une validation. Aucun ordre.

    python -m research.labo.prevision        écrit research/labo/prevision.csv
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from research.labo.tri_contrats import COUT, FINANCEMENT, prix_du_depot

HORIZONS, SEUILS = (1, 24, 72), (0.5, 0.55, 0.6, 0.7, 0.8)
TRIMESTRES = pd.date_range("2019-01-01", "2021-01-01", freq="QS")


def indices(prix: dict) -> dict:
    """Ce que l'outil regarde, connu à la clôture de chaque heure."""
    btc, sortie = prix["BTC"].c, {}
    for m, d in prix.items():
        r = d.c.pct_change()
        agit = r.rolling(168).std()
        x = {f"elan_{n}": d.c.pct_change(n) / (agit * n ** 0.5) for n in (1, 3, 6, 12, 24, 72, 168, 720)}
        x |= {f"btc_{n}": btc.pct_change(n) / (btc.pct_change().rolling(168).std() * n ** 0.5) for n in (1, 6, 24, 168)}
        x |= {f"volume_{n}": np.log((d.v.rolling(n).mean() + 1) / (d.v.rolling(168).mean() + 1)) for n in (1, 6, 24)}
        x |= {"agitation": np.log(agit / r.rolling(720).std()), "place": (d.c - d.l.rolling(168).min()) / (d.h.rolling(168).max() - d.l.rolling(168).min()),
              "meche": ((d.c - d.l) - (d.h - d.c)) / (d.h - d.l).replace(0, np.nan),
              "h_sin": pd.Series(np.sin(d.index.hour * np.pi / 12), d.index), "h_cos": pd.Series(np.cos(d.index.hour * np.pi / 12), d.index),
              "week_end": pd.Series((d.index.dayofweek >= 5) * 1.0, d.index)}
        sortie[m] = pd.DataFrame(x).replace([np.inf, -np.inf], np.nan)
    return sortie


def suite(o: pd.Series, h: int) -> pd.Series:
    """Gain de l'ouverture suivante jusqu'à h heures plus tard."""
    return o.shift(-1 - h) / o.shift(-1) - 1


def indices_minute(t: pd.DataFrame) -> pd.DataFrame:
    """Ce que les minutes ajoutent : qui achète, à quelle vitesse, et la toute fin de l'heure."""
    agit = t.agitation_minute.rolling(168).mean()
    return pd.DataFrame({
        "achats_1": t.part_achats, "achats_15mn": t.part_achats_15, "achats_6": t.part_achats.rolling(6).mean(), "achats_24": t.part_achats.rolling(24).mean(),
        "pression_1": t.pression, "pression_24": t.pression.rolling(24).mean(), "agit_minute": np.log(t.agitation_minute / agit),
        "pire": t.pire_minute / agit, "meilleure": t.meilleure_minute / agit, "fin_15": t.fin_15 / agit, "fin_5": t.fin_5 / agit,
        "ordre": np.log(t.taille_ordre / t.taille_ordre.rolling(168).mean()), "nombre": np.log(t.ordres / t.ordres.rolling(168).mean())
    }).replace([np.inf, -np.inf], np.nan)


def modeles() -> dict:
    return {"simple": make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=500)),
            "arbres": HistGradientBoostingClassifier(max_depth=4, learning_rate=0.03, max_iter=150, min_samples_leaf=500, l2_regularization=10, random_state=0)}


def prevoir(prix: dict, h: int, modele: str, plus: dict | None = None, entrees: dict | None = None, retard: int = 0) -> pd.DataFrame:
    """Prévisions hors apprentissage, trimestre par trimestre. `plus` : résumés des minutes. `entrees` : prix `retard` minutes après l'heure."""
    x = indices(prix)
    if plus:
        x = {m: a.join(indices_minute(plus[m].reindex(a.index))) for m, a in x.items()}
    o = {m: entrees[m][f"o{retard}"].reindex(d.index) if entrees else d.o for m, d in prix.items()}
    tout = pd.concat([x[m].assign(gain=suite(o[m], h), monnaie=m) for m in prix]).dropna()
    cols, out = [c for c in tout if c not in ("gain", "monnaie")], []
    for a, b in zip(TRIMESTRES[:-1], TRIMESTRES[1:]):
        appris = tout[tout.index < a - pd.Timedelta(hours=h + 2)]       # la réponse doit être connue avant la prévision
        test = tout[(tout.index >= a) & (tout.index < b)]
        mod = modeles()[modele].fit(appris[cols], appris.gain > 0)
        out.append(test[["gain", "monnaie"]].assign(chance=mod.predict_proba(test[cols])[:, 1]))
    return pd.concat(out)


def bilan(p: pd.DataFrame, h: int) -> list[dict]:
    """Réussite selon la confiance demandée. Un seul avis par monnaie toutes les h heures, pour ne pas compter deux fois le même mouvement."""
    p = p[((p.index - TRIMESTRES[0]) // pd.Timedelta(hours=1)) % h == 0]
    sur, sens, lignes = np.maximum(p.chance, 1 - p.chance), np.where(p.chance >= 0.5, 1, -1), []
    for s in SEUILS:
        g = sur >= s
        net = sens[g] * p.gain[g] - 2 * COUT - np.where(sens[g] > 0, FINANCEMENT * h / 8766, 0)
        lignes.append({"confiance_min": s, "avis": int(g.sum()), "reussite_pct": round(float((sens[g] * p.gain[g] > 0).mean() * 100), 1) if g.any() else None,
                       "net_par_trade_pct": round(float(net.mean() * 100), 3) if g.any() else None})
    return lignes


def petit_gain_grosse_perte(prix: dict, gain=0.01, perte=0.04, duree=240) -> dict:
    """La fausse bonne idée : viser 1 %, accepter d'en perdre 4. Achats au hasard, toutes les 240 heures."""
    res = []
    for d in prix.values():
        o, haut, bas = d.o.to_numpy(), d.h.to_numpy(), d.l.to_numpy()
        for i in range(0, len(d) - duree - 1, 24):
            e, fini = o[i], o[i + duree] / o[i] - 1
            for k in range(i, i + duree):
                if bas[k] <= e * (1 - perte):                 # dans le doute, la perte compte d'abord
                    fini = -perte
                    break
                if haut[k] >= e * (1 + gain):
                    fini = gain
                    break
            res.append(fini)
    res = np.array(res)
    res = res[~np.isnan(res)]
    return {"trades": len(res), "reussite_pct": round(float((res > 0).mean() * 100), 1), "net_par_trade_pct": round(float((res.mean() - 2 * COUT) * 100), 3)}


def main() -> None:
    prix, lignes = prix_du_depot(), []
    for h in HORIZONS:
        for nom in modeles():
            p = prevoir(prix, h, nom)
            lignes += [{"heures": h, "modele": nom} | x for x in bilan(p, h)]
            print(f"{h} h, {nom} : le prix monte {100 * (p.gain > 0).mean():.1f} % du temps", flush=True)
    t = pd.DataFrame(lignes)
    t.to_csv(Path(__file__).with_suffix(".csv"), index=False, lineterminator="\n")
    print(t.to_string(index=False))
    print("Viser +1 %, risquer -4 %, achats au hasard :", petit_gain_grosse_perte(prix))


if __name__ == "__main__":
    sys.exit(main())
