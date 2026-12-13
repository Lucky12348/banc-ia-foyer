# Pipeline d'ingestion : NAS → texte → Open WebUI

Ce module alimente les bases de connaissances d'Open WebUI à partir des dossiers « Dossier IA » du NAS. C'est la partie
**data engineering** du projet : ingestion incrémentale, extraction multi-formats avec OCR, enrichissement par un LLM,
état et métriques dans Postgres.

```mermaid
flowchart LR
  A[(NAS<br/>Dossier IA)] -->|scan + SHA-256| B{nouveau ou<br/>modifié ?}
  B -->|non| Z[ignoré]
  B -->|oui| C[extraction<br/>pdftotext · Tesseract/vision · openpyxl · docx · csv · eml]
  C --> D[classement LLM<br/>catégorie · date · émetteur · résumé]
  D --> E[Markdown normalisé]
  E --> F[Open WebUI<br/>téléversement + base de connaissances]
  G --> H[fiches Sommaire<br/>échéances · inventaire] --> F
  C & D & F --> G[(Postgres<br/>documents · executions)]
```

## Ce qu'il fait

| Étape | Détail |
|---|---|
| Détection | parcours récursif, empreinte SHA-256 : seuls les fichiers nouveaux ou modifiés sont retraités ; les fichiers supprimés du NAS sont retirés de la base de connaissances |
| Extraction | PDF texte (`pdftotext -layout`, page par page), **OCR automatique** des pages sans couche texte et des images (Tesseract `fra`, ou un modèle vision via LiteLLM), `.xlsx` avec **recalcul des formules simples** quand le classeur n'a jamais été ouvert dans un tableur, `.docx` (titres + tableaux dans l'ordre), `.csv` (séparateur détecté, encodage UTF-8/CP1252), `.eml` (en-têtes, corps texte ou HTML, pièces jointes) |
| Enrichissement | un LLM local classe chaque document (17 catégories), extrait la date, l'émetteur, un résumé et des mots-clés (sortie JSON) |
| Chargement | un fichier Markdown par document, avec un en-tête de métadonnées, téléversé dans la bonne base de connaissances ; les droits d'accès sont ceux de la base |
| Observabilité | table `documents` (statut, méthode, OCR, durée, erreur) et table `executions` (bilan de chaque passage) ; **page d'état** web (port 8099) avec bouton « Synchroniser maintenant », dépense IA lue dans LiteLLM et alerte ntfy au-delà de 80 % du budget |
| OCR hybride | le modèle vision (GPU du PC) quand il est allumé, sinon Tesseract ; les documents lus par Tesseract sont **relus automatiquement** par le modèle vision dès qu'il redevient disponible |
| Sommaires (v0.3) | après chaque passage, deux fiches par base : « Sommaire – échéances » (toutes les dates limites et rendez-vous triés, avec la personne concernée) et « Sommaire – documents » (inventaire par catégorie). Les documents qui en modifient un autre (avis rectificatif, avenant) sont signalés et leurs dates **priment**. Ces fiches donnent au RAG la vue d'ensemble qu'il n'a pas avec de simples extraits |
| Espace pro (v0.4) | **tri virtuel des appels d'offres** : dans un dossier en vrac, le LLM rattache chaque document à sa consultation (« affaire ») et le pipeline crée une base par affaire avec ses sommaires, sans déplacer aucun fichier. Niveaux de confidentialité : `niveau: local` refuse tout modèle en ligne, et un dossier `Confidentiel` n'est **jamais** lu (règle codée en dur, indépendante de la configuration). API `/api/affaires` et `/api/texte` (jeton `PIPELINE_API_TOKEN`) pour l'outil « sous-agents » d'Open WebUI ([../openwebui](../openwebui)) |
| Coût d'un passage | un fichier dont la taille et la date n'ont pas changé n'est même pas relu : un passage toutes les 2 minutes ne coûte presque rien |

## Lancer

```bash
cp sources.exemple.yaml sources.yaml           # puis renseigner les id des bases de connaissances
docker build -t ingestion .
docker run --rm -v /mnt/nas:/mnt/nas:ro -v $PWD/sources.yaml:/config/sources.yaml:ro -v $PWD/data:/data \
  ingestion lancer --sans-owui                 # extraction seule : résultats dans data/textes/
docker run --rm ... ingestion etat             # bilan par source / méthode
```

En production (CT `ia-data` du homelab), il tourne en service Docker Compose à côté de LiteLLM et passe toutes les
2 minutes (`boucle`, page d'état sur http://ia-data:8099).

## Tests

```bash
pip install -r requirements.txt   # + poppler-utils et tesseract-ocr-fra
pytest -q tests                   # chaque document du jeu fictif doit donner du texte exploitable
```

## Pistes d'amélioration (exercices)

- Orchestration avec Dagster ou Airflow (un asset par source, rejouable, avec lignage).
- Comparer Tesseract et le modèle vision sur les 19 documents scannés : taux d'erreur caractère (CER) contre la vérité terrain.
- Tableau de bord des métriques (DuckDB ou Grafana sur la table `executions`).
- Découpage sémantique propre (par article de CCTP, par ligne de relevé) au lieu du découpage par défaut d'Open WebUI.
