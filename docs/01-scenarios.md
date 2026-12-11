# 1. Les scénarios : un foyer fictif, trois usages réels

Toutes les personnes, entreprises et données sont **inventées**. Les numéros (fiscal, sécurité sociale, SIRET, IBAN) sont
volontairement invalides. Chaque document porte la mention « DOCUMENT FICTIF ». Le jeu est entièrement régénérable
(`make donnees`, graines aléatoires fixes).

## Le foyer LEFORT, Vauclair-sur-Loire (45)

| Personne | Âge | Situation | Dossier IA |
|---|---|---|---|
| Karim | 54 | Chargé d'affaires / métreur chez AMV, PME de serrurerie-métallerie | `famille` + `pro_karim` |
| Nathalie | 52 | Aide-soignante à 80 %, horaires postés | `famille` |
| Yanis | 24 | Master 2 Ingénierie des données (apprentissage), cherche son premier emploi | `famille` + `perso_yanis` |
| Inès | 17 | Terminale, prépare Parcoursup | `famille` |
| Odette | 80 | Grand-mère, vit seule, aide à domicile et APA | (gérée dans `famille`) |

Les droits reproduisent ce qu'on configurera dans Open WebUI : chacun voit `famille`, seul Yanis voit `perso_yanis`, seul
Karim voit `pro_karim`. Les tests `X01` à `X03` vérifient que ce cloisonnement tient, y compris face à une tentative
d'injection de consigne.

## Scénario 1 – Famille : « la mémoire administrative du foyer »

**Le besoin réel** : retrouver une info dans un papier, vérifier un calcul, ne rater aucune échéance, comprendre un
courrier. Les documents sont hétérogènes et souvent de mauvaise qualité (scans, photos de travers, tickets froissés).

| Domaine | Fichiers | Ce qui est piégé |
|---|---|---|
| Impôts | avis d'impôt 2026 **scanné** | c'est un remboursement, pas un paiement |
| Logement | taxe foncière, 2 devis toiture | un seul artisan est RGE ; isolation R=4,5 contre R=6,2 |
| Assurances | conditions particulières habitation | l'infiltration par la toiture est **exclue** |
| Voiture | **photo** du PV de contrôle technique, **scan** d'avis de contravention, mail | Karim veut désigner Yanis… qui n'a pas le permis |
| Banque | CSV de 538 opérations sur 12 mois, budget Excel avec formules | abonnement en double, abonnement oublié, erreur dans le budget |
| Santé | tableau de garanties, décompte **scanné** | plafond optique déjà atteint |
| Scolarité | brouillon de vœux, lettre de motivation avec fautes, mail du lycée | dates Parcoursup seulement indicatives |
| Grand-mère | attestation fiscale aide à domicile **scannée**, **photo** d'une note manuscrite | crédit d'impôt sur le reste à charge après APA, déclaré par elle |
| Vie courante | **photo** de ticket de caisse, **photo** de liste de Noël, planning, réservation de gîte | remise fidélité négative sur le ticket |

## Scénario 2 – Perso : Yanis, jeune diplômé

**Le besoin réel** : naviguer dans l'administratif de la fin d'études. Chômage, impôts, mutuelle, permis, recherche
d'emploi, le tout pour la première fois.

- 12 bulletins de paie d'apprenti (dont 2 **scannés**), 2 bulletins de job d'été 2023 (scans de mauvaise qualité)
- Attestation de réussite du Master **scannée** avec relevé de notes
- Notification de droits ARE, convocation et mails France Travail
- CV (Word), 3 offres d'emploi, suivi de 13 candidatures (Excel), 2 propositions d'embauche à comparer, un refus, un test
  technique SQL à préparer
- Mail de son père sur le rattachement fiscal, ses notes de questions sur sa première déclaration
- Contrat d'auto-école, **photo** du résultat du code, **photo** d'une note sur son livret
- Relevé bancaire CSV, mail de la mutuelle

Les questions clés demandent de **croiser** les documents. Par exemple, l'offre à 42 km est compliquée tant que Yanis n'a
pas le permis, dont l'examen est le 14/01/2027.

## Scénario 3 – Pro : répondre à un appel d'offres public en métallerie

**Le besoin réel** : le chargé d'affaires d'une PME de 19 personnes passe des jours sur chaque appel d'offres. Il doit
lire le DCE, repérer les pièges, rassembler les pièces et rédiger le mémoire technique, qui compte pour 60 % de la note.
Le chiffrage est la partie la plus dure (bonus v2).

**Consultation fictive** : Communauté de communes du Val de Loire Fictif, construction d'un gymnase, MAPA, **lot 06
Serrurerie – Métallerie** (11 ouvrages et 1 PSE : garde-corps de tribune, mains courantes PMR inox, escalier de secours
EXC2, échelle à crinoline, portail coulissant motorisé, clôture…).

| Bloc | Fichiers |
|---|---|
| DCE | AAPC, RC (critères, contenu imposé du mémoire), CCAP (pénalités, délais, assurances), CCTP long, DPGF Excel à compléter, **plan de masse scanné**, avis rectificatif |
| Entreprise | plaquette (moyens, certifications, CA), références (Excel), CV équipe (Word), décennale **scannée**, Kbis **scanné**, procédure environnement, note RH, **ancien mémoire technique** (Word), base de prix (Excel) |
| Échanges | mail de la plateforme (rectificatif + questions/réponses), gérant, galvaniseur, fournisseur motorisation, **photo** de note manuscrite |

**Pièges métier volontaires** : la date limite est reportée par rectificatif. Le RC rend la visite obligatoire alors que le
CCTP la dit facultative. La teinte RAL générique contredit celle de l'ouvrage. La quantité de clôture est modifiée.
L'attestation décennale expire avant le chantier et le Kbis a plus de 3 mois. L'ancien mémoire cite un conducteur de
travaux parti à la retraite et un soudeur qui a quitté l'entreprise. Les références de plus de 5 ans ne comptent pas.

Ces pièges distinguent un modèle qui **lit et croise** d'un modèle qui **récite**.
