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

    def creer_base(self, nom: str, description: str, groupe_id: str | None = None) -> str:
        """Crée une base de connaissances, lisible par un groupe Open WebUI si groupe_id est donné.
        Les versions récentes prennent `access_grants`, les plus anciennes `access_control` : on essaie les deux."""
        corps = {"name": nom, "description": description}
        essais = [corps]
        if groupe_id:
            essais = [{**corps, "access_grants": [{"principal_type": "group", "principal_id": groupe_id,
                                                   "permission": "read"}]},
                      {**corps, "access_control": {"read": {"group_ids": [groupe_id], "user_ids": []},
                                                   "write": {"group_ids": [], "user_ids": []}}}]
        derniere = None
        for c in essais:
            r = self.s.post(f"{self.url}/api/v1/knowledge/create", timeout=self.timeout, json=c)
            if r.status_code < 400:
                return r.json()["id"]
            derniere = r
        return self._ok(derniere)["id"]

    def detacher(self, knowledge_id: str, file_id: str):
        """Retire un fichier d'une base sans le supprimer (il reste dans une autre base)."""
        self._ok(self.s.post(f"{self.url}/api/v1/knowledge/{knowledge_id}/file/remove", timeout=self.timeout,
                             params={"delete_file": "false"}, json={"file_id": file_id}))

    def supprimer_base(self, knowledge_id: str):
        self._ok(self.s.delete(f"{self.url}/api/v1/knowledge/{knowledge_id}/delete", timeout=self.timeout))
