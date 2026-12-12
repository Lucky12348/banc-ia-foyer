"""Extraction du texte de chaque type de fichier, avec OCR quand il n'y a pas de couche texte."""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import subprocess
import tempfile
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from html import unescape
from pathlib import Path

TEXTE_MIN_PAR_PAGE = 40  # en dessous, on considère la page comme scannée


@dataclass
class Resultat:
    texte: str
    methode: str          # ex. "pdftotext", "ocr", "pdftotext+ocr", "openpyxl"
    pages_ocr: int = 0
    pages: int = 0


class FormatNonGere(Exception):
    pass


def _cmd(args: list[str], timeout: int = 300) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=True, timeout=timeout).stdout


# Moteur OCR : "tesseract" (CPU, par défaut) ou "vision" (modèle vision via LiteLLM, voir llm.py).
# En mode vision, si le modèle ne répond pas (PC éteint…), on se replie sur Tesseract.
OCR = {"moteur": "tesseract", "fonction": None, "dernier": None}
log = logging.getLogger("ingestion")


def _tesseract(chemin: Path, langue: str) -> str:
    return _cmd(["tesseract", str(chemin), "stdout", "-l", langue, "--psm", "3"])


def ocr_image(chemin: Path, langue: str = "fra") -> str:
    if OCR["moteur"] == "vision" and OCR["fonction"]:
        try:
            texte = OCR["fonction"](chemin)
            if texte.strip():
                OCR["dernier"] = "vision"
                return texte
            log.warning("OCR vision : réponse vide pour %s, repli sur Tesseract", chemin.name)
        except Exception as e:  # modèle injoignable ou en erreur : repli
            log.warning("OCR vision indisponible (%s), repli sur Tesseract", str(e)[:120])
        # « tesseract-repli » : la vision a déjà été essayée sur ce document, on ne le relira pas à chaque passage
        OCR["dernier"] = "tesseract-repli"
        return _tesseract(chemin, langue)
    OCR["dernier"] = "tesseract"
    return _tesseract(chemin, langue)


def _table_md(lignes: list[list]) -> str:
    lignes = [[("" if c is None else str(c)).replace("|", "/").replace("\n", " ") for c in l] for l in lignes]
    lignes = [l for l in lignes if any(c.strip() for c in l)]
    if not lignes:
        return ""
    n = max(len(l) for l in lignes)
    lignes = [l + [""] * (n - len(l)) for l in lignes]
    out = ["| " + " | ".join(lignes[0]) + " |", "|" + "---|" * n]
    out += ["| " + " | ".join(l) + " |" for l in lignes[1:]]
    return "\n".join(out)


def extraire_pdf(chemin: Path, langue: str, dpi: int) -> Resultat:
    info = _cmd(["pdfinfo", str(chemin)])
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    n = int(m.group(1)) if m else 1
    morceaux, pages_ocr = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for p in range(1, n + 1):
            t = _cmd(["pdftotext", "-layout", "-f", str(p), "-l", str(p), str(chemin), "-"])
            if len(t.strip()) < TEXTE_MIN_PAR_PAGE:
                prefixe = Path(tmp) / f"p{p}"
                _cmd(["pdftoppm", "-r", str(dpi), "-f", str(p), "-l", str(p), "-png", "-singlefile", str(chemin), str(prefixe)])
                t = ocr_image(prefixe.with_suffix(".png"), langue)
                pages_ocr += 1
            morceaux.append(f"<!-- page {p} -->\n{t.strip()}")
    ocr = f"ocr-{OCR['dernier']}" if pages_ocr else ""
    methode = ocr if pages_ocr == n else (f"pdftotext+{ocr}" if pages_ocr else "pdftotext")
    return Resultat("\n\n".join(morceaux), methode, pages_ocr, n)


_REF = re.compile(r"\$?([A-Z]{1,3})\$?(\d+)")
_PLAGE = re.compile(r"\$?([A-Z]{1,3})\$?(\d+):\$?([A-Z]{1,3})\$?(\d+)")
_FONCTIONS = {"SUM": sum, "SOMME": sum, "MIN": min, "MAX": max,
              "AVERAGE": lambda v: sum(v) / len(v), "MOYENNE": lambda v: sum(v) / len(v)}


def _col(lettres: str) -> int:
    n = 0
    for c in lettres:
        n = n * 26 + ord(c) - 64
    return n


def evaluer_formule(formule: str, cellule, profondeur: int = 0):
    """Calcule les formules simples (+ - * /, SUM/SOMME, MIN, MAX, AVERAGE/MOYENNE, références à la même feuille).
    Renvoie None si la formule sort de ce cadre : on garde alors le texte de la formule."""
    if profondeur > 20:
        return None
    expr = formule.lstrip("=").upper().replace(";", ",")

    def nombre(ref_col, ref_lig):
        v = cellule(_col(ref_col), int(ref_lig))
        if isinstance(v, str) and v.startswith("="):
            v = evaluer_formule(v, cellule, profondeur + 1)
        return v if isinstance(v, (int, float)) else 0

    def plage(m):
        c1, l1, c2, l2 = _col(m.group(1)), int(m.group(2)), _col(m.group(3)), int(m.group(4))
        vals = [nombre_idx(c, l) for c in range(c1, c2 + 1) for l in range(l1, l2 + 1)]
        return "[" + ",".join(repr(v) for v in vals) + "]"

    def nombre_idx(c, l):
        v = cellule(c, l)
        if isinstance(v, str) and v.startswith("="):
            v = evaluer_formule(v, cellule, profondeur + 1)
        return v if isinstance(v, (int, float)) else 0

    expr = _PLAGE.sub(plage, expr)
    expr = _REF.sub(lambda m: repr(nombre(m.group(1), m.group(2))), expr)
    for nom in _FONCTIONS:
        expr = re.sub(rf"\b{nom}\(", f"_F_{nom}(", expr)
    if not re.fullmatch(r"[\d\s.+\-*/(),\[\]eE_A-Z]*", expr) or re.search(r"[A-Z]{2,}(?<!_F_)", re.sub(r"_F_[A-Z]+", "", expr)):
        return None
    try:
        res = eval(expr, {"__builtins__": {}}, {f"_F_{k}": (lambda f: lambda *a: f([x for v in a for x in (v if isinstance(v, list) else [v])]))(f)
                                                 for k, f in _FONCTIONS.items()})
        return round(res, 2) if isinstance(res, float) else res
    except Exception:
        return None


def extraire_xlsx(chemin: Path) -> Resultat:
    import openpyxl
    valeurs = openpyxl.load_workbook(chemin, data_only=True, read_only=True)
    formules = openpyxl.load_workbook(chemin, data_only=False, read_only=True)
    parties = []
    for nom in valeurs.sheetnames:
        lv = list(valeurs[nom].iter_rows(values_only=True))
        lf = list(formules[nom].iter_rows(values_only=True))

        def cellule(c, l, lf=lf):
            return lf[l - 1][c - 1] if 0 < l <= len(lf) and 0 < c <= len(lf[l - 1]) else None
        lignes = []
        for i, ligne in enumerate(lv):
            rangee = []
            for j, v in enumerate(ligne):
                f = lf[i][j] if i < len(lf) and j < len(lf[i]) else None
                if v is None and isinstance(f, str) and f.startswith("="):
                    # fichier jamais ouvert dans un tableur : pas de valeur en cache, on recalcule si possible
                    calc = evaluer_formule(f, cellule)
                    rangee.append(f"{calc} [{f}]" if calc is not None else f"{f} (formule non calculée)")
                elif isinstance(f, str) and f.startswith("="):
                    rangee.append(f"{v} [{f}]")
                else:
                    rangee.append(v)
            lignes.append(rangee)
        parties.append(f"## Feuille « {nom} »\n\n{_table_md(lignes)}")
    return Resultat("\n\n".join(parties), "openpyxl")


def _lire_texte(chemin: Path) -> str:
    brut = chemin.read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return brut.decode(enc)
        except UnicodeDecodeError:
            continue
    return brut.decode("utf-8", "replace")


def extraire_csv(chemin: Path) -> Resultat:
    texte = _lire_texte(chemin)
    try:
        dialecte = csv.Sniffer().sniff(texte[:4096], delimiters=";,\t|")
    except csv.Error:
        dialecte = csv.excel
        dialecte.delimiter = ";"
    lignes = list(csv.reader(io.StringIO(texte), dialecte))
    return Resultat(_table_md(lignes), f"csv({dialecte.delimiter!r})")


def extraire_docx(chemin: Path) -> Resultat:
    from docx import Document
    doc = Document(chemin)
    parties = []
    corps = doc.element.body
    paragraphes = {p._p: p for p in doc.paragraphs}
    tables = {t._tbl: t for t in doc.tables}
    for el in corps.iterchildren():  # garde l'ordre réel paragraphes / tableaux
        if el in paragraphes:
            p = paragraphes[el]
            if not p.text.strip():
                continue
            style = (p.style.name or "").lower() if p.style is not None else ""
            m = re.search(r"(heading|titre)\s*(\d)", style)
            parties.append(("#" * int(m.group(2)) + " " if m else "") + p.text.strip())
        elif el in tables:
            parties.append(_table_md([[c.text for c in r.cells] for r in tables[el].rows]))
    return Resultat("\n\n".join(parties), "python-docx")


def _html_vers_texte(html: str) -> str:
    html = re.sub(r"(?is)<(script|style).*?</\1>", "", html)
    html = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", html)
    return unescape(re.sub(r"<[^>]+>", "", html))


def extraire_eml(chemin: Path) -> Resultat:
    msg = BytesParser(policy=policy.default).parse(chemin.open("rb"))
    entetes = [f"- {lib} : {msg[h]}" for lib, h in
               (("De", "From"), ("À", "To"), ("Cc", "Cc"), ("Date", "Date"), ("Objet", "Subject")) if msg[h]]
    corps = msg.get_body(preferencelist=("plain", "html"))
    texte = ""
    if corps is not None:
        texte = corps.get_content()
        if corps.get_content_type() == "text/html":
            texte = _html_vers_texte(texte)
    pj = [p.get_filename() for p in msg.iter_attachments() if p.get_filename()]
    if pj:
        texte += "\n\nPièces jointes : " + ", ".join(pj)
    return Resultat("\n".join(entetes) + "\n\n" + texte.strip(), "email")


def extraire(chemin: Path, langue: str = "fra", dpi: int = 300) -> Resultat:
    ext = chemin.suffix.lower()
    if ext == ".pdf":
        return extraire_pdf(chemin, langue, dpi)
    if ext in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"):
        texte = ocr_image(chemin, langue).strip()
        return Resultat(texte, f"ocr-{OCR['dernier']}", 1, 1)
    if ext in (".xlsx", ".xlsm"):
        return extraire_xlsx(chemin)
    if ext == ".csv":
        return extraire_csv(chemin)
    if ext == ".docx":
        return extraire_docx(chemin)
    if ext == ".eml":
        return extraire_eml(chemin)
    if ext == ".json":
        return Resultat(json.dumps(json.loads(_lire_texte(chemin)), ensure_ascii=False, indent=1), "json")
    if ext in (".txt", ".md", ".log"):
        return Resultat(_lire_texte(chemin), "texte")
    raise FormatNonGere(ext)
