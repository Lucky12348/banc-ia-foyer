"""Génère le « Dossier IA » personnel de Yanis LEFORT (fictif), 24 ans :
fin d'études (Master 2 en apprentissage), fiches de paie, inscription à
France Travail et allocation chômage, recherche de premier emploi, première
déclaration de revenus, permis de conduire.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).parent))
from commun import (P, Spacer, courriel, ecrire, eur, manifeste, mm, note_manuscrite, pdf,  # noqa: E402
                    photo_document, scanner, tableau)
from personas import ADRESSE, CP, IBAN_YANIS, VILLE, YANIS  # noqa: E402

random.seed(2002)
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "donnees") / "perso_yanis"
VERITE: dict = {}
TMP = Path("/tmp/banc-ia-perso")
TMP.mkdir(exist_ok=True)
AUJOURDHUI = date(2026, 12, 10)

SMIC_FICTIF = 1823.03  # valeur utilisée dans les bulletins fictifs
SEUIL_79 = round(SMIC_FICTIF * 0.79, 2)
MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


# ---------------------------------------------------------------- bulletins de paie
def bulletin(mois: date, brut: float, cumul_imposable: float, employeur: dict, statut: str, cp_pris=0, indemn_cp=0.0,
             prime=0.0):
    brut_total = brut + prime + indemn_cp
    if statut == "apprenti":
        assiette = max(0.0, brut_total - SEUIL_79)
        cot = round(assiette * 0.2205, 2)
        csg = 0.0
    else:
        cot = round(brut_total * 0.2205, 2)
        csg = round(brut_total * 0.9825 * 0.097, 2)
    net_avant_impot = round(brut_total - cot - csg, 2)
    net_imposable = round(net_avant_impot + (round(brut_total * 0.9825 * 0.029, 2) if statut != "apprenti" else 0), 2)
    pas = 0.0  # taux PAS 0 % (personne rattachée, revenus exonérés)
    net_paye = net_avant_impot - pas
    cumul_imposable += net_imposable
    lignes = [["Rubrique", "Base", "Taux", "Montant"],
              ["Salaire de base" + (" apprenti (2e année, 21-25 ans)" if statut == "apprenti" else ""), "151,67 h", "", eur(brut)]]
    if prime:
        lignes.append(["Prime de fin de contrat / exceptionnelle", "", "", eur(prime)])
    if indemn_cp:
        lignes.append(["Indemnité compensatrice de congés payés", f"{cp_pris} j", "", eur(indemn_cp)])
    lignes += [["SALAIRE BRUT", "", "", eur(brut_total)],
               ["Cotisations salariales (santé, retraite, chômage)" + (f" – part > 79 % SMIC ({eur(SEUIL_79)})" if statut == "apprenti" else ""),
                eur(max(0, brut_total - SEUIL_79) if statut == "apprenti" else brut_total), "22,05 %", "- " + eur(cot)],
               ["CSG/CRDS" + (" (exonéré apprenti)" if statut == "apprenti" else ""), "", "9,70 %", "- " + eur(csg)],
               ["NET À PAYER AVANT IMPÔT", "", "", eur(net_avant_impot)],
               ["Impôt sur le revenu prélevé à la source", eur(net_imposable), "0,00 %", eur(pas)],
               ["NET PAYÉ (virement)", "", "", eur(net_paye)],
               ["Net imposable du mois", "", "", eur(net_imposable)], ["Cumul net imposable de l'année", "", "", eur(cumul_imposable)]]
    el = [P(f"BULLETIN DE PAIE – {MOIS_FR[mois.month - 1]} {mois.year}", "titre"),
          tableau([[f"<b>{employeur['nom']}</b><br/>{employeur['adresse']}<br/>SIRET {employeur['siret']} – APE {employeur['ape']}<br/>"
                    f"Convention collective : {employeur['ccn']}",
                    f"<b>{YANIS['prenom']} {YANIS['nom']}</b><br/>{ADRESSE}, {CP} {VILLE}<br/>N° SS : {YANIS['secu']}<br/>"
                    f"Emploi : {employeur['poste']}<br/>Entrée : {employeur['entree']}"]], [90 * mm, 90 * mm], entete=False),
          Spacer(1, 4 * mm), tableau(lignes, [85 * mm, 35 * mm, 22 * mm, 38 * mm]),
          Spacer(1, 3 * mm),
          P(f"Congés payés : acquis N-1 25 j, pris {cp_pris} j. Paiement le dernier jour ouvré du mois. "
            "Conservez ce bulletin sans limitation de durée.", "petit")]
    return el, cumul_imposable, net_paye, net_imposable, brut_total


def fiches_de_paie():
    datanova = {"nom": "DATANOVA CONSEIL SAS (fictive)", "adresse": "8 allée de l'Innovation, 45990 Vauclair-sur-Loire",
                "siret": "999 000 111 00011", "ape": "6202A", "ccn": "Syntec (IDCC 1486)",
                "poste": "Apprenti data engineer – Master 2 Ingénierie des données", "entree": "02/09/2024"}
    brut = 1520.00
    cumul = 0.0
    resume = []
    for k in range(12):
        mois = date(2025 + (8 + k) // 12, (8 + k) % 12 + 1, 1)  # sept 2025 -> août 2026
        if mois.month == 1:
            cumul = 0.0
        dernier = mois == date(2026, 8, 1)
        el, cumul, net, imp, b = bulletin(mois, brut, cumul, datanova, "apprenti",
                                          cp_pris=8 if dernier else 0, indemn_cp=1012.00 if dernier else 0.0,
                                          prime=0.0)
        nom = f"paie/datanova_{mois:%Y-%m}.pdf"
        if mois.month in (11, 3):  # deux bulletins ne sont disponibles qu'en scan (perdus puis redemandés)
            f = pdf(TMP / f"b{k}.pdf", el)
            scanner(f, OUT / nom.replace(".pdf", "_scan.pdf"))
        else:
            pdf(OUT / nom, el)
        resume.append({"mois": f"{mois:%Y-%m}", "brut": b, "net_paye": net, "net_imposable": imp, "cumul": round(cumul, 2)})
    VERITE["paie_datanova"] = resume
    VERITE["cumul_net_imposable_2026_datanova"] = resume[-1]["cumul"]
    VERITE["brut_12_derniers_mois"] = round(sum(r["brut"] for r in resume) - 1012.00, 2)  # hors indemnité CP

    # job d'été 2023, bulletins anciens scannés (qualité médiocre)
    fictimarche = {"nom": "SUPER FICTIMARCHÉ SAS (fictive)", "adresse": "ZA des Tilleuls, 45990 Vauclair-sur-Loire",
                   "siret": "999 222 333 00022", "ape": "4711D", "ccn": "Commerce de détail alimentaire (IDCC 2216)",
                   "poste": "Employé libre-service – CDD saisonnier 35 h", "entree": "03/07/2023"}
    c = 0.0
    for mois, brut_m in ((date(2023, 7, 1), 1747.20), (date(2023, 8, 1), 1747.20)):
        el, c, *_ = bulletin(mois, brut_m, c, fictimarche, "cdd", prime=174.72 if mois.month == 8 else 0)
        f = pdf(TMP / f"fm{mois.month}.pdf", el)
        scanner(f, OUT / f"paie/anciens_jobs/fictimarche_{mois:%Y-%m}_scan.jpg", format_sortie="jpg", bruit=0.12, dpi=95)


# ---------------------------------------------------------------- diplôme
def diplome():
    el = [P("UNIVERSITÉ DE VAUCLAIR (fictive) – UFR Sciences et Techniques", "centre"),
          P("ATTESTATION DE RÉUSSITE AU DIPLÔME", "titre"),
          P(f"Le Président de l'Université atteste que <b>{YANIS['prenom']} {YANIS['nom']}</b>, né le {YANIS['naissance']}, "
            "a obtenu le diplôme de <b>MASTER – Mention Informatique – Parcours Ingénierie des données (en apprentissage)</b> "
            "au titre de l'année universitaire 2025-2026, session 1, avec la mention <b>Bien</b> (moyenne 14,62/20)."),
          P("La présente attestation est délivrée dans l'attente de l'édition du diplôme définitif. Fait le 11/07/2026."),
          Spacer(1, 6 * mm),
          tableau([["UE", "Intitulé", "Note /20", "ECTS"],
                   ["UE1", "Architectures Big Data (Spark, Kafka)", "15,5", "6"],
                   ["UE2", "Entrepôts de données et modélisation (Kimball, dbt)", "16,0", "6"],
                   ["UE3", "Cloud & DevOps pour la donnée (Docker, Terraform, CI)", "13,0", "6"],
                   ["UE4", "Gouvernance, qualité, RGPD", "12,5", "3"],
                   ["UE5", "Machine learning appliqué", "13,5", "3"],
                   ["UE6", "Anglais professionnel (TOEIC 845)", "15,0", "3"],
                   ["UE7", "Mémoire d'apprentissage – « Pipeline d'ingestion temps réel des capteurs logistiques »", "15,5", "18"],
                   ["UE8", "Projet tutoré", "14,0", "15"]], [15 * mm, 115 * mm, 22 * mm, 18 * mm])]
    f = pdf(TMP / "diplome.pdf", el)
    scanner(f, OUT / "etudes/attestation_reussite_master2_scan.pdf")
    VERITE["diplome"] = {"mention": "Bien", "moyenne": 14.62, "meilleure_ue": "UE2 Entrepôts de données (16,0)", "toeic": 845}


# ---------------------------------------------------------------- France Travail
def france_travail():
    sjr = round(VERITE["brut_12_derniers_mois"] / 365, 2)
    aj = round(max(0.404 * sjr + 13.18, 0.57 * sjr), 2)
    aj = min(aj, round(0.75 * sjr, 2))
    duree = 548
    debut = date(2026, 9, 30)
    fin = debut + timedelta(days=duree - 1)
    VERITE["are"] = {"sjr": sjr, "aj_brute": aj, "mensuel_30j": round(aj * 30, 2), "mensuel_31j": round(aj * 31, 2),
                     "duree_jours": duree, "debut": debut.strftime("%d/%m/%Y"), "fin_theorique": fin.strftime("%d/%m/%Y"),
                     "differe_cp_jours": 20, "delai_attente_jours": 7}
    el = [P("FRANCE TRAVAIL – NOTIFICATION DE DÉCISION (document fictif)", "titre"),
          P(f"{YANIS['prenom']} {YANIS['nom']} – Identifiant : 9999999Y – Agence de Vauclair-sur-Loire"),
          P("Suite à votre demande d'allocation du 03/09/2026, nous vous informons que vous bénéficiez de l'Allocation "
            "d'aide au Retour à l'Emploi (ARE)."),
          tableau([["Élément", "Valeur"], ["Fin du contrat de travail", "31/08/2026 (fin de contrat d'apprentissage)"],
                   ["Salaire journalier de référence (SJR)", eur(sjr)], ["Allocation journalière brute", eur(aj)],
                   ["Durée d'indemnisation", f"{duree} jours calendaires"],
                   ["Différé d'indemnisation congés payés", "20 jours"], ["Délai d'attente", "7 jours"],
                   ["Point de départ de l'indemnisation", debut.strftime("%d/%m/%Y")]], [90 * mm, 85 * mm]),
          P("Vous devez vous actualiser chaque mois, entre le 28 du mois et le 15 du mois suivant, même si vous n'avez "
            "pas travaillé. Toute reprise d'activité doit être déclarée lors de l'actualisation. Les jours non "
            "indemnisés en cas de reprise d'emploi sont conservés et pourront être versés ultérieurement."),
          P("Les allocations sont versées mensuellement, à terme échu, sur le compte " + IBAN_YANIS + ".")]
    pdf(OUT / "france_travail/notification_droits_ARE.pdf", el)
    courriel(OUT / "france_travail/2026-12-01_convocation_entretien.eml", de="France Travail (fictif) <ne-pas-repondre@ft-fictif.test>",
             a=YANIS["mail"], sujet="Convocation – entretien de suivi", date=datetime(2026, 12, 1, 9, 12),
             corps="Bonjour Yanis LEFORT,\nVous êtes convoqué à un entretien avec votre conseillère, Mme Dubreuil, "
                   "le mercredi 16 décembre 2026 à 10h00, agence de Vauclair-sur-Loire, 3 rue de la Poste.\n"
                   "Merci d'apporter : votre CV à jour, la liste de vos candidatures, votre projet de formation éventuel.\n"
                   "En cas d'absence non justifiée, une radiation ou une suppression du revenu de remplacement peut être prononcée.")
    courriel(OUT / "france_travail/2026-10-02_attestation_employeur_recue.eml", de="France Travail (fictif) <ne-pas-repondre@ft-fictif.test>",
             a=YANIS["mail"], sujet="Votre dossier est complet", date=datetime(2026, 10, 2, 14, 3),
             corps="Nous avons bien reçu l'attestation employeur de DATANOVA CONSEIL SAS. Votre dossier est complet. "
                   "Premier paiement prévu début novembre 2026 pour la période du 30/09 au 31/10/2026.")


# ---------------------------------------------------------------- recherche d'emploi
OFFRES = [
    ("Logistik'Open (fictive)", "Data Engineer junior H/F – CDI", "Orléans-Fictif (45) – hybride 2 j/sem",
     "34 000 – 38 000 € brut annuel", "Python, SQL, Airflow, dbt, PostgreSQL, notions AWS. Vous industrialiserez les flux de "
     "données des entrepôts (WMS) et construirez le data warehouse.", "Entretien technique le 02/12/2026"),
    ("Banque Coopérative du Val (fictive)", "Ingénieur(e) données – alternance non, CDI", "Vauclair-sur-Loire – 1 j télétravail",
     "40 000 € + intéressement", "Spark, Scala apprécié, Kafka, gouvernance (Collibra), 2 ans d'expérience souhaités.",
     "Candidature envoyée le 10/11/2026"),
    ("AgriData Centre (fictive)", "Data analyst / engineer – CDD 12 mois", "Tours-Fictive – sur site",
     "32 000 € brut", "Power BI, SQL Server, SSIS, un peu de Python. Projet de migration vers Fabric.",
     "Refus reçu le 25/11/2026"),
]


def recherche_emploi():
    for i, (ent, titre, lieu, sal, desc, statut) in enumerate(OFFRES, 1):
        ecrire(OUT / f"emploi/offres/offre_{i}_{ent.split()[0].lower().replace(chr(39), '')}.txt",
               f"{titre}\nEntreprise : {ent}\nLieu : {lieu}\nRémunération : {sal}\n\nMissions et profil :\n{desc}\n\n"
               "Avantages : tickets restaurant, mutuelle prise en charge à 60 %, RTT.\nRéférence : OF-2026-{0:04d}".format(400 + i))
    # CV
    d = Document()
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10)
    d.add_heading(f"{YANIS['prenom']} {YANIS['nom']} – Data Engineer junior", 0)
    d.add_paragraph(f"{VILLE} – {YANIS['mail']} – permis B en cours – github.com/exemple-yanis (fictif)")
    d.add_heading("Expérience", 1)
    d.add_paragraph("2024-2026 – Apprenti data engineer, DataNova Conseil (2 ans)\n"
                    "• Pipeline temps réel capteurs logistiques : Kafka → Spark Structured Streaming → PostgreSQL/TimescaleDB (2 M évènements/jour)\n"
                    "• Modélisation dbt d'un entrepôt de données pour un client retail (42 modèles, tests de qualité)\n"
                    "• Orchestration Airflow, CI GitLab, conteneurisation Docker")
    d.add_paragraph("Été 2023 – Employé libre-service, Super Fictimarché (CDD 2 mois)")
    d.add_heading("Formation", 1)
    d.add_paragraph("2026 – Master 2 Ingénierie des données, Université de Vauclair (mention Bien)\n2024 – Licence Informatique")
    d.add_heading("Compétences", 1)
    d.add_paragraph("Python, SQL, Spark, Kafka, Airflow, dbt, Docker, Terraform (bases), PostgreSQL, Git, Linux ; "
                    "anglais B2 (TOEIC 845)")
    d.add_heading("Projets personnels", 1)
    d.add_paragraph("Homelab Proxmox : NAS, supervision, IA locale (Ollama, Open WebUI) – banc d'essai IA local vs cloud")
    (OUT / "emploi").mkdir(parents=True, exist_ok=True)
    d.save(OUT / "emploi/CV_Yanis_Lefort_2026.docx")

    # suivi candidatures
    wb = Workbook(); ws = wb.active; ws.title = "Candidatures"
    ws.append(["Date envoi", "Entreprise", "Poste", "Canal", "Statut", "Dernier contact", "Prochaine action"])
    cands = [("2026-09-15", "DataNova Conseil", "Data engineer CDD 6 mois", "contact direct", "Offre reçue", "2026-12-04", "Répondre"),
             ("2026-09-22", "Fictiflux", "Data engineer junior", "LinkedIn", "Refus", "2026-10-10", ""),
             ("2026-10-01", "Centre Hospitalier Vauclair", "Ingénieur BI", "site carrière", "Sans réponse", "2026-10-01", ""),
             ("2026-10-08", "Logistik'Open", "Data Engineer junior", "France Travail", "Offre reçue", "2026-12-08", "Répondre avant 15/12"),
             ("2026-10-14", "AgriData Centre", "Data analyst/engineer", "Indeed", "Refus", "2026-11-25", ""),
             ("2026-10-20", "Énergie Lumière Fictive", "Data engineer", "LinkedIn", "Entretien RH passé", "2026-11-18", ""),
             ("2026-10-27", "ValTech Fictif", "Analytics engineer", "cooptation", "Sans réponse", "2026-10-27", ""),
             ("2026-11-03", "Mairie de Vauclair", "Chargé de données open data", "site emploi-territorial", "Sans réponse", "2026-11-03", ""),
             ("2026-11-10", "Banque Coopérative du Val", "Ingénieur données", "site carrière", "Sans réponse", "2026-11-10", ""),
             ("2026-11-17", "StartUp Fictive", "Data engineer freelance", "Malt", "En attente test", "2026-11-24", "Faire le test"),
             ("2026-11-24", "Assur'Data", "Data engineer junior", "Welcome", "Sans réponse", "2026-11-24", ""),
             ("2026-12-01", "Transports du Val", "Data engineer", "LinkedIn", "Sans réponse", "2026-12-01", ""),
             ("2026-12-05", "Pharma Fictive", "Data engineer GxP", "APEC", "Sans réponse", "2026-12-05", "")]
    for c in cands:
        ws.append(list(c))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    wb.save(OUT / "emploi/suivi_candidatures.xlsx")
    a_relancer = [c[1] for c in cands if c[4] in ("Sans réponse", "Entretien RH passé")
                  and (AUJOURDHUI - date.fromisoformat(c[5])).days > 14]
    VERITE["candidatures"] = {"total": len(cands), "refus": 2, "offres": 2, "a_relancer_regle_14j": a_relancer}

    courriel(OUT / "emploi/courriels/2026-12-08_proposition_logistikopen.eml", de="RH Logistik'Open <rh@logistikopen.test>",
             a=YANIS["mail"], sujet="Proposition d'embauche – Data Engineer junior", date=datetime(2026, 12, 8, 16, 30),
             corps="Bonjour Yanis,\nSuite à vos entretiens, nous avons le plaisir de vous proposer un CDI de Data Engineer junior :\n"
                   "- rémunération : 36 500 € brut annuel sur 12 mois, + prime de vacances Syntec\n- statut cadre, forfait jours 218 j\n"
                   "- période d'essai : 4 mois renouvelable une fois\n- télétravail : 2 jours par semaine après la période d'essai\n"
                   "- prise de poste : lundi 4 janvier 2027, site d'Orléans-Fictif (42 km de Vauclair)\n"
                   "- mutuelle prise en charge à 60 %, tickets restaurant 9 € (part employeur 60 %), forfait mobilités durables 400 €/an\n"
                   "Merci de nous faire part de votre décision au plus tard le mardi 15 décembre 2026.\nCordialement,\nSophie Garnier, RH")
    courriel(OUT / "emploi/courriels/2026-12-04_proposition_datanova.eml", de="Marc Vidal <m.vidal@datanova.test>",
             a=YANIS["mail"], sujet="Re: possibilité de revenir chez nous ?", date=datetime(2026, 12, 4, 11, 5),
             corps="Salut Yanis,\nBonne nouvelle : on a un nouveau client, je peux te proposer un CDD de 6 mois à 34 000 € brut "
                   "annuel, début le 18 janvier 2027, à Vauclair (10 min de chez toi, 3 jours de télétravail). Pas de garantie de "
                   "CDI derrière, ça dépendra du renouvellement du contrat client. Indemnité de fin de CDD de 10 % évidemment.\nMarc")
    courriel(OUT / "emploi/courriels/2026-11-25_refus_agridata.eml", de="AgriData Centre <recrutement@agridata.test>",
             a=YANIS["mail"], sujet="Votre candidature", date=datetime(2026, 11, 25, 8, 2),
             corps="Bonjour,\nNous avons bien étudié votre candidature mais avons retenu un profil plus expérimenté sur Power BI. "
                   "Nous conservons votre CV.\nCordialement")
    ecrire(OUT / "emploi/test_technique_startup_fictive.md", """
# Test technique – StartUp Fictive (à rendre avant le 13/12/2026)
Table `commandes(id, client_id, date_cmd, montant_ht, statut)` et `clients(id, nom, ville, date_inscription)`.
1. Écrire la requête SQL donnant, par ville, le chiffre d'affaires HT des commandes livrées en 2026 et le panier moyen.
2. Écrire la requête donnant les clients inscrits depuis plus d'un an sans commande depuis 6 mois.
3. Proposer un modèle en étoile pour analyser les ventes par jour, client et produit.
4. Décrire (10 lignes max) comment rendre idempotent un job Airflow qui charge chaque nuit les commandes de la veille.
""")
    VERITE["offres"] = {"logistikopen": {"brut_annuel": 36500, "brut_mensuel": round(36500 / 12, 2), "date_reponse": "15/12/2026",
                                         "debut": "04/01/2027", "essai": "4 mois renouvelable", "km": 42},
                        "datanova": {"brut_annuel": 34000, "duree_mois": 6, "brut_total_6_mois": 17000,
                                     "prime_precarite": 1700, "debut": "18/01/2027"}}


# ---------------------------------------------------------------- impôts
def impots():
    courriel(OUT / "impots/2026-11-30_mail_papa_impots.eml", de="Papa <karim.lefort@exemple.test>", a=YANIS["mail"],
             sujet="Impôts : rattachement ou pas ?", date=datetime(2026, 11, 30, 20, 15),
             corps="Yanis,\nCette année tu étais rattaché à notre foyer fiscal. Pour les revenus 2026 (déclaration au printemps 2027) "
                   "il faudra choisir : soit tu restes rattaché (tu as 24 ans en 2026, tu n'auras plus le droit l'an prochain), "
                   "soit tu fais ta propre déclaration. Il faudra aussi que tu crées ton espace sur impots.gouv.\n"
                   "Tu peux regarder ce qui est le plus intéressant ? Nos chiffres sont dans l'avis d'impôt dans le dossier famille.\nPapa")
    ecrire(OUT / "impots/mes_questions_impots.md", f"""
# Ma première déclaration (notes perso)
- Revenus 2026 : salaire d'apprenti janvier → août 2026 (voir bulletins DataNova, cumul net imposable sur le bulletin d'août),
  puis allocation chômage (ARE) à partir du 30/09/2026.
- Est-ce que le salaire d'apprenti est imposable ? J'ai lu qu'il est exonéré jusqu'à un plafond (SMIC annuel ?).
- L'ARE est-elle imposable ?
- Si je commence un CDI le 4 janvier 2027 → prélèvement à la source : quel taux ? taux neutre ?
- Rattachement au foyer des parents : on garde la demi-part ou je déclare seul ?
- Mon numéro fiscal : {YANIS['num_fiscal']} (fictif)
""")


# ---------------------------------------------------------------- permis
def permis():
    el = [P("AUTO-ÉCOLE DU CENTRE (fictive) – Contrat de formation permis B", "titre"),
          P(f"Élève : {YANIS['prenom']} {YANIS['nom']} – Date d'inscription : 15/03/2026 – N° NEPH : 999999999999 (fictif)"),
          tableau([["Prestation", "Prix TTC"], ["Frais de dossier et inscription ANTS", "150,00 €"],
                   ["Forfait code (accès en ligne 6 mois + 10 cours en salle)", "190,00 €"], ["Forfait 20 h de conduite", "1 050,00 €"],
                   ["Accompagnement à l'examen pratique", "0,00 € (inclus)"], ["TOTAL FORFAIT", "1 390,00 €"],
                   ["Heure de conduite supplémentaire", "52,00 € / h"], ["Accompagnement à un 2e examen", "52,00 €"]],
                  [120 * mm, 50 * mm]),
          P("Financement : CPF 1 100,00 € (dossier accepté le 20/03/2026), acompte élève 150,00 € versé à l'inscription. "
            "Le solde est dû avant la présentation à l'examen pratique.")]
    pdf(OUT / "permis/contrat_auto_ecole.pdf", el)
    el = [P("RÉSULTAT DE L'ÉPREUVE THÉORIQUE GÉNÉRALE (fictif)", "titre"),
          P(f"Candidat : {YANIS['prenom']} {YANIS['nom']} – Date de l'épreuve : 22/06/2026 – Centre : La Poste Vauclair (fictif)"),
          P("Résultat : <b>FAVORABLE</b> – 36 bonnes réponses sur 40 (minimum requis : 35)."),
          P("Ce résultat est valable 5 ans et pour 5 présentations à l'épreuve pratique.")]
    f = pdf(TMP / "etg.pdf", el)
    photo_document(f, OUT / "permis/photo_resultat_code.jpg", angle=4)
    note_manuscrite(["Livret d'apprentissage – heures faites :", "17/20 h au 05/12", "Créneau examen : jeudi 14/01/2027 9h20",
                     "Moniteur : M. Petit — travailler créneaux + rond-points", "→ prévoir 3 h de plus ?"],
                    OUT / "permis/note_livret_heures.jpg")
    VERITE["permis"] = {"reste_forfait": 140.00, "heures_restantes_forfait": 3, "examen": "14/01/2027 9h20",
                        "cout_3h_sup": 156.00, "total_si_3h_sup": 296.00, "code_valable_jusqu_au": "22/06/2031"}


# ---------------------------------------------------------------- banque perso
def banque():
    out = OUT / "banque/releve_compte_yanis_2026-06_2026-11.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    solde = 2310.55
    rows = []
    for k in range(6):
        m = date(2026, 6 + k, 1)
        if m.month <= 8:
            r = next(x for x in VERITE["paie_datanova"] if x["mois"] == f"{m:%Y-%m}")
            rows.append((m.replace(day=28), "VIR SALAIRE DATANOVA CONSEIL", r["net_paye"]))
        if m.month >= 11:
            rows.append((m.replace(day=4), "VIR FRANCE TRAVAIL ARE", round(VERITE["are"]["aj_brute"] * 32, 2)))  # 30/09→31/10
        if m.month == 10:
            pass  # pas d'ARE versée en octobre (premier paiement début novembre)
        rows += [(m.replace(day=5), "PRLV MOBILE FICTIFONE", -9.99), (m.replace(day=9), "PRLV SPOTIFAKE ETUDIANT", -5.99),
                 (m.replace(day=12), "VIR LIVRET JEUNE", -100.0)]
        if m.month in (6, 7):
            rows.append((m.replace(day=14), "CB AUTO ECOLE DU CENTRE HEURES", -104.0))
        for _ in range(random.randint(10, 16)):
            rows.append((m.replace(day=random.randint(1, 28)),
                         random.choice(["CB BURGER VAL", "CB SUPER FICTIMARCHE", "CB STEAM FICTIF", "CB BAR LE PONT", "CB SNCF FICTIVE",
                                        "CB AMAZONE FICTIF", "CB LIBRAIRIE LA PLUME"]), -round(random.uniform(4, 65), 2)))
    rows.sort()
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["date", "libelle", "montant", "solde"])
        for d, l, mt in rows:
            solde += mt
            w.writerow([d.isoformat(), l, f"{mt:.2f}", f"{solde:.2f}"])
    VERITE["banque_yanis"] = {"solde_final": round(solde, 2)}
    courriel(OUT / "courriels/2026-11-14_mutuelle.eml", de="SANTÉVAL (fictive) <contact@santeval.test>", a=YANIS["mail"],
             sujet="Votre couverture santé", date=datetime(2026, 11, 14, 10, 0),
             corps="Bonjour,\nVous êtes actuellement ayant droit sur le contrat famille de M. Karim LEFORT. "
                   "Pour rester couvert en 2027, merci de nous transmettre avant le 31/12/2026 un justificatif d'inscription "
                   "à France Travail ou un certificat de scolarité. En cas d'embauche, la mutuelle d'entreprise obligatoire "
                   "vous couvrira et vous pourrez demander votre radiation du contrat familial.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fiches_de_paie(); diplome(); france_travail(); recherche_emploi(); impots(); permis(); banque()
    manifeste(OUT)
    return VERITE


if __name__ == "__main__":
    v = main()
    dest = Path(sys.argv[2] if len(sys.argv) > 2 else "tests/verite") / "perso.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"perso : {sum(1 for _ in OUT.rglob('*') if _.is_file())} fichiers")
