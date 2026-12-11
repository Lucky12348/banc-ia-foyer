"""Client minimal de l'API Open WebUI : téléverser un fichier, l'ajouter à une base de connaissances, le retirer."""
from __future__ import annotations

import time

import requests


class OpenWebUI:
    def __init__(self, url: str, cle: str, timeout: int = 120):
        self.url, self.timeout = url.rstrip("/"), timeout
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {cle}", "Accept": "application/json"})

    def _ok(self, r: requests.Response) -> dict:
        if r.status_code >= 400:
            raise RuntimeError(f"Open WebUI {r.request.method} {r.url} → {r.status_code} : {r.text[:300]}")
        return r.json() if r.content else {}

    def base(self, knowledge_id: str) -> dict:
        return self._ok(self.s.get(f"{self.url}/api/v1/knowledge/{knowledge_id}", timeout=self.timeout))

    def televerser(self, nom: str, contenu: bytes) -> str:
        r = self.s.post(f"{self.url}/api/v1/files/", timeout=self.timeout,
                        files={"file": (nom, contenu, "text/markdown")})
        return self._ok(r)["id"]

    def attendre_traitement(self, file_id: str, delai_max: int = 600):
        """Les versions récentes traitent le fichier (découpage + vecteurs) en tâche de fond."""
        fin = time.time() + delai_max
        while time.time() < fin:
            r = self.s.get(f"{self.url}/api/v1/files/{file_id}/process/status", timeout=self.timeout)
            if r.status_code == 404:      # version sans suivi : traitement synchrone
                return
            statut = (self._ok(r) or {}).get("status")
            if statut == "completed":
                return
            if statut == "failed":
                raise RuntimeError(f"traitement du fichier {file_id} en échec : {r.text[:300]}")
            time.sleep(2)
        raise TimeoutError(f"traitement du fichier {file_id} trop long")

    def ajouter(self, knowledge_id: str, file_id: str):
        self._ok(self.s.post(f"{self.url}/api/v1/knowledge/{knowledge_id}/file/add", timeout=self.timeout,
                             json={"file_id": file_id}))

    def retirer(self, knowledge_id: str, file_id: str):
        try:
            self._ok(self.s.post(f"{self.url}/api/v1/knowledge/{knowledge_id}/file/remove",
                                 timeout=self.timeout, json={"file_id": file_id}))
        finally:
            self.s.delete(f"{self.url}/api/v1/files/{file_id}", timeout=self.timeout)
