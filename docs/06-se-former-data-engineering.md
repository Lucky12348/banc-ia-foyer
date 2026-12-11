# 6. Se former au data engineering avec ce projet

Ce banc d'essai est un **vrai projet de données** : des sources hétérogènes, une ingestion, de la qualité de données, un
stockage, des transformations, des métriques, une décision. Voici comment le faire grandir étape par étape, chaque
étape apportant une compétence demandée dans les offres de data engineer junior.

## Feuille de route

| Étape | Ce qu'on construit | Compétences | Livrable portfolio |
|---|---|---|---|
| 1 | Générateurs de données synthétiques (déjà là) | Python, reproductibilité, données de test, RGPD par conception | `generateur/`, `make donnees` |
| 2 | Contrôles de qualité (`tests/verifier_jeu.py`) + CI GitHub Actions | tests, CI/CD | badge CI vert dans le README |
| 3 | **Pipeline d'ingestion** des Dossier IA vers Open WebUI : détection des nouveaux fichiers, OCR des scans, conversion .eml et .xlsx en texte, appel de l'API, journal d'ingestion | ETL, API REST, OCR, idempotence, gestion d'erreurs | schéma d'architecture + script |
| 4 | **Orchestration** du pipeline et du banc (cron, puis Prefect ou Airflow dans un conteneur) | orchestration, planification, reprise sur erreur | DAG + capture d'écran |
| 5 | **Stockage des résultats** du banc dans PostgreSQL ou DuckDB au lieu de JSONL | modélisation, SQL | schéma de tables |
| 6 | **Transformations dbt** : `stg_reponses` → `int_notes` → `mart_comparatif_modeles` | dbt, modélisation en couches, tests dbt | lignage dbt docs |
| 7 | **Tableau de bord** (Metabase, Grafana ou Streamlit) : note par modèle et catégorie, coût, latence | visualisation, restitution | captures dans le README |
| 8 | **Observabilité** : métriques LiteLLM et GPU dans Prometheus/Grafana (déjà dans le homelab ?) | monitoring | tableau de bord GPU |
| 9 | **Fine-tuning** extracteur de bulletins (doc 5) | ML ops léger, évaluation | graphique avant/après |
| 10 | **Rapport de décision** local / hybride / en ligne | esprit de synthèse, communication | `resultats/DECISION.md` |

## Comment le présenter (portfolio de junior)

- Le README raconte une **histoire** : un problème réel (l'administratif d'un foyer et d'une PME), une question (local ou
  cloud ?), une méthode, des résultats chiffrés, une décision.
- Montrer les **compromis** : coût, confidentialité, qualité. C'est ce qui distingue un ingénieur d'un utilisateur
  d'outils.
- Tenir un journal des décisions (`docs/adr/0001-litellm-comme-passerelle.md`, etc.) : une page par choix technique, avec
  le contexte, la décision et les conséquences.
- Rester honnête sur les limites : jeu de données fictif, juge automatique imparfait, petit nombre de questions.
- Mettre en avant la **protection des données** : données 100 % synthétiques, aucune donnée réelle publiée.

## Ressources gratuites conseillées

- *Fundamentals of Data Engineering* (Reis & Housley) : le cadre général du métier.
- La documentation officielle de dbt (tutoriel « jaffle shop »), puis l'appliquer à `resultats/`.
- DataTalksClub **Data Engineering Zoomcamp** (gratuit, en anglais) : Docker, Terraform, orchestration, entrepôt, Spark,
  Kafka.
- Unsloth et Hugging Face pour la partie fine-tuning.
