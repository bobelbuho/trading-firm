import asyncio
from datetime import timezone

import pytest

from research.labo.strategies import h8_position
from research.rejouer_robot import replay
from config.strategy import PARAMS
from tests.test_trois_baisses import bougies, serie


@pytest.mark.parametrize("kw", [{}, {"redemarrage": 2}, {"panne": 0.4, "redemarrage": 5}])
def test_robot_complet_egal_au_labo(kw):
    prix = serie(7, 800)
    bars = [{**b, "timestamp": b["timestamp"].replace(tzinfo=timezone.utc)} for b in bougies(prix)]
    r = asyncio.run(replay(bars, **kw))
    pos = h8_position(prix)
    labo = {t.date() for t in pos.index[(pos == 1) & (pos.shift() == 0)] if t >= pos.index[PARAMS.bars_needed]}
    robot = {t.date() for t in r["entrees"]}
    assert r["ouvertes"] + len(r["trades"]) == len(r["entrees"])
    if not kw.get("panne"):
        assert robot == labo and len(labo) > 10
