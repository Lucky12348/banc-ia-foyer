"""Fiches « Sommaire » d'un dossier : la vue d'ensemble que la recherche par extraits ne donne pas.

Le RAG ne remonte que quelques passages : il rate les questions qui portent sur tout le dossier (« toutes les
échéances », « rétroplanning ») et peut citer une date périmée quand un avis rectificatif l'a changée. Après chaque
passage, le pipeline écrit donc deux fiches par base de connaissances, construites à partir des métadonnées extraites
par le LLM (table `documents`) :

- « Sommaire – échéances » : toutes les dates limites et rendez-vous, triés, une ligne autonome par échéance ;
- « Sommaire – documents » : un inventaire par catégorie, avec en tête les documents qui en modifient d'autres.
"""
from __future__ import annotations

import json
import re
from datetime import date

MOTS_MODIFICATION = re.compile(r"rectificati|modificati|avenant|annul|remplace|erratum|nouvelle[ _-]version|_v\d",
                               re.IGNORECASE)
NOMS = {"echeances": "Sommaire – échéances", "documents": "Sommaire – documents"}


def _nom(chemin: str) -> str:
    return chemin.split(":", 1)[-1]


def _liste(valeur) -> list:
    if not valeur:
        return []
    try:
        data = json.loads(valeur) if isinstance(valeur, str) else valeur
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def modifie_un_autre(doc: dict) -> bool:
    return bool(doc.get("remplace")) or bool(MOTS_MODIFICATION.search(_nom(doc["chemin"])))


def fiches(source: str, docs: list[dict], aujourd_hui: date | None = None) -> dict[str, str]:
    """Renvoie {"echeances": markdown, "documents": markdown} pour les documents indexés d'une source."""
    aujourd_hui = aujourd_hui or date.today()
    docs = sorted((d for d in docs if d.get("statut") in ("indexe", "extrait")), key=lambda d: d["chemin"])
    modifs = [d for d in docs if modifie_un_autre(d)]
    avert = ("Fiche générée automatiquement à partir des documents du dossier ; les informations ont été extraites "
             "par une IA : vérifie toujours dans le document source cité.")

    # --- échéances -------------------------------------------------------------------------------------------
    lignes = []
    for d in docs:
        prime = modifie_un_autre(d)
        for e in _liste(d.get("echeances")):
            if not isinstance(e, dict) or not re.match(r"\d{4}-\d{2}-\d{2}", str(e.get("date", ""))):
                continue
            jour = str(e["date"])[:10]
            txt = f"- Échéance du {jour}"
            if e.get("heure"):
                txt += f" à {e['heure']}"
            txt += f" : {str(e.get('quoi', '')).strip()}"
            if d.get("concerne"):
                txt += f" — concerne : {d['concerne']}"
            txt += f" — source : {_nom(d['chemin'])}"
            if prime:
                txt += " — ⚠️ document rectificatif : cette date PRIME sur celle du document d'origine"
            if jour < aujourd_hui.isoformat():
                txt += " — (date passée)"
            lignes.append((jour, txt))
    lignes.sort()
    ech = [f"# {NOMS['echeances']} du dossier « {source} »", "",
           f"Mise à jour le {aujourd_hui.isoformat()}. {len(lignes)} échéance(s) repérée(s) dans {len(docs)} "
           "document(s), triées par date. Utilise cette fiche pour les questions sur l'ensemble des échéances, "
           "un calendrier, un tableau de bord ou un rétroplanning.", avert, ""]
    if modifs:
        ech += ["Documents rectificatifs dans ce dossier (leurs dates remplacent les anciennes) : "
                + "; ".join(f"{_nom(d['chemin'])}" + (f" ({d['remplace']})" if d.get("remplace") else "")
                            for d in modifs), ""]
    ech += [t for _, t in lignes] or ["Aucune échéance repérée."]

    # --- inventaire ------------------------------------------------------------------------------------------
    inv = [f"# {NOMS['documents']} du dossier « {source} »", "",
           f"Mise à jour le {aujourd_hui.isoformat()}. Inventaire des {len(docs)} document(s) du dossier, par "
           "catégorie. Utilise cette fiche pour savoir quels documents existent, de qui ils viennent et ce qu'ils "
           "contiennent.", avert, ""]
    if modifs:
        inv += ["## Documents qui en modifient d'autres", ""]
        inv += [f"- ⚠️ {_nom(d['chemin'])} ({d.get('date_document') or 'date inconnue'}) : "
                + (d.get("remplace") or d.get("resume") or "modifie un autre document")
                + " — ses informations priment sur celles du document d'origine." for d in modifs]
        inv.append("")
    par_cat: dict[str, list[dict]] = {}
    for d in docs:
        par_cat.setdefault(d.get("categorie") or "non classé", []).append(d)
    for cat in sorted(par_cat):
        inv += [f"## {cat}", ""]
        for d in sorted(par_cat[cat], key=lambda d: (d.get("date_document") or "", d["chemin"])):
            morceaux = [d.get("date_document") or "sans date", _nom(d["chemin"])]
            if d.get("emetteur"):
                morceaux.append(f"de {d['emetteur']}")
            if d.get("concerne"):
                morceaux.append(f"concerne {d['concerne']}")
            ligne = "- " + " · ".join(morceaux)
            if d.get("resume"):
                ligne += f" : {d['resume']}"
            inv.append(ligne)
        inv.append("")
    return {"echeances": "\n".join(ech) + "\n", "documents": "\n".join(inv)}
