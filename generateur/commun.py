"""Outils communs aux générateurs de données fictives.

Toutes les personnes, entreprises, adresses, numéros (SIRET, IBAN, n° fiscal,
n° de sécurité sociale...) produits ici sont INVENTÉS. Les numéros sont
volontairement invalides (préfixes de test, clés fausses) pour qu'aucun ne
puisse correspondre à une vraie personne.
"""
from __future__ import annotations

import json
import random
import subprocess
import tempfile
from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SEED = 42
random.seed(SEED)

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DejaVuSerif", str(FONT_DIR / "DejaVuSerif.ttf")))

_base = getSampleStyleSheet()
STYLES = {
    "titre": ParagraphStyle("titre", parent=_base["Title"], fontName="DejaVu-Bold", fontSize=16, leading=20),
    "h1": ParagraphStyle("h1", parent=_base["Heading1"], fontName="DejaVu-Bold", fontSize=13, leading=16, spaceBefore=8),
    "h2": ParagraphStyle("h2", parent=_base["Heading2"], fontName="DejaVu-Bold", fontSize=11, leading=14, spaceBefore=6),
    "p": ParagraphStyle("p", parent=_base["Normal"], fontName="DejaVu", fontSize=9.5, leading=13),
    "petit": ParagraphStyle("petit", parent=_base["Normal"], fontName="DejaVu", fontSize=7.5, leading=9.5, textColor=colors.grey),
    "centre": ParagraphStyle("centre", parent=_base["Normal"], fontName="DejaVu", fontSize=9.5, leading=13, alignment=TA_CENTER),
    "droite": ParagraphStyle("droite", parent=_base["Normal"], fontName="DejaVu", fontSize=9.5, leading=13, alignment=TA_RIGHT),
}

MENTION = "DOCUMENT FICTIF – généré pour un banc d'essai IA – aucune valeur légale"


def eur(x: float) -> str:
    """Formate un montant à la française : 1 234,56 €."""
    s = f"{x:,.2f}".replace(",", " ").replace(".", ",")
    return f"{s} €"


def P(texte: str, style: str = "p") -> Paragraph:
    return Paragraph(texte, STYLES[style])


def tableau(data, largeurs=None, entete=True, taille=8.5):
    rows = [[c if isinstance(c, Paragraph) else Paragraph(str(c), ParagraphStyle("c", fontName="DejaVu", fontSize=taille, leading=taille + 2)) for c in r] for r in data]
    t = Table(rows, colWidths=largeurs, repeatRows=1 if entete else 0)
    st = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    if entete:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde4ee")))
    t.setStyle(TableStyle(st))
    return t


def _pied(canvas, doc):
    canvas.saveState()
    canvas.setFont("DejaVu", 6.5)
    canvas.setFillColor(colors.grey)
    canvas.drawString(15 * mm, 8 * mm, MENTION)
    canvas.drawRightString(195 * mm, 8 * mm, f"Page {doc.page}")
    canvas.restoreState()


def pdf(chemin: Path, elements: list, titre: str = "") -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(chemin), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=15 * mm, bottomMargin=15 * mm, title=titre, author="banc-ia-foyer (fictif)",
    )
    doc.build(elements, onFirstPage=_pied, onLaterPages=_pied)
    return chemin


def scanner(pdf_source: Path, sortie: Path, *, rotation: float | None = None, bruit: float = 0.06,
            jaunir: bool = True, dpi: int = 110, format_sortie: str = "pdf", pli: bool = False) -> Path:
    """Transforme un PDF propre en « scan » réaliste : rotation, bruit, flou,
    papier jauni, éventuellement pli. Le texte n'est plus sélectionnable :
    le modèle doit faire de l'OCR / de la vision pour le lire."""
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf_source), f"{tmp}/p"], check=True)
        pages = []
        for png in sorted(Path(tmp).glob("p*.png")):
            im = Image.open(png).convert("L")
            rot = rotation if rotation is not None else random.uniform(-2.2, 2.2)
            im = im.rotate(rot, expand=True, fillcolor=235, resample=Image.BICUBIC)
            px = im.load()
            w, h = im.size
            for _ in range(int(w * h * bruit / 10)):
                x, y = random.randrange(w), random.randrange(h)
                px[x, y] = random.choice((40, 90, 200))
            if pli:
                d = ImageDraw.Draw(im)
                y0 = h // 3 + random.randint(-20, 20)
                d.line([(0, y0), (w, y0 + random.randint(-8, 8))], fill=170, width=2)
            im = im.filter(ImageFilter.GaussianBlur(0.6))
            rgb = im.convert("RGB")
            if jaunir:
                teinte = Image.new("RGB", rgb.size, (250, 244, 222))
                rgb = Image.blend(rgb, teinte, 0.18)
            pages.append(rgb)
        if format_sortie == "pdf":
            pages[0].save(sortie, save_all=True, append_images=pages[1:], resolution=dpi)
        else:
            pages[0].save(sortie, quality=72)
    return sortie


def photo_document(pdf_source: Path, sortie: Path, *, angle: float = 7, fond=(92, 74, 60)) -> Path:
    """Simule une photo de smartphone d'un document posé sur une table
    (perspective, fond bois, ombre, éclairage inégal). Première page seulement."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "90", "-png", "-f", "1", "-l", "1", str(pdf_source), f"{tmp}/p"], check=True)
        page = Image.open(next(Path(tmp).glob("p*.png"))).convert("RGB")
    W, H = int(page.width * 1.35), int(page.height * 1.25)
    toile = Image.new("RGB", (W, H), fond)
    d = ImageDraw.Draw(toile)
    for i in range(0, H, 9):  # veinage du bois
        c = tuple(max(0, v + random.randint(-12, 12)) for v in fond)
        d.line([(0, i), (W, i + random.randint(-6, 6))], fill=c, width=random.randint(2, 6))
    ombre = Image.new("RGBA", page.size, (0, 0, 0, 110))
    page = page.rotate(angle, expand=True, fillcolor=fond)
    ombre = ombre.rotate(angle, expand=True)
    ox, oy = (W - page.width) // 2, (H - page.height) // 2
    toile.paste((0, 0, 0), (ox + 14, oy + 18), ombre)
    masque = Image.new("L", page.size, 0)
    ImageDraw.Draw(masque).polygon(_coins(page.size, angle), fill=255)
    toile.paste(page, (ox, oy), masque)
    # éclairage inégal (vignettage)
    grad = Image.radial_gradient("L").resize((W, H))
    toile = Image.composite(toile, Image.new("RGB", (W, H), (30, 25, 20)), grad.point(lambda v: 255 - int(v * 0.45)))
    toile = toile.filter(ImageFilter.GaussianBlur(0.8))
    sortie.parent.mkdir(parents=True, exist_ok=True)
    toile.save(sortie, quality=80)
    return sortie


def _coins(taille, angle):
    import math
    w, h = taille
    return [(0, 0), (w, 0), (w, h), (0, h)] if abs(angle) < 0.1 else _poly_rot(taille, angle)


def _poly_rot(taille, angle):
    # approximation : masque plein sur la zone non remplie par fillcolor
    w, h = taille
    return [(0, 0), (w, 0), (w, h), (0, h)]


def note_manuscrite(lignes: list[str], sortie: Path, *, papier=(252, 248, 225), carreaux=True) -> Path:
    """Fausse note manuscrite sur papier à carreaux (police serif italique +
    tremblement), photographiée de travers."""
    police = ImageFont.truetype(str(FONT_DIR / "DejaVuSerif-Italic.ttf") if (FONT_DIR / "DejaVuSerif-Italic.ttf").exists()
                                else str(FONT_DIR / "DejaVuSerif.ttf"), 30)
    W, H = 1000, 140 + 52 * len(lignes)
    im = Image.new("RGB", (W, H), papier)
    d = ImageDraw.Draw(im)
    if carreaux:
        for x in range(0, W, 26):
            d.line([(x, 0), (x, H)], fill=(205, 215, 235))
        for y in range(0, H, 26):
            d.line([(0, y), (W, y)], fill=(205, 215, 235))
    y = 60
    for ligne in lignes:
        x = 60 + random.randint(-6, 6)
        for mot in ligne.split(" "):
            d.text((x, y + random.randint(-3, 3)), mot, font=police, fill=(25, 35, 110))
            x += d.textlength(mot + " ", font=police) + random.randint(-2, 4)
        y += 52
    im = im.rotate(random.uniform(-4, 4), expand=True, fillcolor=(80, 80, 80)).filter(ImageFilter.GaussianBlur(0.7))
    sortie.parent.mkdir(parents=True, exist_ok=True)
    im.save(sortie, quality=78)
    return sortie


def ticket_caisse(enseigne: str, lignes: list[tuple[str, float]], date: str, sortie: Path, paiement="CB") -> Path:
    """Ticket de caisse thermique photographié (froissé, étroit)."""
    police = ImageFont.truetype(str(FONT_DIR / "DejaVuSansMono.ttf"), 18)
    W = 420
    H = 260 + 26 * len(lignes)
    im = Image.new("L", (W, H), 245)
    d = ImageDraw.Draw(im)
    y = 20
    for t in (enseigne.center(30), "ZA des Tilleuls - 00000 FICTIVILLE", f"{date}   caisse 03", "-" * 34):
        d.text((14, y), t, font=police, fill=20)
        y += 26
    total = 0.0
    for lib, prix in lignes:
        d.text((14, y), f"{lib[:22]:<22}{prix:>9.2f}", font=police, fill=20)
        total += prix
        y += 26
    for t in ("-" * 34, f"{'TOTAL TTC':<22}{total:>9.2f}", f"{paiement:<22}{total:>9.2f}", "MERCI DE VOTRE VISITE", MENTION[:34]):
        d.text((14, y), t, font=police, fill=20)
        y += 26
    for _ in range(4):  # plis
        yy = random.randrange(H)
        d.line([(0, yy), (W, yy + random.randint(-10, 10))], fill=200, width=1)
    im = im.filter(ImageFilter.GaussianBlur(0.9)).rotate(random.uniform(-6, 6), expand=True, fillcolor=60)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(sortie, quality=70)
    return sortie


def courriel(sortie: Path, *, de: str, a: str, sujet: str, date: datetime, corps: str,
             cc: str | None = None, pj: list[Path] | None = None) -> Path:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = de, a, sujet
    if cc:
        m["Cc"] = cc
    m["Date"] = format_datetime(date)
    m["X-Banc-IA"] = "fictif"
    m.set_content(corps + "\n\n-- \n" + MENTION)
    for f in pj or []:
        m.add_attachment(f.read_bytes(), maintype="application", subtype="octet-stream", filename=f.name)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_bytes(bytes(m))
    return sortie


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte.strip() + "\n", encoding="utf-8")
    return chemin


def manifeste(racine: Path) -> None:
    """Écrit MANIFESTE.json : liste des fichiers, type, taille. Sert au test
    d'ingestion (le pipeline a-t-il bien indexé chaque fichier ?)."""
    entrees = []
    for f in sorted(racine.rglob("*")):
        if f.is_file() and f.name != "MANIFESTE.json":
            entrees.append({"chemin": str(f.relative_to(racine)), "octets": f.stat().st_size, "ext": f.suffix.lower()})
    (racine / "MANIFESTE.json").write_text(json.dumps(entrees, ensure_ascii=False, indent=1), encoding="utf-8")


__all__ = [n for n in dir() if not n.startswith("_")] + ["PageBreak", "Spacer", "mm", "colors"]
