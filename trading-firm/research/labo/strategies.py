"""Les 6 hypothèses de PROTOCOLE.md. Toute décision prise à la clôture
s'applique à partir du jour SUIVANT."""

import numpy as np
import pandas as pd

FRAIS_ACTIONS = 0.0005
FRAIS_FONDS_X2 = 0.0045
MARGE_EMPRUNT = 0.0060
FRAIS_DEVISE = 0.0003
FINANCEMENT_DEVISE = 0.015


def fin_de_mois(index: pd.DatetimeIndex) -> np.ndarray:
    m = index.month.to_numpy()
    return np.append(m[:-1] != m[1:], False)


def _mensuel(signal: pd.Series) -> pd.Series:
    """Signal lu en fin de mois, gardé jusqu'à la fin du mois suivant."""
    return signal.where(fin_de_mois(signal.index)).ffill().shift().fillna(0.0)


def appliquer(d: pd.DataFrame, exposition: pd.Series) -> pd.Series:
    """Rendement net : exposition 0 à 1 en actions, le reste au taux court."""
    e = exposition.reindex(d.index).fillna(0.0)
    return e * d["r"] + (1 - e) * d["rf"] - e.diff().abs().fillna(e) * FRAIS_ACTIONS


def fonds_x2(d: pd.DataFrame) -> pd.Series:
    return 2 * d["r"] - d["rf"] - MARGE_EMPRUNT / 252 - FRAIS_FONDS_X2 / 252


def au_dessus_mm200(d: pd.DataFrame) -> pd.Series:
    mm = d["prix"].rolling(200).mean()
    return _mensuel((d["prix"] > mm).astype(float).where(mm.notna(), 0.0))


def h1_filtre(d: pd.DataFrame) -> pd.Series:
    return appliquer(d, au_dessus_mm200(d))


def h2_levier_filtre(d: pd.DataFrame) -> pd.Series:
    e = au_dessus_mm200(d)
    return e * fonds_x2(d) + (1 - e) * d["rf"] - e.diff().abs().fillna(e) * FRAIS_ACTIONS


def h3_volatilite(d: pd.DataFrame) -> pd.Series:
    vol = d["r"].rolling(21).std()
    cible = vol.expanding(252).median()          # connue à la date, jamais après
    return appliquer(d, _mensuel((cible / vol).clip(upper=1.0).fillna(0.0)))


def h4_fin_de_mois(d: pd.DataFrame) -> pd.Series:
    """Investi pendant le dernier jour de bourse du mois et les 3 premiers.
    Le calendrier est connu d'avance : pas de regard vers le futur."""
    last = pd.Series(fin_de_mois(d.index), index=d.index)
    e = last | last.shift(1, fill_value=False) | last.shift(2, fill_value=False) | last.shift(3, fill_value=False)
    return appliquer(d, e.astype(float))


def h5_devises(fx: pd.DataFrame) -> pd.Series:
    """Achat si la devise a monté sur 12 mois, vente sinon ; poids égaux en risque."""
    usd = fx.ffill(limit=5)
    r = usd.pct_change()
    vol = r.rolling(63).std() * np.sqrt(252)
    signal = np.sign(usd / usd.shift(252) - 1)
    weights = (signal * (0.10 / vol).clip(upper=2.0) / len(usd.columns))
    weights = weights[fin_de_mois(weights.index)].reindex(weights.index).ffill().shift()
    cost = weights.diff().abs().sum(axis=1) * FRAIS_DEVISE + weights.abs().sum(axis=1) * FINANCEMENT_DEVISE / 252
    return ((weights * r).sum(axis=1) - cost)[weights.notna().all(axis=1)]


def h6_reserve(d: pd.DataFrame, months: int = 120, seuil: float = 0.10) -> pd.DataFrame:
    """Pour chaque mois de départ : valeur finale en investissant tout de suite,
    et en gardant l'argent au taux court jusqu'à une baisse de `seuil` sous
    le plus haut d'un an (tout est alors investi). Versements 50 + 50/mois."""
    ends = np.flatnonzero(fin_de_mois(d.index))
    level = (1 + d["r"]).cumprod().to_numpy()[ends]
    cash = (1 + d["rf"]).cumprod().to_numpy()[ends]
    low = (d["prix"] <= (1 - seuil) * d["prix"].rolling(252, min_periods=200).max()).to_numpy()[ends]
    rows = []
    for s in range(12, len(ends) - months):
        now, units, reserve = 0.0, 0.0, 0.0
        for i in range(s, s + months):
            amount = 50.0 + (50.0 if i == s else 0.0)
            now += amount * (1 - FRAIS_ACTIONS) / level[i]
            reserve = reserve * (cash[i] / cash[i - 1]) + amount
            if low[i]:
                units += reserve * (1 - FRAIS_ACTIONS) / level[i]
                reserve = 0.0
        e = s + months
        rows.append((d.index[ends[s]], now * level[e], units * level[e] + reserve * cash[e] / cash[e - 1]))
    return pd.DataFrame(rows, columns=["depart", "tout_de_suite", "reserve"]).set_index("depart")


# --- Vague 2 : positions courtes, comptées comme un CFD ---

FRAIS_CFD = 0.0003
MARGE_CFD = 0.03


def cfd(d: pd.DataFrame, position: pd.Series) -> pd.Series:
    """Résultat journalier d'un CFD acheteur (1 = position égale au capital).
    Les dividendes sont crédités ; le financement court aussi le week-end."""
    e = position.reindex(d.index).fillna(0.0)
    jours = pd.Series(d.index, index=d.index).diff().dt.days.fillna(1)
    financement = d["rf"] + MARGE_CFD * jours / 365
    return e * (d["r"] - financement) - e.diff().abs().fillna(e) * FRAIS_CFD


def h7_fin_de_mois(d: pd.DataFrame) -> pd.Series:
    last = pd.Series(fin_de_mois(d.index), index=d.index)
    return cfd(d, sum(last.shift(k, fill_value=False).astype(float) for k in range(4)))


def h8_position(prix: pd.Series) -> pd.Series:
    """Position DÉCIDÉE à la clôture de chaque jour."""
    baisse = prix.diff() < 0
    signal = (baisse & baisse.shift(1, fill_value=False) & baisse.shift(2, fill_value=False)
              & (prix > prix.rolling(200).mean())).to_numpy()
    hausse = (prix.diff() > 0).to_numpy()
    out, tenue = np.zeros(len(prix)), 0
    for i in range(len(prix)):
        if tenue:
            tenue = 0 if hausse[i] or tenue >= 5 else tenue + 1
        if not tenue and signal[i]:
            tenue = 1
        out[i] = float(tenue > 0)
    return pd.Series(out, index=prix.index)


def h8_trois_baisses(d: pd.DataFrame) -> pd.Series:
    return cfd(d, h8_position(d["prix"]).shift().fillna(0.0))


def h9_peur(d: pd.DataFrame, vix: pd.Series) -> pd.Series:
    peur = (vix.reindex(d.index).ffill(limit=3) > 30).astype(float)
    return cfd(d, peur.rolling(20, min_periods=1).max().shift().fillna(0.0))
