"""Appels à la passerelle LiteLLM (API compatible OpenAI) : OCR par modèle vision et classement des documents."""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import requests

CATEGORIES = ["impots", "banque", "assurance", "sante", "logement", "energie_abonnements", "vehicule_permis",
              "emploi_candidature", "paie", "chomage_france_travail", "etudes_scolarite", "famille_aidant",
              "vie_courante", "marche_public_dce", "entreprise_administratif", "courriel", "autre"]

PROMPT_CLASSEMENT = """/no_think
Tu classes des documents administratifs français. Lis l'extrait et réponds UNIQUEMENT par un objet JSON :
{"categorie": une valeur parmi %s,
 "date_document": "AAAA-MM-JJ" ou null,
 "emetteur": "organisme ou personne qui a produit le document" ou null,
 "resume": "une phrase factuelle avec les montants et échéances clés",
 "mots_cles": ["3 à 6 mots"],
 "concerne": "personne(s) du foyer ou entreprise concernée" ou null,
 "echeances": [{"date": "AAAA-MM-JJ", "heure": "HHhMM" ou null, "quoi": "action à faire ou événement, avec le montant s'il y en a un"}],
 "remplace": "si ce document modifie, rectifie, annule ou remplace un autre document (avis rectificatif, avenant, nouvelle version), décris en une phrase ce qui change (ancienne valeur → nouvelle valeur)" ou null}
Les échéances sont les dates FUTURES ou limites citées dans le document (paiement, dépôt, rendez-vous, réponse, visite, fin de contrat…), pas la date d'émission. Liste vide s'il n'y en a pas.
Fichier : %s
Extrait :
%s"""

PROMPT_AFFAIRE = """/no_think
Tu ranges les documents d'une entreprise qui répond à des appels d'offres publics. Chaque consultation (marché) est une « affaire ».
Affaires déjà connues : %s
Document à ranger :
- chemin sur le disque : %s
- catégorie : %s ; émetteur : %s ; date : %s
- résumé : %s
- début du texte : %s
Réponds UNIQUEMENT par un objet JSON : {"affaire": "..."} avec
- le nom EXACT d'une affaire connue si le document la concerne (même acheteur, même objet ou même référence) ;
- sinon un nouveau nom court au format « Acheteur – objet (lieu) », par exemple « CC Val de Loire – gymnase lot 06 (Blois) » ;
- ou « Divers » si le document ne concerne aucune consultation précise (document général de l'entreprise, publicité…)."""

MOTS_EN_LIGNE = ("claude", "gpt", "openai", "mistral", "gemini", "anthropic", "sonnet", "haiku")


def modele_en_ligne(nom: str | None) -> bool:
    """Vrai si le nom de modèle LiteLLM désigne un service en ligne (garde-fou des dossiers « IA locale »)."""
    return bool(nom) and any(m in nom.lower() for m in MOTS_EN_LIGNE)


PROMPT_OCR = ("/no_think Transcris fidèlement tout le texte de cette image de document, en français, "
              "sans rien inventer ni résumer. Garde les montants, dates et tableaux (en Markdown). "
              "Écris [illisible] pour ce que tu ne peux pas lire.")


class Passerelle:
    def __init__(self, url: str, cle: str, timeout: int = 600):
        self.url, self.timeout = url.rstrip("/"), timeout
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {cle}"

    def chat(self, modele: str, messages: list, **params) -> str:
        r = self.s.post(f"{self.url}/chat/completions", timeout=self.timeout,
                        json={"model": modele, "messages": messages, "temperature": 0, **params})
        r.raise_for_status()
        texte = r.json()["choices"][0]["message"]["content"] or ""
        return re.sub(r"(?s)<think>.*?</think>", "", texte).strip()

    def ocr(self, modele: str, image: Path) -> str:
        b64 = base64.b64encode(image.read_bytes()).decode()
        mime = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
        return self.chat(modele, [{"role": "user", "content": [
            {"type": "text", "text": PROMPT_OCR},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}])

    def classer(self, modele: str, nom: str, texte: str, max_car: int = 6000) -> dict:
        brut = self.chat(modele, [{"role": "user", "content": PROMPT_CLASSEMENT % (CATEGORIES, nom, texte[:max_car])}],
                         response_format={"type": "json_object"})
        m = re.search(r"(?s)\{.*\}", brut)
        data = json.loads(m.group(0)) if m else {}
        if data.get("categorie") not in CATEGORIES:
            data["categorie"] = "autre"
        ech = data.get("echeances")
        data["echeances"] = [e for e in ech if isinstance(e, dict) and e.get("date") and e.get("quoi")] \
            if isinstance(ech, list) else []
        return data

    def affecter(self, modele: str, rel: str, meta: dict, texte: str, connues: list[str]) -> str:
        brut = self.chat(modele, [{"role": "user", "content": PROMPT_AFFAIRE % (
            json.dumps(connues, ensure_ascii=False) if connues else "aucune", rel, meta.get("categorie"),
            meta.get("emetteur"), meta.get("date_document"), meta.get("resume"), texte[:1500])}],
            response_format={"type": "json_object"})
        m = re.search(r"(?s)\{.*\}", brut)
        nom = str((json.loads(m.group(0)) if m else {}).get("affaire") or "Divers").strip()[:120]
        return rapprocher(nom, connues)


def _cle(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def rapprocher(nom: str, connues: list[str]) -> str:
    """Ramène un nom proposé par le LLM sur une affaire existante quand seuls la casse, les accents ou la ponctuation
    diffèrent, pour éviter les doublons du type « CCVLF – Gymnase » / « ccvlf - gymnase »."""
    if _cle(nom) in ("divers", ""):
        return "Divers"
    for c in connues:
        if _cle(c) == _cle(nom):
            return c
    return nom
