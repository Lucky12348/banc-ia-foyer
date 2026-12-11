# banc-ia-foyer : IA locale, hybride ou en ligne ?

[![CI](https://github.com/OWNER/banc-ia-foyer/actions/workflows/ci.yml/badge.svg)](../../actions)

**Question** : pour l'administratif d'une famille et le travail d'une PME, faut-il garder des modèles d'IA **en local**
(homelab, GPU grand public), passer à un mode **hybride**, ou tout confier à des **API en ligne** ?

**Méthode** : un foyer **entièrement fictif** et réaliste (81 documents : scans, photos, tableurs, courriels, PDF), 52
questions avec vérité terrain qui poussent les modèles jusqu'à leurs limites, deux modes de test (modèle seul, chaîne RAG
complète) et une grille de décision pondérée.

> Toutes les données sont **synthétiques** et régénérables. Aucune donnée personnelle réelle n'est publiée.

## Les trois scénarios

| Dossier | Persona | Exemples de tâches |
|---|---|---|
| `famille` | le foyer LEFORT (4 personnes + grand-mère) | lire un avis d'impôt scanné, repérer un abonnement en double dans 538 opérations, savoir si l'assurance couvre une infiltration |
| `perso_yanis` | jeune diplômé en data, premier emploi | allocation chômage, comparer deux offres, première déclaration d'impôts, permis de conduire |
| `pro_karim` | chargé d'affaires d'une PME de métallerie | analyser un DCE de marché public, repérer les pièges, rédiger le mémoire technique, chiffrer un poste (bonus) |

Détails : [docs/01-scenarios.md](docs/01-scenarios.md)

## Architecture testée

```mermaid
flowchart LR
  NAS[(NAS : Dossier IA<br/>famille / perso / pro)] -->|ingestion + OCR| OWUI[Open WebUI<br/>bases de connaissances<br/>+ droits par utilisateur]
  U[Utilisateurs<br/>SSO] --> OWUI
  OWUI --> LLM[LiteLLM<br/>passerelle unique,<br/>coûts, budget, repli]
  LLM --> O1[Ollama<br/>mini-PC RTX 2070 8 Go]
  LLM --> O2[Ollama<br/>PC RTX 5080 16 Go]
  LLM --> API[API en ligne<br/>Mistral, Anthropic…]
  BANC[tests/banc.py] -->|mode rag| OWUI
  BANC -->|mode contexte| LLM
```

## Démarrage

```bash
pip install -r requirements.txt          # + poppler-utils (pdftoppm, pdftotext)
make donnees                              # régénère donnees/ et tests/verite/
make verifier                             # contrôle d'intégrité
cp tests/config.exemple.yaml tests/config.yaml
python tests/banc.py lancer --mode contexte --questions OCR --modeles qwen3-8b-local-2070
python tests/banc.py noter resultats/<fichier>.jsonl --juge
python tests/banc.py rapport resultats/*_notes.csv
```

## Documentation

1. [Scénarios et jeu de données](docs/01-scenarios.md)
2. [Protocole de test](docs/02-protocole.md)
3. [Grille de notation et de décision](docs/03-grille-notation.md)
4. [Coûts : API, abonnements, local](docs/04-couts-api-abonnements.md)
5. [Le fine-tuning vaut-il le coup ?](docs/05-fine-tuning.md)
6. [Se former au data engineering avec ce projet](docs/06-se-former-data-engineering.md)

## Résultats

*À venir : le banc sera lancé quand l'infrastructure (LiteLLM, Ollama sur les deux GPU, ingestion) sera en place.*

## Structure

```
generateur/   scripts Python qui fabriquent les documents fictifs (graines fixes)
donnees/      documents générés, rangés comme les « Dossier IA » du NAS
tests/        questions.yaml, vérité terrain, banc.py (lancer / noter / rapport)
docs/         protocole, grilles, coûts, fine-tuning, parcours d'apprentissage
resultats/    sorties du banc (JSONL, CSV de notes, rapport de décision)
```

## Licence

MIT pour le code. Les documents générés sont fictifs et librement réutilisables.
