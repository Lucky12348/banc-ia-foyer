# 4. Coûts : API, abonnements ou local ?

> Prix relevés le **10 décembre 2026** sur les pages officielles (liens en bas). Les prix API sont en **dollars par
> million de jetons** (MTok), hors taxes. Ils changent souvent : à revérifier le jour de la décision.

## 4.1 Hypothèse de consommation mensuelle du foyer

| Usage | Requêtes/mois | Jetons entrée / requête (contexte RAG compris) | Jetons sortie / requête | Total entrée | Total sortie |
|---|---|---|---|---|---|
| Famille (4 personnes) | 300 | 4 000 | 500 | 1,2 M | 0,15 M |
| Perso Yanis | 200 | 3 000 | 600 | 0,6 M | 0,12 M |
| Pro Karim (environ 4 AO/mois, DCE en contexte, rédaction) | 200 | 20 000 | 2 000 | 4,0 M | 0,4 M |
| **Total** | **700** | | | **≈ 6 M** | **≈ 0,7 M** |

Le banc d'essai mesurera la vraie consommation (colonnes `jetons_entree` et `jetons_sortie`) : ce tableau sera alors
remplacé par les chiffres réels.

## 4.2 Coût API estimé pour ce volume

| Modèle (API) | Entrée $/MTok | Sortie $/MTok | Coût/mois estimé | Remarque |
|---|---|---|---|---|
| Mistral Small 4 | 0,15 | 0,60 | **≈ 1,3 $** | UE, bon candidat pour le quotidien |
| Mistral Large 3 | 0,50 | 1,50 | ≈ 4 $ | moins cher que Medium d'après la page tarifs : à revérifier |
| Mistral Medium 3.5 | 1,50 | 7,50 | ≈ 14 $ | |
| Claude Haiku 5.5 (requête ≤ 100 k jetons) | 0,10 | 0,50 | **≈ 1 $** | très bon rapport qualité/prix |
| Claude Sonnet 5.5 | 2,00 | 10,00 | ≈ 19 $ (≈ 10 à 12 $ avec cache) | qualité haute, pour le pro |
| Gemini 3.6 Flash | 1,50 | 7,50 | ≈ 14 $ | offre gratuite exclue : données réutilisables |
| Mistral OCR (scans) | 4 $ / 1 000 pages | | ≈ 0,40 $ pour 100 pages | utile si l'OCR local échoue |

**Lecture** : pour un foyer, l'API coûte **entre 1 et 5 € par mois** avec un modèle « small/haiku », et une quinzaine
d'euros seulement si tout le pro passe par un modèle haut de gamme. Le cache de prompt (DCE réutilisé sur plusieurs
questions) divise fortement le coût côté pro.

## 4.3 Abonnements grand public (prix par personne)

| Abonnement | Prix France |
|---|---|
| ChatGPT Go | 8 €/mois (avec publicité) |
| Mistral Le Chat Pro | 17,99 €/mois (page tarifs en euros) |
| Claude Pro | ≈ 21 €/mois (20 $) |
| Google AI Pro | ≈ 21,99 €/mois |
| ChatGPT Plus | 23 €/mois |

**Pourquoi un abonnement colle mal à notre cas** :

1. Le prix est **par personne** : 4 comptes coûtent 70 à 90 €/mois, et partager un compte est contraire aux conditions.
2. Un abonnement **ne se branche pas** sur les Dossier IA du NAS ni sur Open WebUI : il faudrait téléverser les papiers à
   la main, sans cloisonnement.
3. Les données passent par l'interface grand public, où l'usage pour l'entraînement est souvent **activé par défaut**
   (Le Chat : désactivation possible sur Free, Pro et Team).

Un abonnement unique reste pertinent **pour une seule personne** qui veut l'outil le plus puissant au quotidien (par
exemple Karim pour ses mémoires). Il ne remplace pas l'infrastructure familiale.

## 4.4 Coût du local

| Poste | Estimation |
|---|---|
| Mini-PC RTX 2070 allumé 24 h/24 (≈ 40 W au repos, 160 W en charge) | ≈ 30 kWh/mois ≈ **6 €/mois** |
| PC RTX 5080 (≈ 320 W en charge), allumé seulement pendant les tâches lourdes | 1 à 3 €/mois selon l'usage |
| Matériel | déjà acheté (coût marginal nul), mais usure et temps de maintenance |

Le local **n'est pas gratuit** : rien qu'en électricité, le mini-PC coûte plus cher par mois que l'API Mistral Small ou
Claude Haiku pour tout le foyer. Son intérêt est la **confidentialité** et l'**apprentissage**, pas l'économie.

## 4.5 Confidentialité : ce qui part où

| Type de données | Exemples | Recommandation |
|---|---|---|
| Très sensibles | avis d'impôt, fiches de paie, santé, n° de sécurité sociale | **local** de préférence, ou API UE après pseudonymisation |
| Sensibles | budget, relevés, courriers | local ou API avec engagement de non-entraînement (offres API payantes) |
| Professionnelles publiques | DCE (publié par l'acheteur), CCTP | API sans souci |
| Professionnelles confidentielles | prix, base de chiffrage, mémoire avant dépôt | API avec contrat professionnel, ou local |

Points à vérifier dans les CGU **le jour de la souscription** : non-utilisation des données API pour l'entraînement,
durée de conservation, lieu d'hébergement (UE ou US). Mistral héberge dans l'UE. Les offres gratuites (Gemini AI
Studio, etc.) sont exclues pour les données réelles.

## 4.6 Recommandation provisoire (à confirmer par le banc)

**Hybride, avec LiteLLM comme aiguilleur**, pour un budget visé de **5 à 15 €/mois** :

- **Local (2070 ou 5080)** par défaut pour `famille` et `perso` : questions simples, documents sensibles.
- **API économique** (Mistral Small ou Claude Haiku) en repli quand le local échoue : scans, calculs, longs contextes.
- **API haut de gamme** (Claude Sonnet ou Mistral Medium) uniquement pour le `pro` : mémoire technique, analyse de DCE.
- Plafond de dépense configuré dans LiteLLM (`max_budget`) à 20 €/mois, alertes à 50 % et 80 %.

Le banc d'essai dira si le local tient sa place. Si le 8B et le 14B échouent sur l'essentiel des questions OCR, MULTI et
RAIS, l'option « tout en ligne » devient la plus rationnelle, et le local ne reste qu'un terrain d'apprentissage.

## Sources

- [Mistral – tarifs API](https://docs.mistral.ai/models/pricing)
- [Mistral – tarifs Le Chat (EUR)](https://mistral.ai/fr/pricing/?currency=eur)
- [Anthropic – tarifs API Claude](https://platform.claude.com/docs/en/about-claude/pricing)
- [Gemini API – tarifs 2026 (Hashnode)](https://hashnode.com/blog/gemini-api-pricing-2026)
- [Studeria – prix des abonnements IA 2026, mis à jour le 02/12/2026](https://www.studeria.fr/articles-de-blog/prix-abonnements-ia-2026-claude-chatgpt-gemini)

## 4.7 Budget du banc d'essai et comparaison avec un abonnement

**Budget du test : 5 $ de crédit Anthropic.** L'offre gratuite Mistral ne donne plus accès à l'API (erreur 402 « You need a subscription ») : Mistral est donc exclu du banc, sauf abonnement payant. Estimation pour une passe complète en mode
`contexte` (49 questions, environ 160 000 jetons en entrée images comprises et 50 000 en sortie) :

| Modèle | Coût d'une passe | Réglage conseillé |
|---|---|---|
| Claude Haiku | ≈ 0,05 $ | 1 passe contexte + 1 passe rag |
| Claude Sonnet | ≈ 0,80 $ | 1 passe contexte, puis rag sur les questions `pro_karim` seulement |
| Juge automatique (Claude Haiku) | ≈ 0,25 $ pour noter toutes les passes | |
| Mistral Small / Medium | non testé (API payante uniquement) | prix catalogue conservés au 4.2 pour comparaison |
| Modèles locaux | électricité seulement | 3 répétitions |

Total prévu : **environ 2 $**, juge compris. Garde-fous : `--repetitions-api 1` (par défaut), `--budget-eur 4` (arrêt automatique) et le
plafond LiteLLM de 5 $ sur 30 jours.

**Abonnement Claude Pro contre API** : un abonnement ne s'utilise pas par API (Anthropic n'inclut des crédits API que
dans les offres Max, Ultra et Team), donc il ne peut pas alimenter Open WebUI ni le pipeline. Pour le comparer quand
même :

1. Le rapport (`banc.py rapport`) donne pour chaque modèle les **jetons consommés** et le **coût pour 100 questions**.
2. On extrapole au mois avec le volume réel du foyer (tableau 4.1, corrigé par les mesures).
3. Seuil de bascule : si le coût API mensuel projeté avec Claude Sonnet dépasse environ **20 €** (le prix de Claude Pro),
   l'abonnement devient plus rentable **pour un usage manuel par une seule personne**, par exemple Karim qui téléverse
   un DCE dans un projet Claude.
4. Test pratique sans surcoût : poser les questions `R01` à `R14` à la main dans Claude Pro (projet avec les fichiers
   `pro_karim/`), noter avec la même grille et relever le temps passé. On compare ainsi la qualité, l'effort manuel et
   les limites d'usage de l'abonnement avec la version automatisée.

## 4.8 Mesures réelles du premier passage

| Modèle | Jetons entrée / question | Jetons sortie / question | € / 100 questions |
|---|---|---|---|
| Claude Haiku | 3 500 | 2 230 | 0,13 € |
| Claude Sonnet | 3 500 | 2 240 | 2,53 € |

Les questions pro consomment environ 3 fois plus que les questions famille. Projection pour 700 questions par mois :
environ 1 € tout en Haiku, environ 9 € avec Sonnet pour le pro, environ 18 € tout en Sonnet. Coût total du banc :
environ 2 $, juge compris. Détails : [`resultats/2026-12-11/`](../resultats/2026-12-11/ANALYSE.md).
