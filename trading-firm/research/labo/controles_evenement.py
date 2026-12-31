"""
Trois contrôles à ajouter à toute NOUVELLE épreuve (PROTOCOLE.md, 01/01/2027). Ils s'ajoutent aux critères, n'en remplacent aucun.

1. Jumeaux : les mêmes achats, 24 h plus tôt et 24 h plus tard. S'ils gagnent autant, l'événement n'explique rien.
2. Entrée une heure plus tard : le gain doit rester positif.
3. Sans les 3 meilleurs trades : le gain doit rester positif.

`simuler(entrees)` reçoit un tableau vrai/faux (signal à la clôture i) et rend le gain net de chaque trade, frais compris.
"""

import numpy as np

DECALAGE, RETARD, MEILLEURS, JUMEAUX_MIN = 24, 1, 3, 30


def decaler(entrees: np.ndarray, heures: int) -> np.ndarray:
    out = np.zeros(len(entrees), bool)
    i = np.flatnonzero(entrees) + heures
    out[i[(i >= 0) & (i < len(entrees))]] = True
    return out


def jumeau(entrees: np.ndarray, heures: int, duree: int) -> np.ndarray:
    """Achats décalés, sauf ceux dont la durée croise celle d'un AUTRE vrai événement."""
    vrais, garde = np.flatnonzero(entrees), np.zeros(len(entrees), bool)
    for k in vrais:
        i = k + heures
        autres = vrais[vrais != k]
        if 0 <= i < len(entrees) and not (np.abs(autres - i) < duree).any():
            garde[i] = True
    return garde


def controler(simuler, entrees: np.ndarray, duree: int, prevu_d_avance: bool) -> dict:
    """prevu_d_avance : vrai pour un calendrier (échéance, heure, week-end), faux si le signal vient du prix lui-même."""
    vrai = np.asarray(simuler(entrees), float)
    r = {"net_pct": _pc(vrai), "echecs": []}
    # Après un signal de prix, le jumeau « 24 h avant » contient le mouvement qui a créé le signal : il perd ou gagne
    # à coup sûr et ne prouve rien. Il est affiché, jamais compté.
    for nom, h, compte in (("avant", -DECALAGE, prevu_d_avance), ("apres", DECALAGE, True)):
        x = np.asarray(simuler(jumeau(entrees, h, duree)), float)
        r[f"jumeau_{nom}_pct"], r[f"jumeau_{nom}_trades"] = _pc(x), len(x)
        if compte and len(x) < JUMEAUX_MIN:
            r["echecs"].append(f"jumeau {nom} : {len(x)} trades, {JUMEAUX_MIN} requis")
        elif compte and vrai.mean() <= x.mean():
            r["echecs"].append(f"ne bat pas le même achat 24 h {'plus tôt' if h < 0 else 'plus tard'}")
    tard = np.asarray(simuler(decaler(entrees, RETARD)), float)
    r["une_heure_plus_tard_pct"] = _pc(tard)
    if len(tard) == 0 or tard.mean() <= 0:
        r["echecs"].append("ne gagne plus en entrant une heure plus tard")
    reste = np.sort(vrai)[:-MEILLEURS]
    r["sans_les_3_meilleurs_pct"] = _pc(reste)
    if len(reste) == 0 or reste.mean() <= 0:
        r["echecs"].append("ne gagne plus sans ses 3 meilleurs trades")
    return r


def _pc(x: np.ndarray):
    return round(float(x.mean()) * 100, 3) if len(x) else None
