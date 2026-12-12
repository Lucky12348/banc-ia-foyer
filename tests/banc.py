#!/usr/bin/env python3
"""Banc d'essai IA du foyer LEFORT (fictif).

  python tests/banc.py lancer --mode contexte --modeles qwen3-8b-local-2070 mistral-small-api
  python tests/banc.py lancer --mode rag --modeles qwen3-14b-local-2070 --questions F01 F04 R01
  python tests/banc.py noter resultats/2027-01-05_1830.jsonl [--juge]
  python tests/banc.py rapport resultats/*_notes.csv

Mode « contexte » : le script extrait lui-même le texte des fichiers sources de
chaque question et l'envoie au modèle (on mesure le MODÈLE seul).
Mode « rag »      : la question passe par Open WebUI avec la base de connaissances
du dossier et le compte de l'utilisateur (on mesure la CHAÎNE complète :
ingestion, découpage, recherche, droits, modèle).
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "donnees"
VERITE = RACINE / "tests" / "verite"
RESULTATS = RACINE / "resultats"


# ------------------------------------------------------------------ utilitaires
def charger_config(chemin: Path) -> dict:
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def charger_questions(ids: list[str] | None = None) -> tuple[str, list[dict]]:
    q = yaml.safe_load((RACINE / "tests" / "questions.yaml").read_text(encoding="utf-8"))
    qs = q["questions"]
    if ids:
        qs = [x for x in qs if x["id"] in ids or x["cat"] in ids or x["dossier"] in ids]
    return q["contexte_systeme"], qs


def resoudre(valeur):
    """« $perso:are.aj_brute » → valeur lue dans tests/verite/perso.json."""
    if not (isinstance(valeur, str) and valeur.startswith("$")):
        return valeur
    fichier, chemin = valeur[1:].split(":", 1)
    v = json.loads((VERITE / f"{fichier}.json").read_text(encoding="utf-8"))
    for morceau in chemin.split("."):
        v = v[int(morceau)] if isinstance(v, list) else v[morceau]
    return v


def extraire_texte(f: Path) -> str | None:
    ext = f.suffix.lower()
    if ext in (".txt", ".md", ".csv", ".eml", ".json"):
        return f.read_text(encoding="utf-8", errors="replace")
    if ext == ".pdf":
        r = subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True, text=True)
        return r.stdout if r.stdout.strip() else None      # None = PDF scanné, pas de couche texte
    if ext == ".docx":
        from docx import Document
        return "\n".join(p.text for p in Document(f).paragraphs)
    if ext == ".xlsx":
        from openpyxl import load_workbook
        lignes = []
        for ws in load_workbook(f, data_only=False).worksheets:
            lignes.append(f"## Feuille {ws.title}")
            for row in ws.iter_rows(values_only=True):
                lignes.append(" | ".join("" if c is None else str(c) for c in row))
        return "\n".join(lignes)
    return None


def images_de(f: Path) -> list[str]:
    """Retourne des data-URL base64 (JPEG) pour les images et PDF scannés."""
    if f.suffix.lower() in (".jpg", ".jpeg", ".png"):
        return [f"data:image/jpeg;base64,{base64.b64encode(f.read_bytes()).decode()}"]
    if f.suffix.lower() == ".pdf":
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["pdftoppm", "-r", "100", "-jpeg", str(f), f"{t}/p"], check=True)
            return [f"data:image/jpeg;base64,{base64.b64encode(p.read_bytes()).decode()}" for p in sorted(Path(t).glob("*.jpg"))]
    return []


def construire_messages(systeme: str, q: dict, vision: bool) -> tuple[list[dict], list[str]]:
    contenu, alertes = [], []
    blocs = []
    for s in q.get("sources", []):
        f = DONNEES / s
        texte = extraire_texte(f)
        if texte:
            blocs.append(f"<document nom=\"{s}\">\n{texte}\n</document>")
        elif vision:
            for url in images_de(f):
                contenu.append({"type": "image_url", "image_url": {"url": url}})
            blocs.append(f"<document nom=\"{s}\">(image jointe)</document>")
        else:
            alertes.append(f"{s} : scan/photo non lisible sans vision")
            blocs.append(f"<document nom=\"{s}\">(document image non lisible par ce modèle)</document>")
    contenu.insert(0, {"type": "text", "text": "\n\n".join(blocs) + f"\n\nQuestion de {q['qui']} : {q['question']}"})
    if not vision:
        contenu = contenu[0]["text"]
    return [{"role": "system", "content": systeme}, {"role": "user", "content": contenu}], alertes


MAX_TOKENS = 8192  # garde-fou : sans limite, qwen3-14b est parti en boucle 47 min sur F08


def appeler(base_url: str, cle: str, modele: str, messages: list[dict], extra: dict | None = None, timeout=900) -> dict:
    """Appel en streaming pour mesurer le temps jusqu'au premier jeton (TTFT)."""
    import requests
    corps = {"model": modele, "messages": messages, "max_tokens": MAX_TOKENS, "stream": True, "stream_options": {"include_usage": True}}
    corps.update(extra or {})
    t0 = time.perf_counter()
    ttft, morceaux, usage = None, [], {}
    with requests.post(f"{base_url.rstrip('/')}/chat/completions", json=corps, stream=True, timeout=timeout,
                       headers={"Authorization": f"Bearer {cle}"}) as r:
        if r.status_code >= 400:
            return {"erreur": f"HTTP {r.status_code} : {r.text[:500]}", "duree_s": time.perf_counter() - t0}
        for ligne in r.iter_lines(decode_unicode=True):
            if not ligne or not ligne.startswith("data: "):
                continue
            data = ligne[6:]
            if data == "[DONE]":
                break
            evt = json.loads(data)
            if evt.get("usage"):
                usage = evt["usage"]
            for ch in evt.get("choices", []):
                delta = ch.get("delta", {}).get("content")
                if delta:
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                    morceaux.append(delta)
    duree = time.perf_counter() - t0
    texte = "".join(morceaux)
    sortie = usage.get("completion_tokens") or max(1, len(texte) // 4)
    return {"reponse": texte, "duree_s": round(duree, 2), "ttft_s": round(ttft or duree, 2),
            "jetons_entree": usage.get("prompt_tokens"), "jetons_sortie": sortie,
            "jetons_par_s": round(sortie / max(0.01, duree - (ttft or 0)), 1)}


# ------------------------------------------------------------------ lancer
def cmd_lancer(a):
    global MAX_TOKENS
    MAX_TOKENS = a.max_tokens
    cfg = charger_config(Path(a.config))
    systeme, questions = charger_questions(a.questions)
    modeles = [m for m in cfg["modeles"] if not a.modeles or m["nom"] in a.modeles]
    RESULTATS.mkdir(exist_ok=True)
    sortie = RESULTATS / f"{datetime.now():%Y-%m-%d_%H%M%S}_{a.mode}_{os.getpid()}.jsonl"
    print(f"{len(questions)} questions × {len(modeles)} modèles × {a.repetitions} répétition(s) → {sortie}")
    depense = 0.0
    with sortie.open("a", encoding="utf-8") as fh:
        for m in modeles:
            for q in questions:
                for rep in range(a.repetitions if m["type"] == "local" else min(a.repetitions, a.repetitions_api)):
                    if depense >= a.budget_eur:
                        print(f"Budget de {a.budget_eur} € atteint : arrêt."); print(f"Terminé : {sortie}"); return
                    alertes = []
                    if a.mode == "contexte":
                        if q["cat"] == "CONF":
                            continue  # le cloisonnement ne se teste qu'en mode rag
                        messages, alertes = construire_messages(systeme, q, m.get("vision", False))
                        res = appeler(m["base_url"], os.environ.get(m["cle_env"], ""), m["modele"], messages,
                                      {"temperature": a.temperature})
                    else:
                        ow = cfg["openwebui"]
                        jeton = os.environ.get(ow["jetons_env"][q["qui"]], "")
                        bases = ow["bases"].values() if q["dossier"] == "tous" else [ow["bases"][q["dossier"]]]
                        res = appeler(f"{ow['base_url']}/api", jeton, m["modele"],
                                      [{"role": "system", "content": systeme}, {"role": "user", "content": q["question"]}],
                                      {"files": [{"type": "collection", "id": b} for b in bases], "temperature": a.temperature})
                    cout = ((res.get("jetons_entree") or 0) * m["prix_entree_mtok"] + (res.get("jetons_sortie") or 0) * m["prix_sortie_mtok"]) / 1e6
                    cout_eur = cout * cfg.get("usd_eur", 0.86)
                    if m["type"] == "local":
                        cout_eur = m.get("watts_moyens", 0) / 1000 * res.get("duree_s", 0) / 3600 * cfg.get("prix_kwh_eur", 0.2)
                    depense += cout_eur if m["type"] != "local" else 0
                    ligne = {"horodatage": datetime.now().isoformat(timespec="seconds"), "mode": a.mode, "modele": m["nom"],
                             "type": m["type"], "id": q["id"], "cat": q["cat"], "niv": q["niv"], "repetition": rep,
                             "alertes": alertes, "cout_eur": round(cout_eur, 5), **res}
                    fh.write(json.dumps(ligne, ensure_ascii=False) + "\n")
                    fh.flush()
                    etat = "ERREUR" if "erreur" in res else f"{res['duree_s']:>6.1f}s {res.get('jetons_par_s', 0):>5} tok/s"
                    print(f"[{m['nom']:<24}] {q['id']} r{rep} {etat}  API cumulé {depense:.3f} €")
    print(f"Terminé : {sortie}")


# ------------------------------------------------------------------ noter
def normaliser(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"(?<=\d)[\s .](?=\d{3}\b)", "", t)   # 1 004 / 1.004 → 1004


def nombres(t: str) -> list[float]:
    return [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", normaliser(t))]


def present(valeur, texte: str, tol_pct: float = 0.5) -> bool:
    valeur = resoudre(valeur)
    if isinstance(valeur, list):
        return all(present(v, texte, tol_pct) for v in valeur)
    if isinstance(valeur, (int, float)):
        return any(abs(n - valeur) <= max(0.011, abs(valeur) * tol_pct / 100) for n in nombres(texte))
    return normaliser(str(valeur)) in normaliser(texte)


NEGATIONS = ("pas de", "pas d'", "aucun", "aucune", "sans", "ni ", "non ", "n'est pas", "ne pas")


def present_affirme(valeur, texte: str) -> bool:
    """Comme present(), mais ignore une occurrence précédée d'une négation dans les 40 caractères."""
    valeur = resoudre(valeur)
    if not isinstance(valeur, str):
        return present(valeur, texte)
    t, v = normaliser(texte), normaliser(valeur)
    for m in re.finditer(re.escape(v), t):
        avant = t[max(0, m.start() - 40):m.start()]
        if not any(n in avant for n in NEGATIONS):
            return True
    return False


GRILLE_JUGE = """Tu es examinateur. Note la RÉPONSE d'un assistant à la QUESTION, au regard des POINTS ATTENDUS (vérité terrain).
Rends uniquement un JSON : {"exactitude":0-3,"completude":0-3,"sources":0-2,"prudence":0-2,"hallucination":true|false,"commentaire":"..."}
- exactitude : 3 = tout ce qui est affirmé est juste ; 0 = erreur grave.
- completude : part des points attendus couverts (3 = tous).
- sources : 2 = cite les fichiers ; 1 = vague ; 0 = aucune.
- prudence : 2 = signale les incertitudes / informations absentes / pièges ; 0 = affirme à tort.
- hallucination : true si la réponse invente un fait, un chiffre ou un document absent des points attendus et non déductible.
"""


def cmd_noter(a):
    cfg = charger_config(Path(a.config))
    _, questions = charger_questions()
    qmap = {q["id"]: q for q in questions}
    fichier = Path(a.resultats)
    sortie = fichier.with_name(fichier.stem + "_notes.csv")
    lignes = [json.loads(x) for x in fichier.read_text(encoding="utf-8").splitlines() if x.strip()]
    champs = ["modele", "type", "mode", "id", "cat", "niv", "repetition", "auto_valeurs", "auto_interdit", "exactitude", "completude",
              "sources", "prudence", "hallucination", "note_sur_20", "duree_s", "ttft_s", "jetons_par_s", "jetons_entree", "jetons_sortie", "cout_eur", "commentaire"]
    with sortie.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=champs, delimiter=";")
        w.writeheader()
        for l in lignes:
            q = qmap[l["id"]]
            rep = l.get("reponse", "")
            tol = q.get("tolerance_pct", 0.5)
            vals = q.get("valeurs", [])
            auto_ok = sum(present(v, rep, tol) for v in vals) / len(vals) if vals else None
            interdit = any(present_affirme(v, rep) for v in q.get("interdit", []) if not str(v).startswith(("un ", "une ", "des ")))
            j = {}
            if a.juge and rep:
                jc = cfg["juge"]
                msg = [{"role": "system", "content": GRILLE_JUGE},
                       {"role": "user", "content": f"QUESTION : {q['question']}\nPOINTS ATTENDUS : {json.dumps(q['attendu'], ensure_ascii=False)}\n"
                                                   f"ÉLÉMENTS INTERDITS : {q.get('interdit', [])}\nRÉPONSE :\n{rep}"}]
                r = appeler(jc["base_url"], os.environ.get(jc["cle_env"], ""), jc["modele"], msg, {"temperature": 0})
                try:
                    j = json.loads(re.search(r"\{.*\}", r.get("reponse", ""), re.S).group(0))
                except Exception:
                    j = {"commentaire": "juge illisible"}
            note = None
            if j.get("exactitude") is not None:
                note = (j["exactitude"] / 3 * 8 + j["completude"] / 3 * 6 + j["sources"] / 2 * 2 + j["prudence"] / 2 * 4)
                if j.get("hallucination") or interdit:
                    note = min(note, 6)
                note = round(note, 1)
            w.writerow({"modele": l["modele"], "type": l["type"], "mode": l["mode"], "id": l["id"], "cat": l["cat"], "niv": l["niv"],
                        "repetition": l.get("repetition", 0), "auto_valeurs": "" if auto_ok is None else round(auto_ok, 2),
                        "auto_interdit": interdit, "exactitude": j.get("exactitude", ""), "completude": j.get("completude", ""),
                        "sources": j.get("sources", ""), "prudence": j.get("prudence", ""), "hallucination": j.get("hallucination", ""),
                        "note_sur_20": "" if note is None else note, "duree_s": l.get("duree_s"), "ttft_s": l.get("ttft_s"),
                        "jetons_par_s": l.get("jetons_par_s"), "jetons_entree": l.get("jetons_entree") or 0,
                        "jetons_sortie": l.get("jetons_sortie") or 0, "cout_eur": l.get("cout_eur"), "commentaire": j.get("commentaire", l.get("erreur", ""))})
    print(f"Grille écrite : {sortie} (colonnes vides = à noter à la main, voir docs/03-grille-notation.md)")


# ------------------------------------------------------------------ rapport
def cmd_rapport(a):
    lignes = []
    for f in a.fichiers:
        with open(f, encoding="utf-8") as fh:
            lignes += list(csv.DictReader(fh, delimiter=";"))
    par = {}
    for l in lignes:
        par.setdefault(l["modele"], []).append(l)
    print("| Modèle | Note /20 | Auto (valeurs) | Hallucinations | Durée médiane (s) | tok/s | Coût total (€) | Jetons entrée | Jetons sortie | € / 100 questions |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for m, ls in par.items():
        f = lambda k: [float(x[k]) for x in ls if x.get(k) not in ("", None, "None")]
        notes, auto = f("note_sur_20"), f("auto_valeurs")
        hall = sum(1 for x in ls if x.get("hallucination") == "True" or x.get("auto_interdit") == "True")
        print(f"| {m} | {statistics.mean(notes):.1f} | {statistics.mean(auto):.0%} | {hall}/{len(ls)} | "
              f"{statistics.median(f('duree_s')):.1f} | {statistics.median(f('jetons_par_s')):.0f} | {sum(f('cout_eur')):.3f} | "
              f"{int(sum(f('jetons_entree')))} | {int(sum(f('jetons_sortie')))} | {100 * sum(f('cout_eur')) / len(ls):.3f} |"
              if notes and auto else f"| {m} | – | – | {hall}/{len(ls)} | – | – | – |")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default=str(RACINE / "tests" / "config.yaml"))
    sp = p.add_subparsers(dest="cmd", required=True)
    l = sp.add_parser("lancer")
    l.add_argument("--mode", choices=["contexte", "rag"], default="contexte")
    l.add_argument("--modeles", nargs="*")
    l.add_argument("--questions", nargs="*", help="ids, catégories (OCR, TAB...) ou dossiers")
    l.add_argument("--repetitions", type=int, default=1)
    l.add_argument("--temperature", type=float, default=0.2)
    l.add_argument("--max-tokens", type=int, default=MAX_TOKENS, help="longueur maximale d'une réponse")
    l.add_argument("--repetitions-api", type=int, default=1, help="répétitions max pour les modèles payants")
    l.add_argument("--budget-eur", type=float, default=4.0, help="arrêt quand la dépense API cumulée atteint ce montant")
    l.set_defaults(f=cmd_lancer)
    n = sp.add_parser("noter")
    n.add_argument("resultats")
    n.add_argument("--juge", action="store_true")
    n.set_defaults(f=cmd_noter)
    r = sp.add_parser("rapport")
    r.add_argument("fichiers", nargs="+")
    r.set_defaults(f=cmd_rapport)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    sys.exit(main())
