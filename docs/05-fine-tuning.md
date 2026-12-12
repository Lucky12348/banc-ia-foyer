# 5. Le fine-tuning vaut-il le coup ?

## 5.1 Réponse courte

- **Pour « connaître » les papiers du foyer : non.** Le fine-tuning apprend mal les faits (montants, dates) et doit être
  refait à chaque nouveau document. Le RAG (Open WebUI qui va chercher dans les Dossier IA) est le bon outil : il est à
  jour, il cite ses sources, et on peut le vérifier.
- **Pour une tâche répétitive au format stable : oui, et c'est un excellent projet de portfolio.** Le meilleur candidat
  est l'**extraction structurée** : transformer un bulletin de paie, un avis d'impôt ou un DCE en JSON propre. Un petit
  modèle spécialisé (4 à 8 milliards de paramètres) peut y égaler un grand modèle généraliste, plus vite et en local.
- **Pour le style du mémoire technique : peut-être, plus tard.** Il faudrait 100 à 300 exemples de sections de mémoire
  de qualité. AMV n'en a qu'une poignée, et un bon prompt avec 2 ou 3 exemples (few-shot) donne souvent 80 % du résultat.

Décision proposée : **ne pas fine-tuner avant d'avoir les résultats du banc.** Si le banc montre que les modèles locaux
échouent sur l'extraction, lancer l'expérience 5.3. C'est la plus utile au quotidien et la plus formatrice.

## 5.2 Ce que permet le PC RTX 5080 (16 Go, 32 Go RAM, Windows 10 LTSC)

| Technique | Taille de modèle réaliste sur 16 Go | Remarque |
|---|---|---|
| QLoRA (modèle quantifié 4 bits + adaptateurs LoRA) | jusqu'à ~14B, contexte court | un 27B demande environ 24 Go en QLoRA d'après la doc Unsloth : hors de portée |
| LoRA 16 bits | jusqu'à ~4B | |
| Fine-tuning complet | ~1B | sans intérêt ici |

Outils :

- **Unsloth** (Studio ou bibliothèque Python), qui fonctionne sous Windows et exporte en **GGUF** pour Ollama. Pour la
  version Python, passer par **WSL2 Ubuntu** reste le plus fiable. Windows 10 LTSC 2021 (build 19044) prend en charge le
  GPU dans WSL2.
- Les cartes RTX 50 (Blackwell) demandent des versions récentes de CUDA et de PyTorch : installer les dernières versions
  et le pilote NVIDIA à jour. Vérifier `torch.cuda.is_available()` avant tout.
- Ordre de grandeur du jeu d'entraînement (NVIDIA) : **100 à 1 000 paires** question/réponse pour du LoRA.

## 5.3 Expérience proposée : « extracteur de bulletins de paie »

C'est un mini-projet complet de data engineering et de ML, de bout en bout :

1. **Générer des données d'entraînement synthétiques** : adapter `generateur/gen_perso.py` pour produire 1 000 bulletins
   avec des employeurs, conventions, mises en page et montants variés. Comme on les génère, on connaît la vérité
   terrain parfaite (le JSON attendu).
2. **Préparer le jeu** : OCR ou texte → paire (entrée, JSON attendu). Découpage entraînement / validation / test
   (80/10/10). Contrôles de qualité.
3. **Référence** : mesurer `qwen3:8b` sans fine-tuning, avec un bon prompt (exactitude champ par champ, JSON valide ou non).
4. **Entraîner** : QLoRA d'un modèle de 4B ou 8B avec Unsloth sur le 5080 (environ 1 h).
5. **Évaluer** sur le jeu de test **et** sur les vrais bulletins fictifs du dossier (`perso_yanis/paie`), qui n'ont jamais
   servi à l'entraînement.
6. **Déployer** : export GGUF, `ollama create`, branchement dans LiteLLM, et comparaison dans le banc.

Résultat attendu : un graphique « exactitude par champ, avant et après fine-tuning, contre un modèle API », et une
réponse chiffrée à la question « le fine-tuning vaut-il le coup ? ». C'est exactement le genre de preuve qu'un recruteur
aime voir.

## 5.4 Pièges à éviter

- Entraîner sur des données réelles de la famille : **jamais** (risque de mémorisation, et le dépôt est public).
- Évaluer sur les données d'entraînement : toujours garder un jeu de test à part.
- Comparer un modèle fine-tuné à un modèle de base **mal prompté** : la référence doit avoir le meilleur prompt possible.
- Oublier le coût de maintenance : chaque nouvelle version de modèle de base demande de refaire l'entraînement.

## 5.5 Après le premier passage

Les modèles locaux échouent surtout sur le **raisonnement**, le **croisement de documents** et les **contextes longs**.
Un LoRA ne corrige pas ces faiblesses. La décision reste donc de ne pas fine-tuner pour l'usage familial. L'expérience
« extracteur de fiches de paie » (5.3) reste intéressante comme projet de formation : l'extraction simple (EXT) est le
seul domaine où le 8B local approche les modèles API (16 contre 20 sur 20).
