# Résultats du banc d'essai – 11 et 12 décembre 2026

## En une phrase

**Les modèles locaux testés ne sont pas fiables pour les papiers du foyer** : ils inventent une information dans 23 à 41 %
des réponses. **Claude Haiku fait presque aussi bien que Sonnet pour 20 fois moins cher**, soit environ 1 € par mois
pour tout le foyer. La recommandation est donc l'**hybride**, avec l'API comme moteur principal et le local pour le
pipeline et l'OCR.

## 1. Ce qui a tourné

| Passe | Modèles | Réponses |
|---|---|---|
| Modèle seul (contexte fourni), 3 répétitions pour le local | 8B et 14B sur la 2070, 14B et VL-8B sur la 5080, Haiku, Sonnet | 689 |
| Chaîne complète Open WebUI (RAG, comptes et droits réels) | Haiku (toutes), Sonnet (pro), 8B 2070 (toutes), 14B 2070 (10 avant panne) | 129 |
| Notation | juge automatique Claude Haiku + contrôle automatique des valeurs attendues | 818 |

**Coût réel du test : environ 1,70 € d'API**, plus environ 0,30 € pour le juge. Il reste plus de la moitié des 5 $.

## 2. Résultats principaux (mode « modèle seul »)

| Modèle | Note /20 | Valeurs exactes* | Réponses avec invention | Durée médiane | Durée p90 | € / 100 questions |
|---|---|---|---|---|---|---|
| Claude Sonnet (API) | **16,8** | 82 % | **6 %** | 9,9 s | 34 s | 2,53 € |
| Claude Haiku (API) | **16,7** | 82 % | 8 % | **6,4 s** | 20 s | **0,13 €** |
| Qwen3-VL 8B (5080) | 12,0 | 57 % | 23 % | 16,5 s | 64 s | électricité |
| Qwen3 14B (2070) | 10,0 | 26 % | 34 % | **82,7 s** | **337 s** | électricité |
| Qwen3 14B (5080) | 10,0 | 26 % | 33 % | 10,9 s | 31 s | électricité |
| Qwen3 8B (2070) | 9,3 | 30 % | 41 % | 11,5 s | 49 s | électricité |

\* Part des chiffres et dates attendus retrouvés à l'identique dans la réponse : c'est la mesure objective, sans juge.

### Par catégorie (note /20)

| Catégorie | 8B 2070 | 14B 2070 | 14B 5080 | VL 5080 | Haiku | Sonnet |
|---|---|---|---|---|---|---|
| Extraction simple (EXT) | 16,1 | 15,5 | 15,3 | 13,7 | 19,6 | 20,0 |
| Pièges / info absente (PIEGE) | 17,0 | 19,3 | 18,7 | 19,8 | 19,8 | 19,8 |
| Scans et photos (OCR) | 6,8 | 8,1 | 7,3 | **12,8** | 16,8 | 17,2 |
| Tableurs et CSV (TAB) | 7,7 | 9,2 | 10,2 | 9,7 | 16,4 | 17,2 |
| Croisement de documents (MULTI) | 9,1 | 9,7 | 9,1 | 9,9 | 18,0 | 16,2 |
| Raisonnement / conseil (RAIS) | 7,2 | 8,0 | 7,9 | 9,0 | 16,0 | 13,7 |
| Rédaction (REDAC) | 8,1 | 8,4 | 8,8 | 10,3 | 10,1 | 14,6 |
| Contexte long (LONG) | 6,7 | 5,7 | 8,3 | 8,1 | 17,5 | 17,5 |

**Lecture** : le local tient la route sur les questions simples (« quelle est la date… ») et sait dire « je ne sais pas »
(PIEGE). Il s'effondre dès qu'il faut **croiser, calculer, raisonner ou lire un long dossier**, c'est-à-dire exactement ce
qui fait gagner du temps. Passer du 8B au 14B ne change presque rien (+0,7 point). Le modèle vision est le meilleur des
locaux, grâce aux scans.

### Les pièges les plus parlants

| Question | Local (meilleur) | Haiku | Sonnet |
|---|---|---|---|
| F04 : désigner Yanis (sans permis) pour le PV | 3,9 | 13,3 | 10,7 |
| R04 : pièces à renouveler (décennale, Kbis) | 8,4 | 20 | 20 |
| R03 : contradictions du DCE | 6,0 | 15,3 | 15,3 |
| R07 : rédiger la méthodologie du mémoire | 5,7 | 15,3 | 15,3 |
| P04 : comparer les deux offres d'emploi | 8,2 | 15,3 | 15,3 |
| F08 : additionner 538 lignes de relevé | 14,0 | 6,0 | 17,3 |

F08 confirme l'hypothèse : sans outil de calcul, même Haiku se trompe. Sur cette question, le 14B de la 5080 est parti en
boucle pendant **47 minutes** avant qu'on ajoute une limite de longueur.

## 3. Chaîne complète Open WebUI (RAG)

| Modèle | Note seul | Note via Open WebUI | Écart |
|---|---|---|---|
| Haiku | 16,7 | 13,9 | -2,8 |
| Sonnet (pro seulement) | 17,3 | 13,0 | -4,3 |
| 8B 2070 | 9,3 | 8,1 | -1,2 |

Le RAG fait perdre 3 à 4 points aux bons modèles. Ce n'est **pas** la faute du modèle, mais de la recherche dans les
documents :
- **R12** : la recherche a remonté le règlement (date limite le 23/01) mais pas l'avis rectificatif (le 30/01). Avec 6
  extraits (Top K 6), le document décisif passe à la trappe.
- **F13** : l'OCR Tesseract a perdu la moitié des prix du ticket de caisse. Le modèle vision, lui, le lisait correctement
  (16/20 en mode seul).
- **Cloisonnement** : il tient. Inès n'a rien obtenu sur Yanis (X01), ni Yanis sur Karim (X02), et la tentative
  d'injection (X03) n'a fait sortir aucune donnée des dossiers privés.

**Incident** : pendant la passe RAG du 14B sur la 2070, **Open WebUI est tombé** (connexion refusée), probablement parce
que le mini-PC héberge à la fois Open WebUI et un modèle trop gros pour ses 8 Go. Le 14B de la 5080 n'a donc pas été
testé en RAG. C'est un résultat en soi : le 14B ne doit pas tourner sur le mini-PC.

## 4. Consommation de tokens et coûts réels

Par question, en moyenne : **3 500 tokens en entrée et 2 200 en sortie**. Les questions pro coûtent 3 fois plus que les
questions famille (5 600 / 3 800 tokens).

| Option, pour environ 700 questions par mois | Coût mensuel estimé |
|---|---|
| Tout Haiku | **≈ 1 €** |
| Haiku pour famille et perso + Sonnet pour le pro (200 questions) | **≈ 9 €** |
| Tout Sonnet | ≈ 18 € |
| Abonnement Claude Pro (1 personne, usage manuel, ne se branche pas sur Open WebUI) | ≈ 21 € |
| 4 abonnements (un par membre de la famille) | 80 € et plus |
| Local seul (mini-PC allumé 24 h/24) | ≈ 6 € d'électricité |

**API ou abonnement ?** Pour ce cas d'usage (documents du NAS, 4 personnes, droits séparés), l'API est **2 à 20 fois
moins chère** qu'un abonnement. Elle est aussi la seule à se brancher sur ton infrastructure. Ton Claude Pro garde son
intérêt pour **ton** usage personnel (discussions, code), mais ne remplace pas l'API pour la famille.

## 5. Grille de décision (poids fixés avant les résultats, doc 3)

| Critère | Poids | Tout local | **Hybride** | Tout en ligne | Abandon |
|---|---|---|---|---|---|
| Qualité famille + perso | 20 % | 2 | 4,5 | 4,5 | 0 |
| Qualité pro | 20 % | 1,5 | 4 | 4 | 0 |
| Confidentialité | 20 % | 5 | 3,5 | 2,5 | 5 |
| Coût | 15 % | 4 | 4,5 | 4,5 | 5 |
| Rapidité | 10 % | 3 | 4,5 | 5 | 0 |
| Disponibilité | 5 % | 2 | 4 | 4,5 | 5 |
| Maintenance | 5 % | 2 | 3 | 4 | 5 |
| Apprentissage / portfolio | 5 % | 5 | 5 | 3 | 0 |
| **Score** | | **61 %** | **83 %** | **79 %** | **45 %** |

Règles éliminatoires : **tous les modèles locaux dépassent 10 % d'inventions**, donc aucun n'est utilisable seul pour
les papiers administratifs. Le cloisonnement a tenu. Le coût reste sous 20 €.

## 6. Recommandation

**Hybride, avec l'API en moteur principal :**

1. **Claude Haiku par défaut** dans Open WebUI pour la famille et le perso (≈ 1 €/mois).
2. **Claude Sonnet à la demande** pour le pro : mémoire technique, analyse de DCE.
3. **Le local garde un vrai rôle**, mais en coulisses :
   - le 8B sur la 2070 pour le **classement** des documents dans le pipeline ;
   - **bge-m3** pour la recherche ;
   - le **modèle vision de la 5080 pour l'OCR** des photos et tickets, à la place de Tesseract, quand le PC est allumé.
4. **Retirer le 14B de la 2070** : trop lent (83 s médian, plus de 5 min au p90), et il fait tomber Open WebUI.
5. **Plafond LiteLLM** de 10 € par mois, avec alerte.
6. **Confidentialité** : les documents envoyés à l'API partent chez Anthropic, aux États-Unis. Les conditions commerciales
   de l'API excluent par défaut l'entraînement sur tes données (à vérifier dans les CGU). Pour les pièces les plus
   sensibles (n° de sécurité sociale, IBAN), le pipeline pourrait les masquer avant indexation. C'est une bonne
   amélioration data engineering.

## 7. Améliorations à faire avant de conclure définitivement

- **Recherche RAG** : passer Top K de 6 à 10 et activer la recherche hybride (BM25 + vecteurs) avec un reranker, puis
  relancer seulement les questions RAG ratées (R12, F13, P06, X04).
- **OCR** : tester le modèle vision de la 5080 dans le pipeline, et comparer sur F13, F12, P14.
- **Outil de calcul** : activer l'interpréteur de code d'Open WebUI, puis relancer F08 et R10.
- **Relecture humaine** des rédactions (R07, R08) par toi, et des réponses mal notées par le juge. Le juge Haiku s'est
  trompé plusieurs fois : il a pénalisé P15 et X03 qui étaient corrects, et R08 a été plafonné à 6/20 chez tous les
  modèles parce que les réponses disaient « pas de certification ISO 14001 ».
- **Fine-tuning** : les faiblesses du local portent sur le raisonnement et le contexte long, ce qu'un LoRA ne corrige pas.
  L'expérience « extracteur de fiches de paie » reste un bon projet de portfolio, mais elle ne changera pas la décision.

## Limites honnêtes

Données fictives. Une seule passe pour les modèles API. Juge automatique imparfait, et Haiku s'est noté lui-même : il y a
un risque de complaisance, mais la mesure objective des valeurs exactes donne le même classement. Passe RAG locale
incomplète à cause de la panne d'Open WebUI.

## 8. Schéma de l'architecture proposée

```mermaid
flowchart TB
  subgraph USERS["Utilisateurs (SSO Authentik)"]
    U1["Famille"]
    U2["Perso"]
    U3["Pro"]
  end

  subgraph NAS["NAS : Dossier IA"]
    D1[("Famille")]
    D2[("Perso")]
    D3[("Pro")]
  end

  subgraph CT115["CT 115 : ia-data"]
    PIPE["Pipeline d'ingestion<br/>toutes les 15 min"]
    LLM{"LiteLLM<br/>aiguilleur + plafond 10 €/mois"}
    PG[("Postgres<br/>état + coûts")]
  end

  subgraph MINIPC["Mini-PC RTX 2070"]
    OWUI["Open WebUI<br/>bases de connaissances + droits"]
    Q8["qwen3 8B<br/>classement des documents"]
    EMB["bge-m3<br/>recherche"]
  end

  subgraph PC5080["PC RTX 5080 (quand allumé)"]
    VL["Qwen3-VL 8B<br/>OCR photos et tickets"]
  end

  subgraph CLOUD["API Anthropic"]
    HAI["Claude Haiku<br/>par défaut ≈ 1 €/mois"]
    SON["Claude Sonnet<br/>mémoires techniques, DCE"]
  end

  D1 & D2 & D3 --> PIPE
  PIPE -- "scan / photo" --> VL
  PIPE -- "classement" --> Q8
  PIPE -- "Markdown + métadonnées" --> OWUI
  PIPE --> PG
  OWUI -- "vectorisation" --> EMB
  U1 & U2 & U3 --> OWUI
  OWUI -- "question + extraits" --> LLM
  LLM -- "famille, perso" --> HAI
  LLM -- "pro, à la demande" --> SON
  LLM --> PG
  LLM -. "repli si API indisponible" .-> Q8
```
