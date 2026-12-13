"""Page d'état du pipeline : derniers passages, documents par dossier, erreurs, dépense IA, bouton « Synchroniser »."""
from __future__ import annotations

import html
import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

log = logging.getLogger("ingestion")
_alerte_envoyee: dict[str, bool] = {}


def depense(cfg: dict) -> dict | None:
    """Dépense de la période en cours, lue dans LiteLLM (budget global du proxy)."""
    llm = cfg.get("litellm") or {}
    racine = (llm.get("url") or "").removesuffix("/").removesuffix("/v1")
    if not racine:
        return None
    try:
        r = requests.get(f"{racine}/user/info", params={"user_id": "litellm-proxy-budget"}, timeout=5,
                         headers={"Authorization": f"Bearer {os.environ.get(llm.get('cle_env', ''), '')}"})
        r.raise_for_status()
        info = r.json().get("user_info") or {}
        budget = (cfg.get("alertes") or {}).get("budget_usd")
        return {"depense_usd": round(float(info.get("spend") or 0), 2), "budget_usd": budget,
                "remise_a_zero": info.get("budget_reset_at")}
    except Exception as e:
        log.debug("dépense LiteLLM illisible : %s", e)
        return None


def verifier_budget(cfg: dict, d: dict | None):
    """Alerte ntfy une seule fois par période quand la dépense dépasse le seuil."""
    al = cfg.get("alertes") or {}
    if not d or not d.get("budget_usd") or not al.get("ntfy_url"):
        return
    ratio = d["depense_usd"] / d["budget_usd"]
    periode = str(d.get("remise_a_zero"))
    if ratio >= al.get("seuil", 0.8) and not _alerte_envoyee.get(periode):
        jeton = os.environ.get(al.get("ntfy_jeton_env", ""), "")
        try:
            requests.post(al["ntfy_url"], timeout=10,
                          data=f"Dépense IA : {d['depense_usd']} $ sur {d['budget_usd']} $ ({ratio:.0%}).".encode(),
                          headers={"Title": "Budget IA bientôt atteint", "Tags": "money_with_wings",
                                   **({"Authorization": f"Bearer {jeton}"} if jeton else {})})
            _alerte_envoyee[periode] = True
        except Exception as e:
            log.warning("alerte ntfy impossible : %s", e)


def instantane(etat, cfg: dict) -> dict:
    d = depense(cfg)
    verifier_budget(cfg, d)
    return {"comptes": etat.comptes(), "executions": etat.executions(10), "erreurs": etat.erreurs(20), "depense": d}


def page(data: dict) -> str:
    e = html.escape
    lignes = "".join(f"<tr><td>{e(c['source'])}</td><td>{e(c['statut'])}</td><td>{c['documents']}</td></tr>"
                     for c in data["comptes"])
    execs = "".join(f"<tr><td>{e(str(x['debut'])[:19].replace('T', ' '))}</td><td>{x['vus']}</td><td>{x['nouveaux']}</td>"
                    f"<td>{x['modifies']}</td><td>{x['supprimes']}</td><td>{x['erreurs']}</td><td>{x['duree_s']} s</td></tr>"
                    for x in data["executions"])
    errs = "".join(f"<li><b>{e(x['chemin'])}</b> : {e(x['erreur'] or '')}</li>" for x in data["erreurs"]) or "<li>aucune</li>"
    d = data["depense"]
    dep = (f"{d['depense_usd']} $" + (f" sur {d['budget_usd']} $" if d.get("budget_usd") else "")) if d else "indisponible"
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Pipeline IA</title><meta http-equiv="refresh" content="30">
<style>body{{font:15px system-ui;margin:2rem auto;max-width:56rem;padding:0 1rem;color:#222}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}}td,th{{border-bottom:1px solid #ddd;padding:.35rem;text-align:left}}
button{{font-size:1rem;padding:.6rem 1.2rem;border-radius:.5rem;border:0;background:#2563eb;color:#fff;cursor:pointer}}</style></head>
<body><h1>Pipeline IA du foyer</h1>
<form method="post" action="synchroniser"><button>Synchroniser maintenant</button></form>
<p>Dépense IA de la période : <b>{dep}</b></p>
<h2>Documents</h2><table><tr><th>Dossier</th><th>Statut</th><th>Documents</th></tr>{lignes}</table>
<h2>Derniers passages</h2><table><tr><th>Début (UTC)</th><th>Vus</th><th>Nouveaux</th><th>Modifiés</th><th>Supprimés</th><th>Erreurs</th><th>Durée</th></tr>{execs}</table>
<h2>Erreurs</h2><ul>{errs}</ul></body></html>"""


MAX_TEXTE = 200_000   # caractères renvoyés au plus par /api/texte (≈ 60 000 jetons)


def sources_api(cfg: dict) -> dict[str, dict]:
    """Sources ouvertes à l'outil « sous-agents » : opt-in explicite (api: true) et jamais « IA locale uniquement »."""
    return {s["nom"]: s for s in cfg.get("sources", []) if s.get("api") and s.get("niveau") != "local"}


def api_affaires(etat, cfg: dict) -> list[dict]:
    out = []
    for nom, src in sources_api(cfg).items():
        docs = [d for d in etat.documents(nom).values() if d["statut"] in ("indexe", "extrait")]
        if src.get("affaires"):
            for affaire in sorted({d.get("affaire") or "Divers" for d in docs} - {"__base__"}):
                ds = [d for d in docs if (d.get("affaire") or "Divers") == affaire]
                out.append({"source": nom, "affaire": affaire, "documents": len(ds),
                            "derniere_maj": max(str(d.get("maj_le") or "") for d in ds)})
        else:
            out.append({"source": nom, "affaire": None, "documents": len(docs)})
    return out


def api_texte(etat, cfg: dict, source: str, affaire: str | None) -> str | None:
    """Texte intégral d'une affaire (ou d'une source entière) : sommaires d'abord, puis chaque document."""
    src = sources_api(cfg).get(source)
    if not src:
        return None
    from pathlib import Path
    from . import sommaire
    racine = Path(cfg.get("dossier_textes", "/data/textes")) / source
    docs = [d for d in etat.documents(source).values() if d["statut"] in ("indexe", "extrait")]
    if src.get("affaires") and affaire:
        docs = [d for d in docs if (d.get("affaire") or "Divers") == affaire]
        if not docs:
            return None
    titre = f"{source} / {affaire}" if affaire else source
    morceaux = [f"# Dossier « {titre} » : {len(docs)} document(s)", ""]
    morceaux += list(sommaire.fiches(titre, docs).values())
    for d in sorted(docs, key=lambda d: d["chemin"]):
        rel = d["chemin"].split(":", 1)[1]
        f = racine / (rel + ".md")
        if f.exists():
            morceaux.append(f"\n\n=== DOCUMENT : {rel} ===\n" + f.read_text(encoding="utf-8"))
    texte = "\n".join(morceaux)
    if len(texte) > MAX_TEXTE:
        texte = texte[:MAX_TEXTE] + "\n\n[… texte tronqué : dossier trop long, demander une affaire plus précise]"
    return texte


def demarrer(port: int, cfg: dict) -> threading.Event:
    from .etat import Etat
    etat = Etat()                # connexion à part : la boucle garde la sienne
    reveil = threading.Event()
    verrou = threading.Lock()

    class Gestionnaire(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _envoyer(self, code: int, corps: str, type_: str):
            b = corps.encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{type_}; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path.startswith("/api/"):
                return self._api()
            with verrou:
                data = instantane(etat, cfg)
            if self.path.startswith("/etat.json"):
                self._envoyer(200, json.dumps(data, ensure_ascii=False, default=str), "application/json")
            elif self.path in ("/", "/index.html"):
                self._envoyer(200, page(data), "text/html")
            else:
                self._envoyer(404, "introuvable", "text/plain")

        def _api(self):
            from urllib.parse import parse_qs, urlparse
            jeton = os.environ.get("PIPELINE_API_TOKEN", "")
            if not jeton or self.headers.get("Authorization", "") != f"Bearer {jeton}":
                return self._envoyer(401 if jeton else 404, "accès refusé", "text/plain")
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            with verrou:
                if u.path == "/api/affaires":
                    return self._envoyer(200, json.dumps(api_affaires(etat, cfg), ensure_ascii=False), "application/json")
                if u.path == "/api/texte":
                    t = api_texte(etat, cfg, q.get("source", ""), q.get("affaire"))
                    if t is None:
                        return self._envoyer(404, "source ou affaire inconnue", "text/plain")
                    return self._envoyer(200, t, "text/markdown")
            self._envoyer(404, "introuvable", "text/plain")

        def do_POST(self):
            if self.path.rstrip("/").endswith("synchroniser"):
                reveil.set()
                self.send_response(303)
                self.send_header("Location", "./")
                self.end_headers()
            else:
                self._envoyer(404, "introuvable", "text/plain")

    serveur = ThreadingHTTPServer(("0.0.0.0", port), Gestionnaire)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    log.info("Page d'état sur le port %d", port)
    return reveil
