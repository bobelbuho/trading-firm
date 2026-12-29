import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "societe" / "robot"))
import mise_a_jour as maj


@pytest.fixture
def pc(tmp_path, monkeypatch):
    monkeypatch.setattr(maj, "NOTE", tmp_path / "robot" / "note.txt")
    monkeypatch.setattr(maj, "VERROU", tmp_path / "verrou")

    class PC:
        appels, version, fichiers = [], "v1", "societe/epreuves.json"

        def __call__(self, *c):
            self.appels.append(c)
            return self.version if "rev-parse" in c else self.fichiers if "diff" in c else ""

        def lances(self):
            return [c for c in self.appels if c[0] == "schtasks"]
    p = PC()
    p.appels = []
    return p


def test_lance_une_seule_fois_par_version(pc):
    t = time.time()
    assert maj.verifier(pc, t) == "routine lancée" and pc.lances() == [("schtasks", "/Run", "/TN", "Bacame Corp - journee")]
    assert maj.verifier(pc, t + 60) == "trop tôt"
    assert maj.verifier(pc, t + 2000) == "rien de neuf"
    pc.version = "v2"
    assert maj.verifier(pc, t + 4000) == "routine lancée" and len(pc.lances()) == 2


def test_rien_de_neuf_ou_routine_en_cours(pc):
    maj.VERROU.write_text("en cours")
    assert maj.verifier(pc) == "routine en cours" and not pc.appels
    maj.VERROU.unlink()
    pc.fichiers = ""
    assert maj.verifier(pc) == "rien de neuf" and not pc.lances()


def test_un_echec_ne_marque_pas_la_version_et_attend_30_minutes(pc):
    def casse(*c):
        if c[0] == "schtasks":
            raise OSError("refusé")
        return pc(*c)
    t = time.time()
    with pytest.raises(OSError):
        maj.verifier(casse, t)
    assert maj.verifier(pc, t + 60) == "trop tôt" and maj.verifier(pc, t + 2000) == "routine lancée"


def test_seulement_la_routine_connue():
    code = Path(maj.__file__).read_text(encoding="utf-8")
    assert not any(x in code for x in ("git\", \"pull", "shell=True", "/Create", "/Delete", "http"))
