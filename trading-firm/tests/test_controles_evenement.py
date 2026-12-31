import numpy as np

from research.labo import controles_evenement as ce

N, DUREE = 60_000, 6


def monde(graine=0, bonus=0.0, heures=1):
    rng = np.random.default_rng(graine)
    r = rng.normal(0, 0.003, N)
    ev = np.zeros(N, bool)
    ev[200:N - 200:97] = True
    for i in np.flatnonzero(ev):
        r[i + 1:i + 1 + heures] += bonus / heures
    s = np.r_[0, np.cumsum(r)]
    return ev, lambda e: np.array([np.expm1(s[i + 1 + DUREE] - s[i + 1]) - 0.016 for i in np.flatnonzero(e) if i + 1 + DUREE <= N])


def test_vrai_evenement_accepte():
    ev, sim = monde(bonus=0.03, heures=6)
    r = ce.controler(sim, ev, DUREE, True)
    assert not r["echecs"] and r["net_pct"] > 1 > r["jumeau_apres_pct"]


def test_hausse_permanente_refusee():
    _, _ = monde()
    rng = np.random.default_rng(5)
    s = np.r_[0, np.cumsum(rng.normal(0.004, 0.003, N))]           # tout achat gagne : l'événement n'y est pour rien
    refus = 0
    for g in range(20):
        ev = np.zeros(N, bool)
        ev[np.random.default_rng(g).integers(50, 90) + np.arange(0, N - 200, 97)] = True
        sim = lambda e: np.array([np.expm1(s[i + 7] - s[i + 1]) - 0.016 for i in np.flatnonzero(e) if i + 7 <= N])
        refus += any("ne bat pas" in x for x in ce.controler(sim, ev, DUREE, True)["echecs"])
    assert refus >= 10                                              # deux jumeaux à battre : environ 2 refus sur 3


def test_gain_dans_la_premiere_heure_seulement_refuse():
    ev, sim = monde(bonus=0.03, heures=1)
    assert ce.controler(sim, ev, DUREE, True)["echecs"] == ["ne gagne plus en entrant une heure plus tard"]


def test_trois_coups_de_chance_refuses():
    ev = np.zeros(1000, bool)
    ev[100:900:20] = True
    gains = np.full(ev.sum(), -0.001)
    gains[:3] = 1.0
    sim = lambda e: gains if e is ev else np.full(int(e.sum()), 0.0001)
    assert "ne gagne plus sans ses 3 meilleurs trades" in ce.controler(sim, ev, 6, False)["echecs"]


def test_jumeau_ecarte_s_il_croise_un_autre_evenement():
    ev = np.zeros(200, bool)
    ev[[50, 76, 150]] = True                                        # 50 + 24 = 74, à 2 h du vrai 76
    assert list(np.flatnonzero(ce.jumeau(ev, 24, 6))) == [100, 174]


def test_signal_de_prix_le_jumeau_d_avant_ne_compte_pas():
    ev, sim = monde(bonus=0.03, heures=6)
    triche = lambda e: sim(e) + (1.0 if e[np.flatnonzero(ev)[0] - 24] else 0.0)     # jumeau « avant » artificiellement gagnant
    assert ce.controler(triche, ev, DUREE, True)["echecs"] and not ce.controler(triche, ev, DUREE, False)["echecs"]
