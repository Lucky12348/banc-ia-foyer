"""Espace pro : dossier Confidentiel jamais lu, garde-fou « IA locale », regroupement par affaire, API des sous-agents."""
import json

from ingestion.__main__ import fichiers, interdit
from ingestion.etat import Etat
from ingestion.llm import modele_en_ligne, rapprocher
from ingestion.web import api_affaires, api_texte


def test_confidentiel_jamais_lu(tmp_path):
    for rel in ["Commun/kbis.txt", "Confidentiel/salaires.txt", "Appels d'offres/x/CONFIDENTIEL - prix.txt",
                "Appels d'offres/x/Confidentiels/a.txt", "Appels d'offres/x/rc.pdf"]:
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    vus = [r for _, r in fichiers(tmp_path, [])]
    assert vus == ["Appels d'offres/x/rc.pdf", "Commun/kbis.txt"]
    assert interdit("Confidentiel") and interdit("confidentiel_2027") and not interdit("Commun")


def test_modeles_en_ligne():
    assert modele_en_ligne("claude-haiku") and modele_en_ligne("claude-sonnet")
    assert not modele_en_ligne("qwen3-8b-2070") and not modele_en_ligne("qwen3-vl-8b-5080")


def test_rapprocher_affaires():
    connues = ["CCVLF – Gymnase lot 06"]
    assert rapprocher("ccvlf - gymnase LOT 06", connues) == "CCVLF – Gymnase lot 06"
    assert rapprocher("Mairie de Tours – école", connues) == "Mairie de Tours – école"
    assert rapprocher("divers", connues) == "Divers"


def test_api_ne_sert_ni_local_ni_sans_optin(tmp_path):
    e = Etat(f"sqlite:///{tmp_path}/e.sqlite")
    (tmp_path / "t" / "ao").mkdir(parents=True)
    (tmp_path / "t" / "ao" / "rc.pdf.md").write_text("# rc\n\n---\n\nDate limite 30/01", encoding="utf-8")
    e.enregistrer({"chemin": "ao:rc.pdf", "source": "ao", "sha256": "x", "statut": "indexe", "affaire": "Gymnase",
                   "echeances": json.dumps([])})
    e.enregistrer({"chemin": "loc:a.txt", "source": "loc", "sha256": "y", "statut": "indexe"})
    cfg = {"dossier_textes": str(tmp_path / "t"), "sources": [
        {"nom": "ao", "affaires": True, "api": True}, {"nom": "loc", "niveau": "local", "api": True},
        {"nom": "x", "api": False}]}
    assert api_affaires(e, cfg) == [{"source": "ao", "affaire": "Gymnase", "documents": 1,
                                     "derniere_maj": e.documents("ao")["ao:rc.pdf"]["maj_le"]}]
    t = api_texte(e, cfg, "ao", "Gymnase")
    assert "Date limite 30/01" in t and "Sommaire – échéances" in t
    assert api_texte(e, cfg, "loc", None) is None
    assert api_texte(e, cfg, "ao", "Inconnue") is None


def test_dossier_illisible_ne_supprime_rien(tmp_path):
    import pytest
    with pytest.raises(OSError):
        list(fichiers(tmp_path / "absent", []))
