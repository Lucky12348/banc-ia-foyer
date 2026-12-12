"""Vérifie que chaque document du jeu fictif donne du texte exploitable."""
import json
import shutil
from pathlib import Path

import pytest

from ingestion.extraction import evaluer_formule, extraire

DONNEES = Path(__file__).resolve().parents[2] / "donnees"
MANIFESTES = sorted(DONNEES.glob("*/MANIFESTE.json"))
DOCS = [(m.parent, e["chemin"]) for m in MANIFESTES for e in json.loads(m.read_text(encoding="utf-8"))]
OCR_DISPO = shutil.which("tesseract") is not None


@pytest.mark.parametrize("dossier,chemin", DOCS, ids=[f"{d.name}/{c}" for d, c in DOCS])
def test_chaque_document_donne_du_texte(dossier, chemin):
    f = dossier / chemin
    if (f.suffix.lower() in (".jpg", ".jpeg", ".png") or "_scan" in f.stem) and not OCR_DISPO:
        pytest.skip("tesseract absent")
    res = extraire(f)
    assert len(res.texte.strip()) > 50, f"texte trop court ({res.methode})"


def test_formules_simples():
    feuille = {(2, 2): 10, (2, 3): 5, (2, 4): "=B2*12"}
    cell = lambda c, l: feuille.get((c, l))
    assert evaluer_formule("=B2*12", cell) == 120
    assert evaluer_formule("=SUM(B2:B3)", cell) == 15
    assert evaluer_formule("=SOMME(B2:B4)", cell) == 135
    assert evaluer_formule("=IF(B2>1,1,0)", cell) is None   # hors périmètre : on garde la formule
