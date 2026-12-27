"""Outils de mesure, et protections contre la chance."""

import numpy as np

SEED = 20261219


def cagr(r, per_year=252) -> float:
    r = np.asarray(r)
    return float(np.exp(np.log1p(r).sum() * per_year / len(r)) - 1)


def sharpe(r, rf, per_year=252) -> float:
    x = np.asarray(r) - np.asarray(rf)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(per_year)) if x.std() > 0 else 0.0


def max_drawdown(r) -> float:
    v = np.concatenate([[1.0], np.cumprod(1 + np.asarray(r))])
    return float((1 - v / np.maximum.accumulate(v)).max())


def _blocks(n, block, draws, rng):
    starts = rng.integers(0, n, size=(draws, int(np.ceil(n / block))))
    return ((starts[:, :, None] + np.arange(block)) % n).reshape(draws, -1)[:, :n]


def p_sharpe_superieur(a, b, rf, block=21, draws=2000, per_year=252) -> float:
    """Probabilité d'observer un tel avantage de Sharpe de `a` sur `b` si les
    deux se valaient vraiment (bootstrap par blocs, centré)."""
    a, b, rf = (np.asarray(x, dtype=float) for x in (a, b, rf))
    rng, n = np.random.default_rng(SEED), len(a)
    xa, xb = a - rf, b - rf
    observed = xa.mean() / xa.std() - xb.mean() / xb.std()
    count, done = 0, 0
    while done < draws:
        size = min(200, draws - done)
        idx = _blocks(n, block, size, rng)
        ya, yb = xa[idx], xb[idx]
        diff = ya.mean(1) / ya.std(1) - yb.mean(1) / yb.std(1)
        count += int((diff - observed >= observed).sum())
        done += size
    return (count + 1) / (draws + 1)


def p_moyenne_positive(x, block=21, draws=2000) -> float:
    x = np.asarray(x, dtype=float)
    rng, n, count, done = np.random.default_rng(SEED), len(x), 0, 0
    while done < draws:
        size = min(200, draws - done)
        means = x[_blocks(n, block, size, rng)].mean(1)
        count += int((means - x.mean() >= x.mean()).sum())
        done += size
    return (count + 1) / (draws + 1)


def holm(p_values: dict[str, float], essais: int) -> dict[str, float]:
    """p corrigées du nombre TOTAL d'essais, y compris ceux arrêtés avant."""
    out, running = {}, 0.0
    for rank, (name, p) in enumerate(sorted(p_values.items(), key=lambda kv: kv[1])):
        running = max(running, min(1.0, p * (essais - rank)))
        out[name] = running
    return out


def versements(growth, months: int, first=50.0, monthly=50.0):
    """Valeur finale de versements mensuels pour TOUTES les dates de départ.
    `growth` = rendements mensuels ; versement en début de mois."""
    g = np.asarray(growth, dtype=float)
    level = np.concatenate([[1.0], np.cumprod(1 + g)])
    n = len(g) - months + 1
    inverse = np.concatenate([[0.0], np.cumsum(1 / level[:-1])])
    s = np.arange(n)
    return level[s + months] * (monthly * (inverse[s + months] - inverse[s]) + first / level[s])
