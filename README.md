# banc-ia-foyer : IA locale, hybride ou en ligne ?

[![CI](https://github.com/OWNER/banc-ia-foyer/actions/workflows/ci.yml/badge.svg)](../../actions)

Un banc d'essai reproductible pour une question concrète : **pour l'administratif d'une famille et le travail d'une
PME, vaut-il mieux faire tourner l'IA sur son propre matériel (homelab, GPU grand public), passer en hybride, ou tout
confier à une API ?**

> Toutes les données sont **synthétiques** et régénérables : foyer, entreprise, numéros, documents. Rien n'est réel.

## Verdict (décembre 2026)

818 réponses notées, 6 modèles, 2 modes de test, environ 2 € d'API dépensés.

| Modèle | Où | Note /20 | Valeurs exactes | Réponses avec invention | Durée médiane | € / 100 questions |
|---|---|---|---|---|---|---|
| Claude Sonnet | API | **16,8** | 82 % | **6 %** | 9,9 s | 2,53 € |
| Claude Haiku | API | **16,7** | 82 % | 8 % | **6,4 s** | **0,13 €** |
| Qwen3-VL 8B | RTX 5080 16 Go | 12,0 | 57 % | 23 % | 16,5 s | électricité |
| Qwen3 14B | RTX 5080 16 Go | 10,0 | 26 % | 33 % | 10,9 s | électricité |
| Qwen3 14B | RTX 2070 8 Go | 10,0 | 26 % | 34 % | 82,7 s | électricité |
| Qwen3 8B | RTX 2070 8 Go | 9,3 | 30 % | 41 % | 11,5 s | électricité |

- Les modèles locaux tiennent sur l'extraction simple et savent dire « je ne sais pas ». Ils **décrochent** dès qu'il
  faut croiser des documents, calculer, raisonner ou lire un long dossier.
- **Haiku égale presque Sonnet pour 20 fois moins cher** : environ 1 € par mois pour tout le foyer.
- Le RAG (Open WebUI) coûte 3 à 4 points aux bons modèles : c'est la **recherche** qui rate des documents, pas le modèle.
- Le cloisonnement entre utilisateurs a tenu, y compris face à une tentative d'injection.

**Décision : hybride (83 % sur la grille pondérée**, contre 79 % tout en ligne et 61 % tout local). L'API répond aux
questions, le local travaille en coulisses : classement des documents, embeddings, OCR des photos par modèle vision.

→ Analyse complète : [resultats/2026-12-11/ANALYSE.md](resultats/2026-12-11/ANALYSE.md)

## Architecture retenue

```mermaid
flowchart LR
  NAS[(NAS<br/>Dossier IA)] --> PIPE[Pipeline d'ingestion<br/>extraction, OCR, classement]
  PIPE -- photos et scans --> VL[Qwen3-VL 8B<br/>RTX 5080]
  PIPE -- fiches, classement --> Q8[Qwen3 8B<br/>RTX 2070]
  PIPE --> OWUI[Open WebUI<br/>bases + droits par utilisateur]
  OWUI -- embeddings --> EMB[bge-m3]
  U[Famille / perso / pro] --> OWUI
  OWUI --> LLM{LiteLLM<br/>aiguillage, coûts, budget}
  LLM --> HAI[Claude Haiku<br/>par défaut]
  LLM --> SON[Claude Sonnet<br/>usage pro]
  LLM -. repli hors ligne .-> Q8
```

## Les trois scénarios

| Dossier | Persona | Exemples de tâches |
|---|---|---|
| `famille` | le foyer LEFORT (4 personnes + grand-mère) | lire un avis d'impôt scanné, repérer un abonnement en double dans 538 opérations, savoir si l'assurance couvre une infiltration |
| `perso_yanis` | jeune diplômé en data, premier emploi | allocation chômage, comparer deux offres, première déclaration d'impôts, permis de conduire |
| `pro_karim` | chargé d'affaires d'une PME de métallerie | analyser un DCE de marché public, repérer les pièges, rédiger le mémoire technique, chiffrer un poste (bonus) |

## La méthode

| Élément | Contenu |
|---|---|
| **Jeu de données** | 81 documents fictifs et réalistes : scans de travers, photos de tickets, relevé bancaire, tableurs avec formules, courriels, un appel d'offres complet. Pièges volontaires (date reportée par rectificatif, attestation expirée, abonnement en double…). |
| **Questions** | 52 questions avec vérité terrain, en 9 catégories : extraction, OCR, tableurs, croisement, raisonnement, rédaction, pièges, confidentialité, contexte long. |
| **Deux modes** | *Modèle seul* (le script fournit le texte) et *chaîne complète* (Open WebUI avec ses bases, ses comptes et ses droits). On sait ainsi si une erreur vient du modèle ou de la recherche. |
| **Mesures** | Note /20 (juge LLM + grille), valeurs exactes retrouvées (contrôle automatique, sans juge), inventions, latence, jetons, coût. |
| **Décision** | Grille pondérée fixée **avant** les résultats, plus des règles éliminatoires. |

## Reproduire

```bash
pip install -r requirements.txt            # + poppler-utils (pdftoppm, pdftotext)
make donnees && make verifier              # régénère les 81 documents (graines fixes) et contrôle l'intégrité
cp tests/config.exemple.yaml tests/config.yaml
python tests/banc.py lancer --mode contexte --questions OCR --modeles claude-haiku-api
python tests/banc.py noter resultats/<fichier>.jsonl --juge
python tests/banc.py rapport resultats/*_notes.csv
```

Mode d'emploi complet sur un homelab (clés, budget, une file par GPU) : [docs/07-lancer-le-banc.md](docs/07-lancer-le-banc.md).

## Documentation

1. [Scénarios et jeu de données](docs/01-scenarios.md)
2. [Protocole de test et leçons du premier passage](docs/02-protocole.md)
3. [Grille de notation et de décision](docs/03-grille-notation.md)
4. [Coûts : API, abonnements, local (prévus et mesurés)](docs/04-couts-api-abonnements.md)
5. [Le fine-tuning vaut-il le coup ?](docs/05-fine-tuning.md)
6. [Se former au data engineering avec ce projet](docs/06-se-former-data-engineering.md)
7. [Lancer le banc sur un homelab](docs/07-lancer-le-banc.md)
8. [Pipeline d'ingestion NAS → Open WebUI](pipeline/README.md)

## Structure

```
generateur/   fabrique les documents fictifs (reportlab, Pillow, openpyxl, python-docx)
donnees/      les 81 documents, rangés comme les « Dossier IA » du NAS
pipeline/     ingestion incrémentale : extraction multi-formats, OCR, classement LLM, envoi Open WebUI, suivi Postgres
tests/        questions.yaml, vérité terrain, banc.py (lancer / noter / rapport)
resultats/    résultats publiés : notes, synthèses, réponses brutes compressées, analyse
docs/         protocole, grilles, coûts, fine-tuning, parcours d'apprentissage
```

## Compétences mises en œuvre

Génération de données synthétiques · ETL multi-formats et OCR · ingestion incrémentale idempotente · RAG et bases
vectorielles · passerelle LLM et suivi des coûts · évaluation de modèles (LLM juge et métriques objectives) · CI
GitHub Actions · Docker · protection des données dès la conception.

## Suite

- Améliorer la recherche RAG (Top K, recherche hybride, reranker) et relancer les questions ratées.
- Remplacer Tesseract par le modèle vision pour l'OCR des photos.
- Activer un outil de calcul pour les questions sur tableurs.
- Charger les résultats dans Postgres et les modéliser avec dbt (voir [docs/06](docs/06-se-former-data-engineering.md)).

## Licence

MIT pour le code. Les documents générés sont fictifs et librement réutilisables.
