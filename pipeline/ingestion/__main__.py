"""python -m ingestion lancer|boucle|etat  — voir README."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import logging
import os
import sys
import time
from pathlib import Path

import yaml

from . import extraction, sommaire
from .etat import Etat, maintenant
from .extraction import FormatNonGere, extraire
from .llm import Passerelle
from .openwebui import OpenWebUI

log = logging.getLogger("ingestion")
IGNORER_DEFAUT = ["desktop.ini", "Thumbs.db", "*.ico", "~$*", ".*", "MANIFESTE.json", "*.tmp", "*.part"]


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def fichiers(racine: Path, ignorer: list[str]):
    for p in sorted(racine.rglob("*")):
        rel = p.relative_to(racine)
        if p.is_file() and not any(fnmatch.fnmatch(part, m) for part in rel.parts for m in ignorer):
            yield p, rel.as_posix()


def vision_disponible(ocr_cfg: dict) -> bool:
    """Le PC du modèle vision est-il allumé ? (simple GET sur l'Ollama distant, 3 s max)"""
    url = ocr_cfg.get("verif_url")
    if not url:
        return True
    try:
        import requests
        return requests.get(url, timeout=3).ok
    except Exception:
        return False


def document_markdown(rel: str, source: str, res, meta: dict) -> str:
    lignes = [f"# {Path(rel).name}", "", f"- Dossier : {source} / {rel}",
              f"- Extraction : {res.methode}" + (f" (OCR sur {res.pages_ocr} page(s))" if res.pages_ocr else "")]
    for cle, lib in (("categorie", "Catégorie"), ("date_document", "Date du document"), ("emetteur", "Émetteur"),
                     ("resume", "Résumé")):
        if meta.get(cle):
            lignes.append(f"- {lib} : {meta[cle]}")
    if meta.get("concerne"):
        lignes.append(f"- Concerne : {meta['concerne']}")
    if meta.get("remplace"):
        lignes.append(f"- ⚠️ Modifie un autre document : {meta['remplace']} (ces informations priment)")
    for e in meta.get("echeances") or []:
        lignes.append(f"- Échéance : {e.get('date')}" + (f" à {e['heure']}" if e.get("heure") else "")
                      + f" — {e.get('quoi')}")
    return "\n".join(lignes) + "\n\n---\n\n" + res.texte.strip() + "\n"


def completer_classement(etat: Etat, passerelle: Passerelle, modele: str, nom: str, sortie: Path):
    """Migration v0.3 : ajoute échéances / personne concernée / rectificatif aux documents classés avant la v0.3,
    à partir du texte déjà extrait (pas de nouvel OCR)."""
    for cle, doc in etat.documents(nom).items():
        if doc["statut"] not in ("indexe", "extrait") or doc.get("echeances") is not None:
            continue
        rel = cle.split(":", 1)[1]
        md = sortie / nom / (rel + ".md")
        if not md.exists():
            continue
        texte = md.read_text(encoding="utf-8").split("\n---\n", 1)[-1]
        try:
            meta = passerelle.classer(modele, rel, texte)
        except Exception as e:
            log.warning("[%s] complément de classement impossible pour %s : %s", nom, rel, e)
            continue
        etat.enregistrer({**doc, "concerne": meta.get("concerne"), "remplace": meta.get("remplace"),
                          "echeances": json.dumps(meta.get("echeances") or [], ensure_ascii=False)})
        log.info("[%s] COMPLÉTÉ  %s (%d échéance(s))", nom, rel, len(meta.get("echeances") or []))


def publier_sommaires(etat: Etat, owui, kid: str | None, nom: str, sortie: Path):
    """Écrit les fiches « Sommaire » de la source et les remplace dans la base si leur contenu a changé."""
    for typ, md in sommaire.fiches(nom, list(etat.documents(nom).values())).items():
        cle = f"{nom}:{typ}"
        empreinte = hashlib.sha256(md.encode()).hexdigest()
        ancien = etat.sommaire(cle)
        if ancien.get("empreinte") == empreinte and (ancien.get("owui_file_id") or not owui):
            continue
        fichier = f"_{sommaire.NOMS[typ]}.md"
        (sortie / nom).mkdir(parents=True, exist_ok=True)
        (sortie / nom / fichier).write_text(md, encoding="utf-8")
        fid = None
        if owui and kid:
            if ancien.get("owui_file_id"):
                try:
                    owui.retirer(kid, ancien["owui_file_id"])
                except Exception as e:
                    log.warning("[%s] ancien sommaire non retiré : %s", nom, e)
            fid = owui.televerser(fichier, md.encode())
            owui.attendre_traitement(fid)
            owui.ajouter(kid, fid)
        etat.enregistrer_sommaire(cle, fid, empreinte)
        log.info("[%s] SOMMAIRE  %s mis à jour", nom, sommaire.NOMS[typ])


def lancer(cfg: dict, etat: Etat, sans_owui: bool, seulement: list[str] | None, forcer: bool) -> dict:
    debut, t0 = maintenant(), time.time()
    stats = {"debut": debut, "vus": 0, "nouveaux": 0, "modifies": 0, "supprimes": 0, "erreurs": 0}
    ocr_cfg, cls_cfg = cfg.get("ocr", {}), cfg.get("classement", {})
    sortie = Path(cfg.get("dossier_textes", "/data/textes"))
    ignorer = IGNORER_DEFAUT + cfg.get("ignorer", [])

    passerelle = None
    if cls_cfg.get("actif") or ocr_cfg.get("moteur", "tesseract") != "tesseract":
        passerelle = Passerelle(cfg["litellm"]["url"], os.environ.get(cfg["litellm"]["cle_env"], ""))
    vision_dispo = False
    if ocr_cfg.get("moteur", "tesseract") != "tesseract":
        vision_dispo = vision_disponible(ocr_cfg)
        extraction.OCR.update(moteur="vision" if vision_dispo else "tesseract",
                              fonction=lambda img: passerelle.ocr(ocr_cfg["modele"], img))
        log.info("OCR : %s", "modèle vision " + ocr_cfg["modele"] if vision_dispo else "Tesseract (vision indisponible)")
    owui = None if sans_owui else OpenWebUI(cfg["openwebui"]["url"], os.environ.get(cfg["openwebui"]["cle_env"], ""))

    for src in cfg["sources"]:
        nom, racine, kid = src["nom"], Path(src["chemin"]), src.get("knowledge_id")
        if seulement and nom not in seulement:
            continue
        if not racine.is_dir():
            log.error("[%s] dossier introuvable : %s", nom, racine)
            stats["erreurs"] += 1
            continue
        if owui:
            log.info("[%s] base de connaissances « %s »", nom, owui.base(kid).get("name"))
        connus, vus = etat.documents(nom), set()
        for chemin, rel in fichiers(racine, ignorer):
            cle = f"{nom}:{rel}"
            vus.add(cle)
            stats["vus"] += 1
            st = chemin.stat()
            ancien = connus.get(cle)
            deja = ("ignore", "extrait") if sans_owui else ("ignore", "indexe")
            a_ameliorer = bool(vision_dispo and ancien and (ancien.get("methode") or "").endswith(("ocr", "ocr-tesseract")))
            if (ancien and ancien["statut"] in deja and not forcer and not a_ameliorer
                    and ancien.get("mtime") == st.st_mtime and ancien.get("octets") == st.st_size):
                continue                                   # inchangé : on ne relit même pas le fichier
            empreinte = sha256(chemin)
            if ancien and ancien["sha256"] == empreinte and ancien["statut"] in deja and not forcer and not a_ameliorer:
                etat.enregistrer({**ancien, "mtime": st.st_mtime})   # simple changement de date
                continue
            doc = {"chemin": cle, "source": nom, "sha256": empreinte, "octets": st.st_size, "mtime": st.st_mtime,
                   "extension": chemin.suffix.lower()}
            try:
                t = time.time()
                res = extraire(chemin, ocr_cfg.get("langue", "fra"), ocr_cfg.get("dpi", 300))
                doc.update(methode=res.methode, pages=res.pages, pages_ocr=res.pages_ocr,
                           nb_caracteres=len(res.texte), duree_extraction_ms=int((time.time() - t) * 1000))
                meta = {}
                if cls_cfg.get("actif") and res.texte.strip():
                    try:
                        meta = passerelle.classer(cls_cfg["modele"], rel, res.texte)
                        doc.update(categorie=meta.get("categorie"), date_document=meta.get("date_document"),
                                   emetteur=meta.get("emetteur"), resume=meta.get("resume"),
                                   mots_cles=json.dumps(meta.get("mots_cles") or [], ensure_ascii=False),
                                   concerne=meta.get("concerne"), remplace=meta.get("remplace"),
                                   echeances=json.dumps(meta.get("echeances") or [], ensure_ascii=False),
                                   modele_classement=cls_cfg["modele"])
                    except Exception as e:  # le classement est un bonus : on indexe quand même
                        log.warning("[%s] classement impossible pour %s : %s", nom, rel, e)
                md = document_markdown(rel, nom, res, meta)
                cible = sortie / nom / (rel + ".md")
                cible.parent.mkdir(parents=True, exist_ok=True)
                cible.write_text(md, encoding="utf-8")
                if owui:
                    if ancien and ancien.get("owui_file_id"):
                        owui.retirer(kid, ancien["owui_file_id"])
                    fid = owui.televerser(rel.replace("/", " - ") + ".md", md.encode())
                    owui.attendre_traitement(fid)
                    owui.ajouter(kid, fid)
                    doc["owui_file_id"] = fid
                doc["statut"] = "indexe" if owui else "extrait"
                stats["modifies" if ancien else "nouveaux"] += 1
                log.info("[%s] %-9s %s (%s, %d car.)", nom, "MAJ" if ancien else "NOUVEAU", rel, res.methode,
                         len(res.texte))
            except FormatNonGere as e:
                doc.update(statut="ignore", erreur=f"format non géré : {e}")
                log.info("[%s] ignoré (format %s) : %s", nom, e, rel)
            except Exception as e:
                doc.update(statut="erreur", erreur=str(e)[:500])
                stats["erreurs"] += 1
                log.error("[%s] ERREUR %s : %s", nom, rel, e)
            etat.enregistrer(doc)
        for cle, ancien in connus.items():           # fichiers disparus du NAS
            if cle not in vus:
                if owui and ancien.get("owui_file_id"):
                    try:
                        owui.retirer(kid, ancien["owui_file_id"])
                    except Exception as e:
                        log.warning("[%s] retrait impossible de %s : %s", nom, cle, e)
                etat.supprimer(cle)
                stats["supprimes"] += 1
                log.info("[%s] SUPPRIMÉ %s", nom, cle)
        if cls_cfg.get("actif"):
            completer_classement(etat, passerelle, cls_cfg["modele"], nom, sortie)
        if cfg.get("sommaire", {}).get("actif", True):
            try:
                publier_sommaires(etat, owui, kid, nom, sortie)
            except Exception as e:
                stats["erreurs"] += 1
                log.error("[%s] sommaire impossible : %s", nom, e)
    stats.update(fin=maintenant(), duree_s=round(time.time() - t0, 1))
    etat.journaliser(stats)
    log.info("Bilan : %s", {k: v for k, v in stats.items() if k not in ("debut", "fin")})
    return stats


def main(argv=None):
    p = argparse.ArgumentParser(prog="ingestion", description=__doc__)
    p.add_argument("--config", default=os.environ.get("INGESTION_CONFIG", "/config/sources.yaml"))
    sp = p.add_subparsers(dest="cmd", required=True)
    for nom in ("lancer", "boucle"):
        s = sp.add_parser(nom)
        s.add_argument("--sans-owui", action="store_true", help="extraire seulement (fichiers .md dans dossier_textes)")
        s.add_argument("--source", nargs="*", help="limiter à ces sources")
        s.add_argument("--forcer", action="store_true", help="tout retraiter même sans changement")
        if nom == "boucle":
            s.add_argument("--intervalle", type=int, default=120, help="secondes entre deux passages")
            s.add_argument("--port", type=int, default=8099, help="page d'état + bouton (0 = désactivé)")
    sp.add_parser("etat")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    etat = Etat()
    if a.cmd == "etat":
        print(f"{'source':<18}{'statut':<9}{'méthode':<16}{'docs':>5}{'caractères':>12}{'ms moy.':>9}")
        for r in etat.resume():
            print(f"{r[0]:<18} {r[1]:<8}{(r[2] or '-'):<16}{r[3]:>5}{(r[4] or 0):>12}{(r[5] or 0):>9}")
        return
    reveil = None
    if a.cmd == "boucle" and a.port:
        from .web import demarrer
        reveil = demarrer(a.port, cfg)
    while True:
        try:
            lancer(cfg, etat, a.sans_owui, a.source, a.forcer)
        except Exception:
            log.exception("passage en échec")
            if a.cmd == "lancer":
                raise
        if a.cmd == "lancer":
            return
        a.forcer = False
        try:
            from .web import depense, verifier_budget
            verifier_budget(cfg, depense(cfg))
        except Exception:
            log.warning("contrôle du budget impossible", exc_info=True)
        if reveil is not None:
            if reveil.wait(a.intervalle):
                log.info("Synchronisation demandée depuis la page d'état")
            reveil.clear()
        else:
            time.sleep(a.intervalle)


if __name__ == "__main__":
    main()
