import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "societe"))
import journee
import porte


@pytest.mark.parametrize("ecrit", ["C:\\Users\\untel", "C:\\\\Users\\\\untel", "C:/Users/untel", "c:\\users\\UNTEL"])
def test_aucune_ecriture_du_dossier_personnel_ne_passe(monkeypatch, ecrit):
    monkeypatch.setattr(journee, "RACINE", "C:\\Users\\untel\\Documents\\bacame-corp")
    monkeypatch.setattr(journee.Path, "home", staticmethod(lambda: "C:\\Users\\untel"))
    sep = "/" if "/" in ecrit else "\\\\" if "\\\\" in ecrit else "\\"
    t = journee.fin(f"FileNotFoundError: '{ecrit}{sep}Documents{sep}bacame-corp{sep}a.csv' puis '{ecrit}{sep}b.txt'")
    assert "untel" not in t.lower() and "<projet>" in t and "<perso>" in t and "a.csv" in t


def test_le_declencheur_du_pc_est_protege():
    assert porte.bloquants(["societe/robot/mise_a_jour.py", "societe/robot/usine.py"]) == ["societe/robot/mise_a_jour.py"]
