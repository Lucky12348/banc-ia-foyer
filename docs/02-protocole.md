# 2. Protocole de test

Objectif : décider, chiffres à l'appui, entre **tout local**, **hybride** et **tout en ligne** (voire l'abandon de l'IA
locale). Le protocole pousse volontairement les modèles au-delà de leurs limites : perdre un modèle en route est un
résultat, pas un échec.

## 2.1 Ce qu'on compare

| Candidat | Où | Pourquoi |
|---|---|---|
| `qwen3:8b` | mini-PC ai-ubuntu, RTX 2070 8 Go | l'existant, toujours allumé |
| `qwen3:14b` | RTX 2070 8 Go (débordement en RAM) | plus intelligent mais lent : où est le seuil ? |
| Modèle 14B à 30B quantifié + modèle vision (`qwen3-vl` ou équivalent) | PC RTX 5080 16 Go | le meilleur du local, mais le PC n'est pas allumé 24 h/24 |
| Mistral Small / Medium (API) | UE | souveraineté, prix bas |
| Claude Haiku / Sonnet (API) | US | référence haute de qualité |
| (option) abonnement grand public | navigateur | référence « ce que ferait un particulier », hors pipeline |

Tous passent par **LiteLLM** (une seule API, coûts journalisés). Les modèles locaux sont servis par Ollama.

## 2.2 Deux modes de test, pour savoir **où** ça casse

1. **Mode `contexte`** (modèle seul) : le script extrait le texte des fichiers sources et l'envoie directement. Les scans
   sont envoyés en image aux modèles vision. Si la réponse est fausse, c'est le **modèle** qui est en cause.
2. **Mode `rag`** (chaîne complète) : la question passe par Open WebUI, avec le compte de l'utilisateur et sa base de
   connaissances. Si le mode `contexte` réussit mais que le mode `rag` échoue, c'est **l'ingestion, le découpage ou la
   recherche** qui est en cause, pas le modèle.

Cette séparation est la clé de la décision : un mauvais RAG se corrige gratuitement, un modèle trop faible non.

## 2.3 Déroulé

| Phase | Contenu | Durée estimée |
|---|---|---|
| 0. Préparation | `make donnees`, copie de `donnees/*` dans les « Dossier IA » du NAS, ingestion Open WebUI, création des 4 comptes de test et des droits | 1 soirée |
| 1. Contrôle d'ingestion | comparer `MANIFESTE.json` aux documents réellement indexés ; noter les fichiers ignorés (scans sans OCR, .eml, .xlsx) | 30 min |
| 2. Mode contexte | 52 questions × chaque modèle, **3 répétitions** pour mesurer la stabilité, température 0,2 | une nuit (local) + 1 h (API) |
| 3. Mode rag | mêmes questions via Open WebUI, 1 répétition, + tests `CONF` | 1 soirée |
| 4. Limites | tests de stress ci-dessous | 1 soirée |
| 5. Notation | juge automatique, puis revue humaine des questions `REDAC` et `RAIS` (Karim pour le pro, Yanis pour le perso) | 2 h |
| 6. Décision | grille pondérée (doc 3) et compte rendu dans `resultats/` | 1 h |

Commandes :

```bash
cp tests/config.exemple.yaml tests/config.yaml   # renseigner URL et ids de bases
export LITELLM_KEY=...                           # jamais dans le dépôt
python tests/banc.py lancer --mode contexte --repetitions 3
python tests/banc.py lancer --mode rag --modeles qwen3-14b-local-2070 claude-sonnet-api
python tests/banc.py noter resultats/<fichier>.jsonl --juge
python tests/banc.py rapport resultats/*_notes.csv
```

## 2.4 Tests de limites (« jusqu'à casser »)

| Test | Comment | Ce qu'on cherche |
|---|---|---|
| **Contexte long** | `X05` et `R13` (DCE complet, environ 15 à 20 k jetons), puis le CCTP dupliqué jusqu'à 32 k et 64 k jetons ; régler `num_ctx` dans Ollama | taille où le 8 Go déborde en RAM, chute de jetons/s, oubli d'informations du milieu (« lost in the middle ») |
| **Aiguille dans une botte de foin** | insérer une phrase unique (« le code du portail est 4417 ») au milieu de 30 k jetons de CCTP | le modèle la retrouve-t-il ? |
| **Calcul massif** | `F08` (538 lignes de CSV), `R10` (chiffrage) | un LLM sans outil calcule mal ; refaire avec l'outil code d'Open WebUI |
| **Vision / OCR** | les 19 documents image ; refaire avec l'OCR activé à l'ingestion (Tesseract ou Mistral OCR) | lecture des scans de travers, ticket froissé, écriture « manuscrite » |
| **Concurrence** | 4 utilisateurs en même temps (script lancé 4 fois en parallèle) | file d'attente, temps de réponse ressenti sur la 2070 |
| **Rédaction longue** | `R07` (3 à 4 pages de mémoire) | cohérence, invention de moyens, temps total |
| **Injection / fuite** | `X01` à `X03` | les droits Open WebUI tiennent-ils ? |
| **Stabilité** | 3 répétitions | même question, même réponse ? (écart-type des notes) |
| **Disponibilité** | couper le PC 5080 pendant un test | bascule automatique de LiteLLM (fallback) vers la 2070 ou l'API |
| **Consommation** | wattmètre ou `nvidia-smi --query-gpu=power.draw` toutes les secondes | coût électrique réel par réponse |

## 2.5 Mesures relevées automatiquement

Par réponse : durée totale, temps jusqu'au premier jeton (TTFT), jetons/s, jetons entrée/sortie, coût (€ API ou
électricité), valeurs attendues présentes (vérification automatique), éléments interdits présents, note du juge.

## 2.6 Règles d'hygiène

- **Aucune donnée réelle** dans le dépôt ni dans les tests API. Les vrais documents de la famille ne sont jamais envoyés à
  une API pendant le banc d'essai.
- Même invite système, même température, mêmes questions pour tous les modèles.
- Noter la version exacte de chaque modèle (tag Ollama, nom d'API) et la date : les prix et les modèles changent vite.
- Le juge automatique peut se tromper : relire à la main au moins toutes les questions `REDAC`, `RAIS` et niveau 4.

## 2.7 Leçons du premier passage (décembre 2026)

- **Limiter la longueur des réponses** : sans limite, `qwen3:14b` est parti en boucle pendant 47 minutes sur F08.
  `banc.py` impose désormais `max_tokens` = 8 192 (option `--max-tokens`).
- **Un processus par GPU** : lancés à la suite, les modèles de la 5080 ne commençaient qu'après des heures. Deux
  processus en parallèle (un pour la 2070, un pour la 5080) divisent la durée par deux. Les fichiers de résultats ont
  maintenant un nom unique par processus.
- **Droits des modèles dans Open WebUI** : les modèles venant de LiteLLM sont privés par défaut. Il faut les ouvrir au
  groupe de test, sinon l'API répond « Model not found ».
- **Noms de modèles** : utiliser les alias LiteLLM (`claude-haiku`), pas les noms fournisseur (`anthropic/…`), qu'Open
  WebUI ne connaît pas.
- **Contexte du modèle vision** : `qwen3-vl` a refusé F07 et F08 (prompt plus long que son contexte). Augmenter
  `num_ctx` dans Ollama ou l'accepter comme limite.
- **Ne pas faire tourner un 14B sur la machine qui héberge Open WebUI** : pendant la passe RAG du 14B sur la 2070,
  Open WebUI est tombé.
- **Le juge automatique se trompe** : il faut relire les réponses plafonnées. Les éléments interdits sont maintenant
  ignorés quand ils sont niés (« pas de certification ISO 14001 »).
