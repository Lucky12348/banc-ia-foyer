"""État du pipeline : un registre des documents et un journal des exécutions.
Postgres en production (DATABASE_URL=postgresql://…), SQLite pour les essais locaux et la CI."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS documents (
        chemin TEXT PRIMARY KEY, source TEXT NOT NULL, sha256 TEXT NOT NULL, octets BIGINT, extension TEXT,
        methode TEXT, pages INTEGER, pages_ocr INTEGER, nb_caracteres INTEGER, duree_extraction_ms INTEGER,
        categorie TEXT, date_document TEXT, emetteur TEXT, resume TEXT, mots_cles TEXT, modele_classement TEXT,
        owui_file_id TEXT, statut TEXT NOT NULL, erreur TEXT, maj_le TEXT NOT NULL, mtime REAL,
        concerne TEXT, echeances TEXT, remplace TEXT, affaire TEXT)""",
    """CREATE TABLE IF NOT EXISTS executions (
        debut TEXT PRIMARY KEY, fin TEXT, vus INTEGER, nouveaux INTEGER, modifies INTEGER, supprimes INTEGER,
        erreurs INTEGER, duree_s REAL)""",
    """CREATE TABLE IF NOT EXISTS sommaires (
        cle TEXT PRIMARY KEY, owui_file_id TEXT, empreinte TEXT, maj_le TEXT)""",
    """CREATE TABLE IF NOT EXISTS affaires (
        source TEXT NOT NULL, nom TEXT NOT NULL, knowledge_id TEXT, cree_le TEXT, PRIMARY KEY (source, nom))""",
]
COLONNES = ["chemin", "source", "sha256", "octets", "extension", "methode", "pages", "pages_ocr", "nb_caracteres",
            "duree_extraction_ms", "categorie", "date_document", "emetteur", "resume", "mots_cles",
            "modele_classement", "owui_file_id", "statut", "erreur", "maj_le", "mtime", "concerne", "echeances", "remplace", "affaire"]


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Etat:
    def __init__(self, url: str | None = None):
        url = url or os.environ.get("DATABASE_URL", "sqlite:///data/etat.sqlite")
        self.pg = url.startswith("postgres")
        if self.pg:
            import psycopg
            self.cx = psycopg.connect(url, autocommit=True)
        else:
            chemin = url.removeprefix("sqlite:///")
            os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
            self.cx = sqlite3.connect(chemin, isolation_level=None, check_same_thread=False)
        for q in SCHEMA:
            self._x(q)
        # migrations : colonnes ajoutées en v0.2 (mtime), v0.3 (concerne, echeances, remplace), v0.4 (affaire)
        for col, typ in (("mtime", "REAL"), ("concerne", "TEXT"), ("echeances", "TEXT"), ("remplace", "TEXT"),
                         ("affaire", "TEXT")):
            if self.pg:
                self._x(f"ALTER TABLE documents ADD COLUMN IF NOT EXISTS {col} {typ}")
            else:
                try:
                    self._x(f"ALTER TABLE documents ADD COLUMN {col} {typ}")
                except sqlite3.OperationalError:
                    pass  # déjà présente

    def _x(self, q: str, params=()):
        if self.pg:
            q = q.replace("?", "%s")
        cur = self.cx.cursor()
        cur.execute(q, params)
        return cur

    def documents(self, source: str) -> dict[str, dict]:
        cur = self._x(f"SELECT {', '.join(COLONNES)} FROM documents WHERE source = ?", (source,))
        return {r[0]: dict(zip(COLONNES, r)) for r in cur.fetchall()}

    def enregistrer(self, doc: dict):
        doc = {**{c: None for c in COLONNES}, **doc, "maj_le": maintenant()}
        maj = ", ".join(f"{c} = excluded.{c}" for c in COLONNES[1:])
        self._x(f"INSERT INTO documents ({', '.join(COLONNES)}) VALUES ({', '.join('?' * len(COLONNES))}) "
                f"ON CONFLICT (chemin) DO UPDATE SET {maj}", [doc[c] for c in COLONNES])

    def supprimer(self, chemin: str):
        self._x("DELETE FROM documents WHERE chemin = ?", (chemin,))

    def journaliser(self, stats: dict):
        self._x("INSERT INTO executions (debut, fin, vus, nouveaux, modifies, supprimes, erreurs, duree_s) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [stats[k] for k in ("debut", "fin", "vus", "nouveaux", "modifies", "supprimes", "erreurs", "duree_s")])

    def resume(self) -> list[tuple]:
        return self._x("SELECT source, statut, methode, COUNT(*), SUM(nb_caracteres), "
                       "ROUND(AVG(duree_extraction_ms)) FROM documents GROUP BY source, statut, methode "
                       "ORDER BY source, statut, methode").fetchall()

    def executions(self, n: int = 10) -> list[dict]:
        cles = ["debut", "fin", "vus", "nouveaux", "modifies", "supprimes", "erreurs", "duree_s"]
        cur = self._x(f"SELECT {', '.join(cles)} FROM executions ORDER BY debut DESC LIMIT {int(n)}")
        return [dict(zip(cles, r)) for r in cur.fetchall()]

    def comptes(self) -> list[dict]:
        cur = self._x("SELECT source, statut, COUNT(*) FROM documents GROUP BY source, statut ORDER BY source, statut")
        return [{"source": r[0], "statut": r[1], "documents": r[2]} for r in cur.fetchall()]

    def erreurs(self, n: int = 20) -> list[dict]:
        cur = self._x(f"SELECT chemin, erreur, maj_le FROM documents WHERE statut = 'erreur' ORDER BY maj_le DESC LIMIT {int(n)}")
        return [{"chemin": r[0], "erreur": r[1], "maj_le": r[2]} for r in cur.fetchall()]

    def sommaire(self, cle: str) -> dict:
        r = self._x("SELECT owui_file_id, empreinte FROM sommaires WHERE cle = ?", (cle,)).fetchone()
        return {"owui_file_id": r[0], "empreinte": r[1]} if r else {}

    def enregistrer_sommaire(self, cle: str, owui_file_id: str | None, empreinte: str):
        self._x("INSERT INTO sommaires (cle, owui_file_id, empreinte, maj_le) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (cle) DO UPDATE SET owui_file_id = excluded.owui_file_id, "
                "empreinte = excluded.empreinte, maj_le = excluded.maj_le", (cle, owui_file_id, empreinte, maintenant()))

    def affaires(self, source: str) -> dict[str, str | None]:
        cur = self._x("SELECT nom, knowledge_id FROM affaires WHERE source = ? ORDER BY nom", (source,))
        return {r[0]: r[1] for r in cur.fetchall()}

    def enregistrer_affaire(self, source: str, nom: str, knowledge_id: str | None):
        self._x("INSERT INTO affaires (source, nom, knowledge_id, cree_le) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (source, nom) DO UPDATE SET knowledge_id = excluded.knowledge_id",
                (source, nom, knowledge_id, maintenant()))

    def supprimer_affaire(self, source: str, nom: str):
        self._x("DELETE FROM affaires WHERE source = ? AND nom = ?", (source, nom))

    def sommaires_de(self, source: str) -> list[str]:
        return [r[0] for r in self._x("SELECT cle FROM sommaires WHERE cle LIKE ?", (source + ":%",)).fetchall()]

    def oublier_sommaire(self, cle: str):
        self._x("UPDATE sommaires SET empreinte = NULL WHERE cle = ?", (cle,))   # régénéré et remplacé au prochain passage
