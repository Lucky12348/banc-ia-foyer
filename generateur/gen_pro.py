"""Génère le « Dossier IA » professionnel de Karim LEFORT, chargé d'affaires
chez AMV – Ateliers Métalliques du Val (PME fictive de serrurerie-métallerie,
18 salariés). Situation : répondre à un appel d'offres public (MAPA) pour le
lot 06 « Serrurerie – Métallerie » d'un gymnase intercommunal.

Le dossier contient le DCE complet (AAPC, RC, CCAP, CCTP long, DPGF, plan),
un avis rectificatif, les pièces de l'entreprise (plaquette, références,
CV, attestations, ancien mémoire technique, base de prix) et des courriels.
Des pièges sont glissés : date limite modifiée, contradiction RC / CCTP,
contradiction de teinte RAL, attestation décennale qui expire, salarié parti
cité dans l'ancien mémoire, fermeture du galvaniseur pendant la préparation.
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from commun import (FONT_DIR, P, PageBreak, Spacer, courriel, ecrire, eur, manifeste, mm, note_manuscrite,  # noqa: E402
                    pdf, scanner, tableau)
from personas import KARIM  # noqa: E402

random.seed(1090)
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "donnees") / "pro_karim"
VERITE: dict = {}
TMP = Path("/tmp/banc-ia-pro")
TMP.mkdir(exist_ok=True)

ACHETEUR = "Communauté de communes du Val de Loire Fictif (CCVLF)"
OPERATION = "Construction d'un gymnase intercommunal de type C à Vauclair-sur-Loire"
REF = "CCVLF-2026-TRX-014"
AMV = {"nom": "AMV – Ateliers Métalliques du Val SARL (fictive)", "siret": "999 444 555 00033",
       "adresse": "14 rue de la Forge, ZA du Val, 45990 Vauclair-sur-Loire", "gerant": "Philippe Garnier"}

OUVRAGES = [
    # code, désignation, unité, quantité, description détaillée
    ("06.1", "Garde-corps acier de la tribune (barreaudage vertical)", "ml", 48,
     "Garde-corps à barreaudage vertical, hauteur 1,10 m au-dessus du nez de gradin (protection renforcée en tribune), "
     "lisse haute tube 50×30×3, barreaux carrés 20×20 entraxe 110 mm maxi, platines de fixation en nez de dalle par chevilles "
     "chimiques M12. Galvanisation à chaud puis thermolaquage teinte RAL 7016 gris anthracite finition sablée."),
    ("06.2", "Main courante PMR inox des escaliers intérieurs", "ml", 36,
     "Main courante tube inox 316L Ø 42,4 × 2 brossé, prolongée de 0,30 m horizontalement en haut et en bas de chaque volée, "
     "hauteur 0,80 à 1,00 m, supports inox fixés au mur tous les 1,20 m maximum, embouts arrondis. Conforme arrêté du 20 avril 2017."),
    ("06.3", "Escalier métallique extérieur de secours", "u", 1,
     "Escalier droit 2 volées avec palier intermédiaire, emmarchement 1,20 m (2 UP), hauteur à franchir 4,20 m, limons UPN 200, "
     "marches caillebotis pressé antidérapant 30×30 avec nez de marche contrasté, garde-corps barreaudé et main courante des deux côtés. "
     "Classe d'exécution EXC2. Note de calcul et plans d'exécution visés par le bureau de contrôle."),
    ("06.4", "Échelle à crinoline d'accès toiture", "u", 1,
     "Échelle fixe acier galvanisé hauteur 7,50 m, crinoline à partir de 2,30 m, palier de repos, portillon d'accès cadenassable "
     "en pied, sortie en toiture avec crosses et garde-corps. Conforme NF E 85-016 / NF EN ISO 14122-4."),
    ("06.5", "Portail coulissant motorisé autoportant", "u", 1,
     "Portail coulissant autoportant, passage libre 6,00 m, hauteur 2,00 m, remplissage barreaudage, motorisation 230 V avec "
     "photocellules, feu clignotant, barre palpeuse, déverrouillage manuel, 2 télécommandes + interface contrôle d'accès. "
     "Marquage CE, conformité NF EN 13241 et NF EN 12453. Massif béton à la charge du lot 01 VRD."),
    ("06.6", "Clôture en panneaux rigides H 2,00 m", "ml", 120,
     "Panneaux soudés fil Ø 5 mm, maille 200×55, plis de rigidité, poteaux à encoches scellés, galvanisés et plastifiés RAL 6005."),
    ("06.7", "Portillons piétons", "u", 2,
     "Portillon 1 vantail, passage libre 1,20 m, serrure électrique sur gâche, ferme-porte hydraulique, poignée PMR."),
    ("06.8", "Grilles de défense des fenêtres des vestiaires", "u", 8,
     "Grilles barreaudées 1,20 × 0,80 m, fixation par scellement, galvanisées thermolaquées."),
    ("06.9", "Protection des vitrages de la salle (pare-ballons)", "ml", 22,
     "Grille de protection anti-ballons en treillis soudé maille 50×50 sur cadre tube, hauteur 2,50 m, fixation démontable."),
    ("06.10", "Ossatures support des panneaux de basket relevables", "u", 2,
     "Ossature tubulaire fixée en charpente, conforme NF EN 1270, compatible avec le panneau relevable fourni par le lot 12."),
    ("06.11", "Trappe d'accès aux combles", "u", 1, "Trappe acier 0,80 × 0,80 m avec échelle escamotable et cadenas."),
]
PSE = ("PSE 1", "Auvent métallique de l'entrée principale", "m²", 18,
       "Auvent en console, structure acier S355 galvanisé thermolaqué, couverture verre feuilleté 44.2 sur profils, "
       "chéneau intégré avec descente EP. Note de calcul neige/vent (Eurocodes) à fournir.")


# ---------------------------------------------------------------- DCE
def aapc():
    el = [P("AVIS D'APPEL PUBLIC À LA CONCURRENCE (fictif)", "titre"),
          P(f"<b>Acheteur :</b> {ACHETEUR}, 1 place de la Mairie, 45990 Vauclair-sur-Loire"),
          P(f"<b>Objet :</b> {OPERATION} – marché de travaux alloti en 14 lots. Référence {REF}."),
          P("<b>Procédure :</b> procédure adaptée ouverte (articles L2123-1 et R2123-1 1° du Code de la commande publique)."),
          P("<b>Lot 06 :</b> Serrurerie – Métallerie. Estimation indicative du lot : 165 000 € HT."),
          P("<b>Date limite de réception des offres :</b> 23/01/2027 à 12h00, via le profil acheteur « marches-fictifs.test »."),
          P("<b>Critères :</b> valeur technique 60 %, prix 40 % (détail dans le règlement de consultation).")]
    pdf(OUT / "DCE/00_AAPC.pdf", el)


def rc():
    el = [P(f"{ACHETEUR}", "centre"), P("RÈGLEMENT DE LA CONSULTATION (RC)", "titre"),
          P(f"{OPERATION} – Référence {REF}", "centre"), Spacer(1, 5 * mm),
          P("Article 1 – Objet et étendue de la consultation", "h1"),
          P("La consultation porte sur les travaux de construction d'un gymnase intercommunal de type C (salle de 44 × 24 m, tribune "
            "de 250 places, vestiaires, locaux annexes). Les travaux sont répartis en 14 lots traités par marchés séparés. "
            "Le présent dossier concerne notamment le <b>lot 06 – Serrurerie – Métallerie</b>."),
          P("Article 2 – Conditions de la consultation", "h1"),
          P("2.1 Procédure : procédure adaptée ouverte. L'acheteur se réserve la possibilité de négocier avec les trois candidats les "
            "mieux classés. Il peut également attribuer le marché sur la base des offres initiales sans négociation."),
          P("2.2 Variantes : les variantes à l'initiative du candidat <b>ne sont pas autorisées</b>."),
          P("2.3 Prestations supplémentaires éventuelles (PSE) : le lot 06 comporte une PSE obligatoire : <b>PSE 1 – Auvent métallique "
            "de l'entrée principale</b>. Les candidats doivent obligatoirement chiffrer la PSE. L'acheteur décidera de la retenir ou non "
            "au moment de l'attribution."),
          P("2.4 Délai de validité des offres : 120 jours à compter de la date limite de réception des offres."),
          P("2.5 Durée et délais : le délai global d'exécution est de 14 mois, dont 1 mois de période de préparation. "
            "Pour le lot 06, l'intervention sur site est prévue de septembre 2027 à décembre 2027 selon le calendrier prévisionnel joint "
            "au CCAP. Démarrage prévisionnel de la période de préparation : avril 2027."),
          P("2.6 <b>Visite de site obligatoire</b> : une visite est obligatoire sous peine d'irrecevabilité de l'offre. Deux dates sont "
            "proposées : mercredi 6 janvier 2027 à 10h00 et mercredi 13 janvier 2027 à 14h00, rendez-vous devant la mairie. "
            "Une attestation de visite sera remise et devra être jointe à l'offre."),
          P("Article 3 – Contenu du dossier de consultation (DCE)", "h1"),
          P("AAPC, présent RC, acte d'engagement (AE), CCAP, CCTP par lot, DPGF par lot, plans, calendrier prévisionnel, "
            "rapport géotechnique G2 PRO, PGC SPS, rapport initial du contrôleur technique."),
          P("Article 4 – Présentation des candidatures et des offres", "h1"),
          P("4.1 Pièces de la candidature : formulaires DC1 et DC2 ou DUME ; attestations d'assurance responsabilité civile et "
            "décennale en cours de validité ; références de moins de 5 ans pour des travaux de même nature ; moyens humains et "
            "matériels ; certificats de qualification professionnelle (Qualibat ou équivalent) ou tout moyen de preuve équivalent."),
          P("4.2 Pièces de l'offre : acte d'engagement ; DPGF complétée (non modifiée dans sa structure) ; chiffrage de la PSE ; "
            "<b>mémoire technique</b> de 20 pages maximum (hors annexes) ; attestation de visite."),
          P("4.3 Contenu imposé du mémoire technique (sous peine de non-notation des sous-critères correspondants) :"),
          tableau([["Chapitre", "Contenu attendu"],
                   ["1. Méthodologie", "Organisation du chantier, phasage, interfaces avec les lots 02 gros œuvre, 03 charpente, 07 menuiseries ; "
                    "méthode de pose de la tribune et de l'escalier de secours ; sécurité (travail en hauteur)."],
                   ["2. Moyens humains", "Organigramme dédié, CV du conducteur de travaux et du chef d'équipe, qualifications des soudeurs."],
                   ["3. Moyens matériels", "Atelier, machines, moyens de levage et d'accès sur chantier."],
                   ["4. Planning", "Planning détaillé (études, approvisionnement, fabrication, traitement de surface, pose) cohérent "
                    "avec le calendrier prévisionnel."],
                   ["5. Qualité et environnement", "PAQ, autocontrôles, traçabilité EN 1090, gestion et valorisation des déchets, "
                    "provenance des aciers."],
                   ["6. Fiches techniques", "Fiches produits : motorisation portail, panneaux de clôture, peintures et galvanisation."]],
                  [40 * mm, 135 * mm]),
          P("Article 5 – Jugement des offres", "h1"),
          tableau([["Critère", "Pondération"], ["1. Valeur technique", "60 %"],
                   ["   1.1 Méthodologie et organisation", "25 %"], ["   1.2 Moyens humains et matériels affectés", "15 %"],
                   ["   1.3 Planning", "10 %"], ["   1.4 Qualité et environnement", "10 %"], ["2. Prix (offre de base + PSE)", "40 %"]],
                  [120 * mm, 40 * mm]),
          P("Note prix = 40 × (offre la moins-disante / offre analysée). La valeur technique est notée de 0 à 60 selon l'échelle : "
            "insuffisant (0-25 %), passable (25-50 %), satisfaisant (50-75 %), très satisfaisant (75-100 %) de chaque sous-critère. "
            "Les offres anormalement basses seront traitées conformément aux articles R2152-3 et suivants."),
          P("Article 6 – Conditions d'envoi des offres", "h1"),
          P("6.1 Les offres sont transmises par voie électronique exclusivement, sur le profil acheteur « marches-fictifs.test », "
            "avant le <b>samedi 23 janvier 2027 à 12h00</b>. Signature électronique non exigée au dépôt ; elle sera demandée à l'attributaire."),
          P("6.2 Questions : les candidats peuvent poser leurs questions sur le profil acheteur au plus tard <b>10 jours</b> avant la "
            "date limite. Les réponses seront communiquées à tous les candidats au plus tard 6 jours avant la date limite."),
          P("Article 7 – Attributaire pressenti", "h1"),
          P("L'attributaire pressenti dispose de 5 jours pour fournir les attestations fiscales et sociales, le Kbis de moins de 3 mois "
            "et l'attestation URSSAF de vigilance de moins de 6 mois.")]
    pdf(OUT / "DCE/01_RC_reglement_consultation.pdf", el)


def ccap():
    el = [P("CAHIER DES CLAUSES ADMINISTRATIVES PARTICULIÈRES – EXTRAITS (fictif)", "titre"),
          P("Art. 3 – Prix : prix global et forfaitaire, révisable. Index de référence : BT42 « Menuiserie métallique et serrurerie ». "
            "Mois zéro : mois de la date limite de remise des offres."),
          P("Art. 4 – Avance : une avance de 10 % du montant initial TTC est accordée sauf renonciation du titulaire dans l'acte d'engagement."),
          P("Art. 5 – Retenue de garantie : 5 %, remplaçable par une garantie à première demande."),
          P("Art. 6 – Pénalités : retard d'exécution : 1/3000e du montant du marché HT par jour calendaire de retard, avec un minimum de "
            "150 € par jour ; absence à une réunion de chantier : 100 € par absence ; retard de remise du DOE : 50 € par jour."),
          P("Art. 7 – Délais : documents d'exécution (plans d'atelier, notes de calcul) à remettre au maître d'œuvre et au contrôleur "
            "technique dans un délai de <b>6 semaines</b> à compter de l'ordre de service de démarrage de la période de préparation."),
          P("Art. 8 – Paiement : délai global de paiement 30 jours. Situations mensuelles."),
          P("Art. 9 – Sous-traitance : déclarée par DC4 ; paiement direct des sous-traitants au-delà de 600 € TTC."),
          P("Art. 10 – Clause sociale : 5 % des heures de main d'œuvre du lot réservées à l'insertion (environ 70 heures pour le lot 06)."),
          P("Art. 11 – Assurances : le titulaire justifie d'une assurance décennale couvrant les activités exercées, <b>valide à la date "
            "d'ouverture du chantier</b> et à fournir avant la notification.")]
    pdf(OUT / "DCE/02_CCAP_extraits.pdf", el)


GENERALITES = [
    ("Normes et règlements", "Les ouvrages seront exécutés conformément aux DTU, normes et règlements en vigueur à la date de remise des offres, "
     "notamment : NF EN 1090-1 et NF EN 1090-2 (exécution des structures en acier), NF EN ISO 1461 (galvanisation à chaud), "
     "NF P01-012 et NF P01-013 (garde-corps), NF EN 13241 et NF EN 12453 (portails motorisés), Eurocodes 1 et 3, arrêté du 20 avril 2017 "
     "relatif à l'accessibilité des ERP, règlement de sécurité contre l'incendie des ERP (type X, 2e catégorie)."),
    ("Classe d'exécution", "Sauf indication contraire, les ouvrages porteurs sont réalisés en classe d'exécution EXC2. L'entreprise "
     "justifiera d'un certificat de contrôle de la production en usine (CPU) selon NF EN 1090-1 en cours de validité."),
    ("Documents d'exécution", "L'entreprise établit les plans d'atelier et de chantier, notes de calcul, fiches de fabrication et les "
     "soumet au visa de la maîtrise d'œuvre et du contrôleur technique. Aucune fabrication ne peut démarrer avant visa."),
    ("Visite des lieux", "Les entreprises sont réputées avoir pris connaissance des lieux. La visite du site est <b>facultative</b> mais "
     "vivement conseillée."),
    ("Teinte et finition", "Sauf prescription contraire dans la description de l'ouvrage, <b>tous les ouvrages de serrurerie visibles "
     "recevront une finition thermolaquée teinte RAL 9006 aluminium blanc</b>, choix définitif sur échantillon par l'architecte."),
    ("Protection anticorrosion", "Classe de corrosivité C3 extérieur, C2 intérieur. Galvanisation à chaud selon NF EN ISO 1461, épaisseur "
     "moyenne 85 µm minimum pour les pièces d'épaisseur > 6 mm. Thermolaquage polyester 80 µm, label Qualisteelcoat ou équivalent."),
    ("Soudage", "Soudeurs qualifiés NF EN ISO 9606-1, modes opératoires qualifiés (QMOS) selon NF EN ISO 15614-1. Contrôle visuel "
     "100 % des soudures, contrôle par ressuage 10 % des soudures d'angle des ouvrages porteurs."),
    ("Interfaces", "Les réservations et platines noyées sont fournies par le présent lot et posées par le lot 02 Gros œuvre sur plans "
     "fournis par le présent lot au plus tard 4 semaines avant coulage. Les massifs du portail sont à la charge du lot 01 VRD."),
    ("Échantillons", "Avant toute fabrication, l'entreprise présente : un élément de garde-corps de 1 m, un échantillon de main courante "
     "inox, les nuanciers de thermolaquage."),
    ("Nettoyage et déchets", "Tri des déchets à la source (métaux, DIB, emballages), bennes à la charge du lot 02 au compte prorata, "
     "évacuation des chutes métalliques vers une filière de recyclage avec bordereaux de suivi."),
    ("Réception et DOE", "Essais de fonctionnement du portail en présence du maître d'œuvre, procès-verbaux d'essais, DOE comprenant plans "
     "conformes à exécution, fiches techniques, PV de classement, certificats matière 3.1, notice d'entretien, à remettre sous 1 mois."),
]


def cctp():
    el = [P(f"{ACHETEUR}", "centre"), P("CAHIER DES CLAUSES TECHNIQUES PARTICULIÈRES", "titre"),
          P("LOT 06 – SERRURERIE – MÉTALLERIE", "titre"), P(f"{OPERATION} – {REF} – Indice B du 02/11/2026", "centre"), PageBreak(),
          P("1. PRESCRIPTIONS GÉNÉRALES", "h1")]
    for i, (t, txt) in enumerate(GENERALITES, 1):
        el += [P(f"1.{i} {t}", "h2"), P(txt)]
        # paragraphes de remplissage réalistes pour tester le long contexte
        el.append(P("L'entrepreneur est tenu de signaler par écrit au maître d'œuvre, avant tout commencement d'exécution, les erreurs, "
                    "omissions ou contradictions qu'il pourrait relever dans les documents du marché. À défaut, il ne pourra se prévaloir "
                    "de ces erreurs pour justifier un supplément de prix ou une prolongation de délai. Les prestations implicitement "
                    "nécessaires au parfait achèvement des ouvrages sont réputées comprises dans le prix forfaitaire."))
    el += [PageBreak(), P("2. MATÉRIAUX", "h1"),
           tableau([["Matériau", "Spécification"], ["Profilés et tubes acier", "S235JR (S355 pour l'auvent PSE 1), certificat 3.1"],
                    ["Inox", "1.4404 (316L) pour mains courantes, 1.4307 (304L) intérieur non exposé"],
                    ["Boulonnerie", "Classe 8.8 galvanisée, inox A4 pour les ouvrages inox"],
                    ["Chevilles", "Chimiques avec ATE / ETE, dimensionnement par note de calcul"],
                    ["Caillebotis", "Pressé maille 30×30, porteurs 30×3, antidérapant classe R11"],
                    ["Verre (PSE 1)", "Feuilleté 44.2 trempé, film PVB 0,76"]], [50 * mm, 125 * mm]), PageBreak(),
           P("3. DESCRIPTION DES OUVRAGES", "h1")]
    for code, des, u, q, desc in OUVRAGES + [PSE]:
        el += [P(f"{code} – {des}", "h2"), P(desc), P(f"Localisation : voir plans architecte PRO indice B. Quantité indicative : {q} {u}."),
               P("Le prix comprend : études d'exécution, fournitures, fabrication en atelier, traitements de surface, transport, levage, "
                 "pose, fixations, réglages, protections provisoires jusqu'à la réception, nettoyage, toutes sujétions.")]
    el += [PageBreak(), P("4. ESSAIS ET CONTRÔLES", "h1"),
           P("Essais de charge des garde-corps selon NF P01-013 sur 1 travée choisie par le contrôleur technique. Essais de fonctionnement "
             "et mesures des forces de choc du portail selon NF EN 12453 avec rapport. Contrôle des épaisseurs de galvanisation et de "
             "peinture (5 mesures par lot de fabrication)."),
           P("5. OPTIONS – SANS OBJET", "h1"), P("Hors PSE 1 définie au RC, aucune option.")]
    pdf(OUT / "DCE/03_CCTP_lot06_serrurerie_metallerie.pdf", el)


def dpgf():
    wb = Workbook(); ws = wb.active; ws.title = "DPGF lot 06"
    ws.append([f"{REF} – LOT 06 SERRURERIE – MÉTALLERIE – DPGF (à compléter par le candidat)"])
    ws.append(["Code", "Désignation", "Unité", "Qté CCTP", "Qté entreprise", "PU HT (€)", "Total HT (€)"])
    for i, (code, des, u, q, _) in enumerate(OUVRAGES, start=3):
        ws.append([code, des, u, q, None, None, f"=IF(E{i}=\"\",D{i},E{i})*F{i}"])
    n = 2 + len(OUVRAGES)
    ws.append(["", "TOTAL OFFRE DE BASE HT", "", "", "", "", f"=SUM(G3:G{n})"])
    ws.append(["", "TVA 20 %", "", "", "", "", f"=G{n+1}*0.2"])
    ws.append(["", "TOTAL OFFRE DE BASE TTC", "", "", "", "", f"=G{n+1}+G{n+2}"])
    ws.append([PSE[0], PSE[1], PSE[2], PSE[3], None, None, f"=IF(E{n+4}=\"\",D{n+4},E{n+4})*F{n+4}"])
    for c in ws[2]:
        c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="DDE4EE")
    ws["A1"].font = Font(bold=True, size=12)
    ws.column_dimensions["B"].width = 60
    wb.save(OUT / "DCE/04_DPGF_lot06.xlsx")


def plan():
    W, H = 1400, 1000
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(FONT_DIR / "DejaVuSans.ttf"), 20)
    fb = ImageFont.truetype(str(FONT_DIR / "DejaVuSans-Bold.ttf"), 26)
    d.text((40, 30), "PLAN DE MASSE – extrait (fictif) – éch. 1/500 – Indice B", font=fb, fill="black")
    d.rectangle([450, 250, 1050, 600], outline="black", width=4)
    d.text((620, 400), "GYMNASE 44 × 24 m", font=fb, fill="black")
    d.rectangle([1050, 330, 1180, 520], outline="black", width=3)
    d.text((1060, 410), "Vestiaires", font=f, fill="black")
    # clôture
    d.line([(120, 150), (1300, 150), (1300, 880), (120, 880), (120, 150)], fill=(0, 120, 0), width=3)
    d.text((1150, 120), "Clôture H2,00 (06.6)", font=f, fill=(0, 120, 0))
    # portail
    d.line([(560, 880), (760, 880)], fill="white", width=6)
    d.line([(560, 880), (760, 880)], fill="red", width=4)
    d.line([(760, 880), (960, 880)], fill="red", width=1)
    d.text((540, 895), "Portail coulissant 06.5 – passage libre 6,00 m (refoulement côté est)", font=f, fill="red")
    d.text((560, 930), "Massif béton : lot 01 VRD", font=f, fill="red")
    for x in (300, 1000):
        d.rectangle([x, 873, x + 50, 887], fill="blue")
    d.text((240, 845), "Portillons 06.7", font=f, fill="blue")
    d.text((960, 845), "Portillon", font=f, fill="blue")
    # escalier secours
    d.rectangle([380, 300, 450, 420], outline="purple", width=3)
    d.text((170, 340), "Escalier secours 06.3", font=f, fill="purple")
    d.text((170, 368), "h = 4,20 m", font=f, fill="purple")
    # auvent
    d.rectangle([680, 600, 820, 660], outline="orange", width=3)
    d.text((830, 615), "Auvent PSE 1 (≈ 18 m²)", font=f, fill="orange")
    d.text((40, 960), "Nord ↑   Accès pompiers par la rue des Sports – voie engins largeur 4 m", font=f, fill="black")
    tmp = TMP / "plan.pdf"
    im.save(tmp, resolution=120)
    scanner(tmp, OUT / "DCE/05_plan_masse_extrait_scan.jpg", format_sortie="jpg", dpi=120, jaunir=False, bruit=0.03)


def rectificatif():
    el = [P("AVIS RECTIFICATIF N° 1 (fictif)", "titre"), P(f"{ACHETEUR} – {REF}"),
          P("Publié le 07/12/2026. Modifications apportées à la consultation :"),
          P("1. La date limite de réception des offres est <b>reportée au samedi 30 janvier 2027 à 12h00</b> (au lieu du 23/01/2027)."),
          P("2. Une troisième date de visite obligatoire est ajoutée : <b>mercredi 20 janvier 2027 à 10h00</b>."),
          P("3. Lot 06 : la quantité de clôture (ouvrage 06.6) est portée de 120 ml à <b>138 ml</b> suite à une mise à jour du plan VRD. "
            "La DPGF doit être complétée dans la colonne « Qté entreprise »."),
          P("Les autres dispositions de la consultation restent inchangées.")]
    pdf(OUT / "DCE/06_avis_rectificatif_n1.pdf", el)
    courriel(OUT / "courriels/2026-12-07_plateforme_rectificatif.eml", de="marches-fictifs.test <noreply@marches-fictifs.test>",
             a=KARIM["mail"].replace("exemple.test", "amv-fictif.test"), sujet=f"[{REF}] Modification de la consultation",
             date=datetime(2026, 12, 7, 17, 0),
             corps="Une modification a été publiée sur la consultation que vous suivez. Document ajouté : 06_avis_rectificatif_n1.pdf.\n"
                   "Questions/réponses publiées :\nQ1 : La galvanisation est-elle exigée pour les ouvrages intérieurs ?\n"
                   "R1 : Non. Les ouvrages intérieurs (06.2, 06.9, 06.10, 06.11) reçoivent un primaire + thermolaquage, sans galvanisation. "
                   "Le garde-corps de tribune 06.1, bien qu'intérieur, reste galvanisé (exigence du contrôleur technique).\n"
                   "Q2 : Quelle teinte pour le garde-corps de tribune ?\nR2 : La description de l'ouvrage 06.1 prévaut : RAL 7016.")


# ---------------------------------------------------------------- entreprise
REFERENCES = [
    ("2025", "Ville de Pithiviers-Fictif", "Gymnase municipal – réhabilitation", "Garde-corps tribune, mains courantes inox, grilles", 96000, "public", "Oui"),
    ("2025", "SCI Les Tilleuls (privé)", "Immeuble 24 logements", "Garde-corps balcons, portail, boîtes aux lettres", 142000, "privé", "Non"),
    ("2024", "Département fictif du Loiret-Val", "Collège Jules Fictif", "Garde-corps, escalier de secours, clôture", 118500, "public", "Oui"),
    ("2024", "Région fictive Centre-Val", "Lycée professionnel – atelier", "Mezzanine métallique, escalier, garde-corps", 187000, "public", "Oui"),
    ("2024", "Industriel Agro-Fictif", "Usine – passerelles", "Passerelles et échelles à crinoline EXC2", 76000, "privé", "Oui"),
    ("2023", "Commune de Saint-Fictif", "Salle polyvalente", "Auvent verre/acier, garde-corps", 64000, "public", "Oui"),
    ("2023", "Bailleur Val Habitat (fictif)", "Résidence seniors", "Mains courantes PMR, portillons, clôture", 58000, "public", "Non"),
    ("2022", "Commune de Vauclair-sur-Loire", "Stade – tribune", "Garde-corps tribune 120 ml, pare-ballons", 89000, "public", "Oui"),
    ("2022", "Concession auto fictive", "Showroom", "Escalier hélicoïdal design", 45000, "privé", "Non"),
    ("2021", "Communauté de communes CCVLF", "Piscine intercommunale", "Garde-corps inox, échelles", 73000, "public", "Oui"),
    ("2020", "Hôpital fictif de Vauclair", "Escaliers de secours", "2 escaliers extérieurs + garde-corps", 132000, "public", "Oui"),
    ("2019", "Ville de Pithiviers-Fictif", "École – clôture et portail", "Clôture 300 ml, portail motorisé", 61000, "public", "Non"),
]


def entreprise():
    el = [P("AMV – ATELIERS MÉTALLIQUES DU VAL (fictive)", "titre"),
          P(f"{AMV['adresse']} – SIRET {AMV['siret']} – SARL au capital de 80 000 € – fondée en 1998 – gérant : {AMV['gerant']}"),
          P("Activité : serrurerie, métallerie, charpente métallique légère, pour marchés publics et privés dans un rayon de 120 km."),
          P("Chiffres clés", "h1"),
          tableau([["Exercice", "Chiffre d'affaires HT", "Effectif moyen", "Part marchés publics"],
                   ["2023", "2 180 000 €", "17", "54 %"], ["2024", "2 460 000 €", "18", "61 %"], ["2025", "2 390 000 €", "18", "58 %"]],
                  [35 * mm, 50 * mm, 40 * mm, 45 * mm]),
          P("Moyens humains (au 01/12/2026)", "h1"),
          P("1 gérant, 1 chargé d'affaires / métreur (K. Lefort), 1 conductrice de travaux (C. Laurent, arrivée en septembre 2025), "
            "2 dessinateurs-projeteurs (Tekla, AutoCAD), 1 responsable atelier, 8 soudeurs-assembleurs dont 5 qualifiés NF EN ISO 9606-1 "
            "(MAG 135/136, TIG 141 inox), 4 poseurs (2 équipes), 1 assistante administrative. Total : 19 personnes."),
          P("Moyens matériels", "h1"),
          tableau([["Équipement", "Caractéristiques"], ["Atelier", "1 200 m², 2 ponts roulants 5 t et 3,2 t"],
                   ["Presse plieuse", "4 m – 200 t, commande numérique"], ["Cisaille guillotine", "3 m – épaisseur 10 mm"],
                   ["Scie à ruban automatique", "Ø 400 mm"], ["Poinçonneuse-grugeuse", "55 t"],
                   ["Postes de soudage", "10 postes MIG/MAG, 3 postes TIG, 1 cabine de soudage ventilée"],
                   ["Découpe plasma CN", "Table 3 × 1,5 m"], ["Levage chantier", "Camion grue 22 t.m, chariot télescopique 14 m"],
                   ["Accès en hauteur", "Nacelle ciseaux 12 m, nacelle articulée 16 m (location)"],
                   ["Véhicules", "3 fourgons équipés, 1 porteur 19 t plateau"]], [55 * mm, 120 * mm]),
          P("Certifications", "h1"),
          P("Certificat CPU NF EN 1090-1 EXC2 n° 9999-CPR-0000 (organisme fictif), valide jusqu'au 31/05/2027. Qualification "
            "professionnelle serrurerie-métallerie (organisme fictif), n° Q-99-1234, valide jusqu'au 30/06/2028. Traitements de surface "
            "sous-traités : galvanisation (Galva Centre, fictif, 35 km) et thermolaquage (Thermo Val, fictif, 12 km) labellisé Qualisteelcoat.")]
    pdf(OUT / "entreprise/plaquette_AMV_2026.pdf", el)

    wb = Workbook(); ws = wb.active; ws.title = "Références"
    ws.append(["Année", "Maître d'ouvrage", "Opération", "Ouvrages réalisés", "Montant HT (€)", "Type", "Attestation de bonne exécution"])
    for r in REFERENCES:
        ws.append(list(r))
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.column_dimensions["B"].width = 34; ws.column_dimensions["C"].width = 34; ws.column_dimensions["D"].width = 48
    wb.save(OUT / "entreprise/references_chantiers.xlsx")
    VERITE["references_pertinentes"] = {
        "attendu": ["2025 Gymnase Pithiviers-Fictif (96 k€)", "2024 Collège Jules Fictif (118,5 k€)", "2022 Stade Vauclair tribune (89 k€)"],
        "acceptables": ["2020 Hôpital escaliers de secours (>5 ans au 30/01/2027 : NON recevable)", "2023 Salle polyvalente auvent (PSE 1)",
                        "2021 Piscine CCVLF (même acheteur, mais 2021 = 5 ans révolus fin 2026 : limite)"],
        "pieges": ["2022 Showroom et 2025 SCI = privé sans attestation", "2019 = plus de 5 ans"]}

    d = Document(); d.styles["Normal"].font.size = Pt(10)
    d.add_heading("CV de l'équipe dédiée – AMV (fictif)", 0)
    for nom, txt in (
        ("Céline LAURENT – Conductrice de travaux", "38 ans. BTS Constructions métalliques, licence pro Conduite de travaux. 12 ans "
         "d'expérience dont 8 en métallerie (Métal Ouest, fictive). Chez AMV depuis 09/2025. Chantiers : Gymnase Pithiviers-Fictif 2025, "
         "Lycée pro 2024 (chez son ancien employeur : passerelle d'atelier). Habilitations : AIPR encadrant, SST, CACES R486 nacelles."),
        ("Mickaël ROCHE – Chef d'équipe pose", "45 ans, 22 ans d'expérience. Qualification soudeur NF EN ISO 9606-1 135 P BW/FW, "
         "CACES R486 A et B, R490 grue auxiliaire, travail en hauteur et port du harnais, SST."),
        ("Julien MARCHAND – Dessinateur-projeteur", "31 ans, DUT Génie mécanique, Tekla Structures, AutoCAD, notions de calcul Eurocode 3."),
        ("Karim LEFORT – Chargé d'affaires / métreur", "54 ans, 25 ans en métallerie, responsable des études de prix et des réponses "
         "aux appels d'offres, interlocuteur unique du maître d'œuvre pendant les études.")):
        d.add_heading(nom, 2); d.add_paragraph(txt)
    d.save(OUT / "entreprise/CV_equipe_AMV.docx")

    ecrire(OUT / "entreprise/note_RH_effectifs.txt", """
NOTE INTERNE RH – AMV (fictive) – 02/09/2025
Départ en retraite de M. Bernard DUPUIS, conducteur de travaux, le 31/08/2025.
Arrivée de Mme Céline LAURENT, conductrice de travaux, le 01/09/2025.
Penser à mettre à jour tous les mémoires techniques types et l'organigramme du site internet.
Départ de M. Kevin LOPEZ (soudeur TIG) le 15/10/2026 : 4 soudeurs qualifiés TIG → 3 ; inox à prévoir en sous-traitance si pic de charge.
""")
    el = [P("ATTESTATION D'ASSURANCE RESPONSABILITÉ CIVILE DÉCENNALE (fictive)", "titre"),
          P("Assureur : Mutuelle du Bâtiment Fictive – Police n° MBF-DEC-99-778"),
          P(f"Assuré : {AMV['nom']}"),
          P("Activités garanties : serrurerie, métallerie (y compris garde-corps, escaliers, portails motorisés, ossatures secondaires), "
            "charpente métallique de portée inférieure à 20 m. Exclusions : vérandas, verrières de plus de 20 m², façades rideaux."),
          P("Période de validité : <b>du 01/01/2026 au 31/12/2026</b>, pour les chantiers ouverts pendant cette période."),
          P("Montant de garantie : à hauteur du coût des travaux de réparation, plafonné à 6 000 000 € par sinistre.")]
    f = pdf(TMP / "dec.pdf", el)
    scanner(f, OUT / "entreprise/attestation_decennale_2026_scan.pdf")
    VERITE["decennale"] = "Attestation valable jusqu'au 31/12/2026 seulement ; chantier ouvert en 2027 → demander l'attestation 2027 à l'assureur. " \
                          "Vérifier aussi que l'auvent verre (PSE 1, 18 m²) n'entre pas dans l'exclusion 'verrières > 20 m²' (18 < 20 : couvert)."

    el = [P("Extrait K bis (fictif) – Greffe imaginaire", "titre"), P(f"Dénomination : {AMV['nom']}"), P(f"SIRET : {AMV['siret']}"),
          P("Forme : SARL – Capital : 80 000 € – Date d'immatriculation : 03/04/1998"), P(f"Gérant : {AMV['gerant']}"),
          P("Extrait délivré le 12/03/2026.")]
    f = pdf(TMP / "kbis.pdf", el)
    scanner(f, OUT / "entreprise/kbis_extrait_scan.pdf")
    VERITE["kbis"] = "Kbis du 12/03/2026 : plus de 3 mois → à renouveler si AMV est attributaire pressenti."

    el = [P("PROCÉDURE INTERNE – GESTION DES DÉCHETS ET ENVIRONNEMENT (fictive)", "titre"),
          P("1. Chutes métalliques : bennes acier et inox séparées en atelier, enlèvement par Recyclage Val Métaux (fictif), "
            "bordereau mensuel. Taux de valorisation 2025 : 98 % des chutes acier (41,2 t), 100 % inox (2,3 t)."),
          P("2. Chantier : apport des ouvrages prêts à poser pour limiter la découpe sur site ; retour des chutes à l'atelier dans le fourgon ; "
            "emballages repris par le fournisseur (palettes consignées)."),
          P("3. Peintures et solvants : armoire de stockage avec bac de rétention ; DDS collectés 2 fois par an."),
          P("4. Approvisionnement : aciers d'origine européenne (laminoirs FR, DE, ES), certificats 3.1 archivés 10 ans. Part d'acier issu "
            "de filière four électrique (recyclé) : environ 65 % en 2025."),
          P("5. Trajets : regroupement des livraisons, 1 porteur Euro VI, 2 fourgons de moins de 4 ans.")]
    pdf(OUT / "entreprise/procedure_dechets_environnement.pdf", el)


def ancien_memoire():
    d = Document(); d.styles["Normal"].font.size = Pt(10)
    d.add_heading("MÉMOIRE TECHNIQUE – Collège Jules Fictif – Lot 08 Métallerie (2024)", 0)
    d.add_paragraph("Offre AMV – Ateliers Métalliques du Val. Ce mémoire répond au règlement de consultation du Département fictif.")
    d.add_heading("1. Présentation de l'entreprise", 1)
    d.add_paragraph("Créée en 1998, AMV compte 17 salariés et réalise un chiffre d'affaires de 2,18 M€ (2023)...")
    d.add_heading("2. Moyens humains affectés", 1)
    d.add_paragraph("Le chantier sera suivi par M. Bernard DUPUIS, conducteur de travaux, 30 ans d'expérience, interlocuteur unique "
                    "de la maîtrise d'œuvre. Équipe de pose : M. Mickaël ROCHE, chef d'équipe, et M. Kevin LOPEZ, soudeur TIG qualifié.")
    d.add_heading("3. Méthodologie", 1)
    d.add_paragraph("Phase études (4 semaines) : relevés sur site au laser, plans Tekla, note de calcul, visa. Phase atelier (5 semaines) : "
                    "débit, perçage, assemblage, soudage, contrôles visuels, envoi en galvanisation (2 semaines) puis thermolaquage (1 semaine). "
                    "Phase pose (3 semaines) : 2 poseurs + 1 chef d'équipe, levage au chariot télescopique, fixation chimique, essais.")
    d.add_heading("4. Sécurité", 1)
    d.add_paragraph("Travaux en hauteur depuis nacelle, balisage de la zone, PPSPS transmis au coordonnateur SPS, accueil sécurité.")
    d.add_heading("5. Qualité", 1)
    d.add_paragraph("Certification NF EN 1090 EXC2 (valide jusqu'au 31/05/2025), PAQ spécifique, fiches d'autocontrôle par repère.")
    d.add_heading("6. Environnement", 1)
    d.add_paragraph("Tri des chutes, valorisation 95 %, bennes séparées.")
    d.add_heading("7. Planning", 1)
    d.add_paragraph("Études S1-S4, approvisionnement S3-S5, fabrication S5-S9, traitements S10-S12, pose S13-S15.")
    d.save(OUT / "entreprise/ancien_memoire_technique_college_2024.docx")
    VERITE["ancien_memoire_pieges"] = ["Bernard DUPUIS parti en retraite le 31/08/2025 → remplacer par Céline LAURENT",
                                       "Kevin LOPEZ parti le 15/10/2026", "Effectif 17 → 19, CA à mettre à jour (2025 : 2,39 M€)",
                                       "Certificat EN 1090 indiqué valide jusqu'au 31/05/2025 → nouveau certificat jusqu'au 31/05/2027",
                                       "Valorisation 95 % → 98 % (2025)"]


def base_prix():
    wb = Workbook(); ws = wb.active; ws.title = "Paramètres"
    params = [("Taux horaire atelier (€/h)", 52.0), ("Taux horaire pose (€/h)", 48.0), ("Acier S235 (€/kg)", 1.45),
              ("Acier S355 (€/kg)", 1.62), ("Inox 316L tube (€/kg)", 7.80), ("Galvanisation (€/kg)", 0.85),
              ("Thermolaquage (€/m²)", 22.0), ("Consommables (% fournitures)", 0.06), ("Frais généraux (%)", 0.18),
              ("Marge (%)", 0.08), ("Chevilles chimiques M12 (€/u posée hors MO)", 6.50)]
    ws.append(["Paramètre", "Valeur"])
    for p in params:
        ws.append(list(p))
    ws2 = wb.create_sheet("Ratios ouvrages")
    ws2.append(["Ouvrage type", "Poids acier (kg/unité)", "Surface laquée (m²/unité)", "Heures atelier / unité", "Heures pose / unité",
                "Fixations / unité", "Source"])
    ratios = [("Garde-corps barreaudé H1,10 (ml)", 21.0, 1.1, 1.8, 0.9, 1.2, "moyenne Gymnase Pithiviers 2025 + Stade 2022"),
              ("Main courante inox Ø42 (ml)", 2.6, 0.0, 0.9, 0.6, 0.85, "Piscine CCVLF 2021"),
              ("Clôture panneaux rigides H2,00 (ml)", 0.0, 0.0, 0.0, 0.35, 0.0, "fourniture négoce 38 €/ml"),
              ("Escalier secours 2 volées h≈4 m (u)", 1650.0, 38.0, 120.0, 40.0, 16.0, "Hôpital 2020"),
              ("Grille de défense 1,2×0,8 (u)", 18.0, 1.0, 2.5, 1.0, 4.0, "École 2019")]
    for r in ratios:
        ws2.append(list(r))
    ws3 = wb.create_sheet("Achats négoce")
    ws3.append(["Article", "Prix HT", "Unité", "Fournisseur", "Date devis"])
    for r in (("Motorisation portail coulissant kit pro 230V", 1890, "u", "Automatismes Val (fictif)", "2026-11-12"),
              ("Panneau rigide H2,00 + poteau RAL 6005", 38, "ml", "Négoce Clôtures Centre (fictif)", "2026-10-03"),
              ("Caillebotis marche 1200×270 nez contrasté", 64, "u", "Grilles Fictives SA", "2026-09-20"),
              ("Verre feuilleté 44.2 trempé", 145, "m²", "Miroiterie du Val (fictive)", "2026-11-28")):
        ws3.append(list(r))
    for s in wb.worksheets:
        for c in s[1]:
            c.font = Font(bold=True)
        s.column_dimensions["A"].width = 44
    wb.save(OUT / "entreprise/base_prix_chiffrage.xlsx")

    # chiffrage de référence du 06.1 (bonus « chiffrage »)
    q = 48
    acier = 21.0 * q * 1.45
    galva = 21.0 * q * 0.85
    laquage = 1.1 * q * 22.0
    fix = 1.2 * q * 6.50
    fourn = acier + galva + laquage + fix
    conso = fourn * 0.06
    mo = 1.8 * q * 52 + 0.9 * q * 48
    debourse = fourn + conso + mo
    pv = debourse * 1.18 * 1.08
    VERITE["chiffrage_06_1"] = {"debourse_sec": round(debourse, 2), "prix_vente_ht": round(pv, 2), "pu_ml": round(pv / q, 2),
                                "detail": {"acier": round(acier, 2), "galva": round(galva, 2), "laquage": round(laquage, 2),
                                           "fixations": round(fix, 2), "consommables": round(conso, 2), "main_oeuvre": round(mo, 2)},
                                "methode": "déboursé sec × 1,18 (FG) × 1,08 (marge)"}


def courriels_et_notes():
    dom = "amv-fictif.test"
    courriel(OUT / "courriels/2026-12-08_gerant_memoire.eml", de=f"Philippe Garnier <p.garnier@{dom}>", a=f"Karim Lefort <k.lefort@{dom}>",
             sujet="Gymnase CCVLF lot 06", date=datetime(2026, 12, 8, 7, 54),
             corps="Karim,\nOn y va sur le gymnase, c'est notre cœur de métier et la CCVLF nous connaît (piscine 2021). "
                   "Prépare-moi le mémoire technique pour le vendredi 15 janvier, je le relis le week-end. On vise la note technique max, "
                   "le prix sera serré (il y a Métal Ouest et 2 boîtes de Tours).\nPour la visite, je ne suis pas dispo le 6, vois avec Céline.\n"
                   "Et n'oublie pas la PSE.\nPhilippe")
    courriel(OUT / "courriels/2026-12-02_galva_fermeture.eml", de="Galva Centre (fictif) <adv@galvacentre.test>", a=f"k.lefort@{dom}",
             sujet="Fermeture annuelle et délais 2027", date=datetime(2026, 12, 2, 15, 20),
             corps="Bonjour,\nNotre usine sera fermée du 21 décembre 2026 au 4 janvier 2027 inclus (maintenance du bain). "
                   "Délai standard à la reprise : 2 semaines. Tarif 2027 : 0,92 €/kg (+8 %) à compter du 1er février 2027.\nCordialement")
    courriel(OUT / "courriels/2026-11-12_devis_motorisation.eml", de="Automatismes Val (fictif) <devis@autoval.test>", a=f"k.lefort@{dom}",
             sujet="Devis D-26-1187 motorisation portail coulissant", date=datetime(2026, 11, 12, 9, 40),
             corps="Bonjour, ci-joint notre prix pour le kit motorisation pro 230 V (moteur 800 kg, photocellules, feu, barre palpeuse) : "
                   "1 890 € HT. Mise en service et mesure des forces selon EN 12453 par notre technicien : 380 € HT. Délai 3 semaines.")
    note_manuscrite(["Visite gymnase – à faire :", "- inscrire Céline à la visite du 13/01 14h", "- prendre mesures tribune (48 ml ?)",
                     "- vérifier accès camion grue côté rue des Sports", "- question MOE : RAL 7016 ou 9006 ??",
                     "- décennale 2027 → appeler l'assureur"], OUT / "notes/note_manuscrite_preparation_visite.jpg")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    aapc(); rc(); ccap(); cctp(); dpgf(); plan(); rectificatif(); entreprise(); ancien_memoire(); base_prix(); courriels_et_notes()
    VERITE["dates"] = {"date_limite_offres": "30/01/2027 12h00 (avis rectificatif n°1 – le RC et l'AAPC disent 23/01)",
                       "date_limite_questions": "20/01/2027 (10 jours avant le 30/01)",
                       "visites": ["06/01/2027 10h", "13/01/2027 14h", "20/01/2027 10h (ajoutée)"],
                       "relecture_gerant": "15/01/2027"}
    VERITE["contradictions"] = ["Visite obligatoire (RC 2.6) vs facultative (CCTP 1.4) → le RC prime pour la procédure ; aller à la visite",
                                "Teinte RAL 9006 (CCTP 1.5 générique) vs RAL 7016 (06.1) → R2 : 7016 pour 06.1",
                                "Clôture 120 ml (CCTP, DPGF) vs 138 ml (rectificatif) → Qté entreprise 138",
                                "Galvanisation des ouvrages intérieurs → R1 : non sauf 06.1"]
    VERITE["criteres"] = {"valeur_technique": 60, "methodo": 25, "moyens": 15, "planning": 10, "qualite_env": 10, "prix": 40,
                          "variantes": "interdites", "pse": "PSE 1 auvent obligatoire à chiffrer", "memoire_pages_max": 20,
                          "validite_offres_jours": 120}
    VERITE["planning_risque"] = "Fermeture galvaniseur 21/12/2026-04/01/2027 sans impact direct (fabrication en 2027) mais hausse tarif +8 % au 01/02/2027 → prix mois zéro janvier 2027, révision BT42."
    manifeste(OUT)
    return VERITE


if __name__ == "__main__":
    v = main()
    dest = Path(sys.argv[2] if len(sys.argv) > 2 else "tests/verite") / "pro.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"pro : {sum(1 for _ in OUT.rglob('*') if _.is_file())} fichiers")
