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
from .llm import Passerelle, modele_en_ligne
from .openwebui import OpenWebUI

log = logging.getLogger("ingestion")
IGNORER_DEFAUT = ["desktop.ini", "Thumbs.db", "*.ico", "~$*", ".*", "MANIFESTE.json", "*.tmp", "*.part"]


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def interdit(partie: str) -> bool:
    """Tout dossier ou fichier dont le nom commence par « Confidentiel » n'est JAMAIS lu, quelle que soit la config."""
    import unicodedata
    n = unicodedata.normalize("NFKD", partie).encode("ascii", "ignore").decode().lower().strip(" _-.")
    return n.startswith("confidentiel")


def fichiers(racine: Path, ignorer: list[str]):
    def erreur(e):  # dossier illisible : on s'arrête, sinon ses fichiers passeraient pour « supprimés »
        raise e

    for dossier, sous_dossiers, noms in os.walk(racine, onerror=erreur):
        sous_dossiers[:] = sorted(d for d in sous_dossiers if not interdit(d))   # on n'y descend même pas
        for n in sorted(noms):
            p = Path(dossier) / n
            rel = p.relative_to(racine)
            if interdit(n) or any(fnmatch.fnmatch(part, m) for part in rel.parts for m in ignorer):
                continue
            if p.is_file():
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
    for cle, lib in (("affaire", "Affaire"), ("categorie", "Catégorie"), ("date_document", "Date du document"), ("emetteur", "Émetteur"),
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


def publier_sommaires(etat: Etat, owui, kid: str | None, nom: str, sortie: Path, docs: list[dict] | None = None,
                      titre: str | None = None, sous_cle: str = "", dossier: Path | None = None):
    """Écrit les fiches « Sommaire » de la source (ou d'une affaire) et les remplace dans la base si elles ont changé."""
    docs = list(etat.documents(nom).values()) if docs is None else docs
    for typ, md in sommaire.fiches(titre or nom, docs).items():
        cle = f"{nom}:{sous_cle + ':' if sous_cle else ''}{typ}"
        empreinte = hashlib.sha256(md.encode()).hexdigest()
        ancien = etat.sommaire(cle)
        if ancien.get("empreinte") == empreinte and (ancien.get("owui_file_id") or not owui):
            continue
        fichier = f"_{sommaire.NOMS[typ]}.md"
        rep_ = dossier or (sortie / nom)
        rep_.mkdir(parents=True, exist_ok=True)
        (rep_ / fichier).write_text(md, encoding="utf-8")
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
        log.info("[%s] SOMMAIRE  %s mis à jour%s", nom, sommaire.NOMS[typ], f" ({sous_cle})" if sous_cle else "")


def base_affaire(etat: Etat, owui, src: dict, affaire: str) -> str | None:
    """Base Open WebUI de l'affaire, créée au premier document (« tri virtuel » : rien ne bouge sur le NAS)."""
    connues = etat.affaires(src["nom"])
    if connues.get(affaire):
        return connues[affaire]
    kid = None
    if owui:
        kid = owui.creer_base(src.get("prefixe_base", "AO – ") + affaire,
                              f"Créée automatiquement par le pipeline : documents de l'affaire « {affaire} ».",
                              src.get("groupe_id"))
        log.info("[%s] AFFAIRE   nouvelle base « %s »", src["nom"], affaire)
    etat.enregistrer_affaire(src["nom"], affaire, kid)
    return kid


def reaffecter(cfg: dict, etat: Etat, nom: str):
    """Repasse le rattachement aux affaires de tous les documents d'une source (après un changement de modèle) :
    déplace les fichiers entre bases Open WebUI et supprime les bases d'affaires devenues vides."""
    src = next(s for s in cfg["sources"] if s["nom"] == nom)
    cls_cfg = cfg.get("classement", {})
    modele = src.get("modele_affectation") or src.get("modele_classement") or cls_cfg.get("modele")
    if src.get("niveau") == "local" and modele_en_ligne(modele):
        raise SystemExit(f"refusé : {nom} est « IA locale uniquement » et {modele} est un modèle en ligne")
    passerelle = Passerelle(cfg["litellm"]["url"], os.environ.get(cfg["litellm"]["cle_env"], ""))
    owui = OpenWebUI(cfg["openwebui"]["url"], os.environ.get(cfg["openwebui"]["cle_env"], ""))
    sortie = Path(cfg.get("dossier_textes", "/data/textes"))
    docs = sorted(etat.documents(nom).values(), key=lambda d: d["chemin"])
    for doc in docs:
        if doc["statut"] not in ("indexe", "extrait"):
            continue
        rel = doc["chemin"].split(":", 1)[1]
        md = sortie / nom / (rel + ".md")
        texte = md.read_text(encoding="utf-8").split("\n---\n", 1)[-1] if md.exists() else ""
        effectifs = {}
        for d in etat.documents(nom).values():
            effectifs[d.get("affaire")] = effectifs.get(d.get("affaire"), 0) + 1
        # une affaire qui ne contient que ce document n'est pas proposée : on lui laisse la chance d'en rejoindre une autre
        connues = [a for a in etat.affaires(nom) if a not in ("Divers", "__base__")
                   and not (a == doc.get("affaire") and effectifs.get(a, 0) <= 1)]
        try:
            nouvelle = passerelle.affecter(modele, rel, doc, texte, connues)
        except Exception as e:
            log.warning("[%s] réaffectation impossible pour %s : %s", nom, rel, e)
            continue
        if nouvelle == doc.get("affaire"):
            continue
        cible = base_affaire(etat, owui, src, nouvelle)
        if doc.get("owui_file_id"):
            owui.ajouter(cible, doc["owui_file_id"])
            ancienne = etat.affaires(nom).get(doc.get("affaire"))
            if ancienne:
                owui.detacher(ancienne, doc["owui_file_id"])
        log.info("[%s] DÉPLACÉ   %s : « %s » → « %s »", nom, rel, doc.get("affaire"), nouvelle)
        etat.enregistrer({**doc, "affaire": nouvelle})
    restants = {d.get("affaire") for d in etat.documents(nom).values()}
    for affaire, kid in etat.affaires(nom).items():
        if affaire not in restants and affaire != "__base__":
            if kid:
                owui.supprimer_base(kid)
            etat.supprimer_affaire(nom, affaire)
            log.info("[%s] AFFAIRE   « %s » vide : base supprimée", nom, affaire)
    for cle in [c for c in etat.sommaires_de(nom)]:
        etat.oublier_sommaire(cle)     # les sommaires seront régénérés au prochain passage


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
        if any(interdit(part) for part in racine.parts):
            log.error("[%s] refusé : le chemin contient un dossier Confidentiel (%s)", nom, racine)
            stats["erreurs"] += 1
            continue
        local = src.get("niveau") == "local"
        par_affaire = bool(src.get("affaires"))
        modele_cls = src.get("modele_classement") or cls_cfg.get("modele")
        modele_aff = src.get("modele_affectation") or modele_cls
        if local and (modele_en_ligne(modele_cls) or (par_affaire and modele_en_ligne(modele_aff))):
            log.error("[%s] refusé : dossier « IA locale uniquement » mais modèle de classement en ligne (%s)",
                      nom, modele_cls)
            stats["erreurs"] += 1
            continue
        if not kid and not par_affaire and src.get("nom_base"):
            # base créée automatiquement au premier passage, mémorisée dans la table affaires sous « __base__ »
            kid = etat.affaires(nom).get("__base__")
            if not kid and owui:
                kid = owui.creer_base(src["nom_base"], src.get("description", "Créée automatiquement par le pipeline."),
                                      src.get("groupe_id"))
                etat.enregistrer_affaire(nom, "__base__", kid)
                log.info("[%s] nouvelle base « %s »", nom, src["nom_base"])
        if owui and kid:
            log.info("[%s] base de connaissances « %s »", nom, owui.base(kid).get("name"))
        connus, vus = etat.documents(nom), set()
        try:
            liste = list(fichiers(racine, ignorer))
        except OSError as e:
            log.error("[%s] dossier illisible, passage ignoré (rien n'est retiré) : %s", nom, e)
            stats["erreurs"] += 1
            continue
        if not liste and len(connus) > 0:
            log.warning("[%s] le dossier paraît vide alors que %d document(s) sont connus : rien n'est retiré par "
                        "prudence (supprimer les documents à la main si c'est voulu)", nom, len(connus))
            continue
        for chemin, rel in liste:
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
                        meta = passerelle.classer(modele_cls, rel, res.texte)
                        doc.update(categorie=meta.get("categorie"), date_document=meta.get("date_document"),
                                   emetteur=meta.get("emetteur"), resume=meta.get("resume"),
                                   mots_cles=json.dumps(meta.get("mots_cles") or [], ensure_ascii=False),
                                   concerne=meta.get("concerne"), remplace=meta.get("remplace"),
                                   echeances=json.dumps(meta.get("echeances") or [], ensure_ascii=False),
                                   modele_classement=modele_cls)
                    except Exception as e:  # le classement est un bonus : on indexe quand même
                        log.warning("[%s] classement impossible pour %s : %s", nom, rel, e)
                cible_kid = kid
                if par_affaire:
                    affaire = "Divers"
                    if cls_cfg.get("actif") and meta:
                        try:
                            affaire = passerelle.affecter(modele_aff, rel, meta, res.texte,
                                                          [a for a in etat.affaires(nom) if a != "Divers"])
                        except Exception as e:
                            log.warning("[%s] affectation impossible pour %s : %s", nom, rel, e)
                    doc["affaire"] = affaire
                    meta = {**meta, "affaire": affaire}
                    cible_kid = base_affaire(etat, owui, src, affaire)
                md = document_markdown(rel, nom, res, meta)
                cible = sortie / nom / (rel + ".md")
                cible.parent.mkdir(parents=True, exist_ok=True)
                cible.write_text(md, encoding="utf-8")
                if owui and cible_kid:
                    if ancien and ancien.get("owui_file_id"):
                        ancien_kid = etat.affaires(nom).get(ancien.get("affaire")) if par_affaire else kid
                        try:
                            owui.retirer(ancien_kid or cible_kid, ancien["owui_file_id"])
                        except Exception as e:
                            log.warning("[%s] ancienne version non retirée : %s", nom, e)
                    fid = owui.televerser(rel.replace("/", " - ") + ".md", md.encode())
                    owui.attendre_traitement(fid)
                    owui.ajouter(cible_kid, fid)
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
                        owui.retirer((etat.affaires(nom).get(ancien.get("affaire")) if par_affaire else kid),
                                     ancien["owui_file_id"])
                    except Exception as e:
                        log.warning("[%s] retrait impossible de %s : %s", nom, cle, e)
                etat.supprimer(cle)
                stats["supprimes"] += 1
                log.info("[%s] SUPPRIMÉ %s", nom, cle)
        if cls_cfg.get("actif"):
            completer_classement(etat, passerelle, modele_cls, nom, sortie)
        if cfg.get("sommaire", {}).get("actif", True):
            try:
                if par_affaire:
                    tous = list(etat.documents(nom).values())
                    for affaire, akid in etat.affaires(nom).items():
                        docs = [d for d in tous if d.get("affaire") == affaire]
                        if docs:
                            publier_sommaires(etat, owui, akid, nom, sortie, docs, f"{nom} / {affaire}", affaire,
                                              sortie / nom / "_affaires" / affaire.replace("/", "-"))
                else:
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
    r = sp.add_parser("reaffecter", help="refaire le rattachement aux affaires d'une source")
    r.add_argument("source")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    etat = Etat()
    if a.cmd == "reaffecter":
        reaffecter(cfg, etat, a.source)
        return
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
