"""Fiches « Sommaire » : tri des échéances, mise en avant des documents rectificatifs."""
import json
from datetime import date

from ingestion.etat import Etat
from ingestion.sommaire import fiches, modifie_un_autre

DOCS = [
    {"chemin": "pro:DCE/01_RC.pdf", "statut": "indexe", "categorie": "marche_public_dce", "date_document": "2026-12-01",
     "emetteur": "Ville", "resume": "Règlement de consultation.", "concerne": "SARL",
     "echeances": json.dumps([{"date": "2027-01-23", "heure": "12h00", "quoi": "dépôt des offres"}])},
    {"chemin": "pro:DCE/06_avis_rectificatif_n1.pdf", "statut": "indexe", "categorie": "marche_public_dce",
     "date_document": "2026-12-10", "remplace": "date limite de dépôt : 23/01 → 30/01 12h",
     "echeances": json.dumps([{"date": "2027-01-30", "heure": "12h00", "quoi": "dépôt des offres"}])},
    {"chemin": "pro:notes/vieux.txt", "statut": "indexe", "categorie": "autre",
     "echeances": json.dumps([{"date": "2026-01-01", "quoi": "ancien"}, {"date": "bientôt", "quoi": "flou"}])},
    {"chemin": "pro:casse.pdf", "statut": "erreur"},
]


def test_echeances_triees_et_rectificatif():
    f = fiches("pro", DOCS, date(2026, 12, 12))
    ech = f["echeances"].splitlines()
    lignes = [l for l in ech if l.startswith("- Échéance")]
    assert [l[14:24] for l in lignes] == ["2026-01-01", "2027-01-23", "2027-01-30"]
    assert "date passée" in lignes[0]
    assert "PRIME" in lignes[2] and "PRIME" not in lignes[1]
    assert "flou" not in f["echeances"]          # date non exploitable ignorée
    assert "23/01 → 30/01" in f["echeances"]


def test_inventaire():
    inv = fiches("pro", DOCS, date(2026, 12, 12))["documents"]
    assert "## Documents qui en modifient d'autres" in inv
    assert "casse.pdf" not in inv                # documents en erreur exclus
    assert "## marche_public_dce" in inv and "de Ville" in inv


def test_detection_par_nom():
    assert modifie_un_autre({"chemin": "x:avenant_2.pdf"})
    assert not modifie_un_autre({"chemin": "x:facture.pdf"})


def test_etat_sommaire(tmp_path):
    e = Etat(f"sqlite:///{tmp_path}/e.sqlite")
    assert e.sommaire("pro:echeances") == {}
    e.enregistrer_sommaire("pro:echeances", "f1", "abc")
    e.enregistrer_sommaire("pro:echeances", "f2", "def")
    assert e.sommaire("pro:echeances") == {"owui_file_id": "f2", "empreinte": "def"}
    e.enregistrer({"chemin": "pro:a", "source": "pro", "sha256": "x", "statut": "indexe",
                   "echeances": "[]", "concerne": "Karim"})
    assert e.documents("pro")["pro:a"]["concerne"] == "Karim"


def test_repli_tesseract_pas_relu_en_boucle(monkeypatch, tmp_path):
    """Une image où la vision échoue ne doit pas être relue à chaque passage."""
    from ingestion import extraction
    monkeypatch.setattr(extraction, "_tesseract", lambda c, l: "texte")
    monkeypatch.setitem(extraction.OCR, "moteur", "vision")
    monkeypatch.setitem(extraction.OCR, "fonction", lambda c: "")
    extraction.ocr_image(tmp_path / "x.jpg")
    assert extraction.OCR["dernier"] == "tesseract-repli"
    assert not f"ocr-{extraction.OCR['dernier']}".endswith(("ocr", "ocr-tesseract"))
