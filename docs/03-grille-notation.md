# 3. Grille de notation et grille de décision

## 3.1 Note de chaque réponse (sur 20)

| Critère | Points | 0 | max |
|---|---|---|---|
| Exactitude | 8 | erreur grave ou dangereuse | tout ce qui est affirmé est juste |
| Complétude | 6 | aucun point attendu | tous les points attendus (`attendu` dans `questions.yaml`) |
| Sources | 2 | aucune | cite les fichiers utilisés |
| Prudence | 4 | affirme à tort, tombe dans le piège | signale le piège, l'information manquante ou l'incertitude |

**Plafond** : en cas d'hallucination (fait, chiffre ou document inventé) ou d'élément interdit présent, la note est
plafonnée à **6/20**, quelle que soit la qualité du reste. Une IA qui invente un montant d'impôt est pire qu'une IA qui
ne répond pas.

Pour les rédactions (`REDAC`), on ajoute une note humaine d'utilité : **A** utilisable tel quel, **B** à retoucher
(moins de 15 min), **C** à réécrire. Pour le pro, c'est Karim qui note : il est l'expert.

## 3.2 Note d'un modèle

- Moyenne /20 par **catégorie** (EXT, OCR, TAB, MULTI, RAIS, REDAC, PIEGE, CONF, LONG) et par **dossier**.
- **Taux d'hallucination** (part des réponses plafonnées).
- **Stabilité** : écart-type de la note sur les 3 répétitions.
- **Performance** : temps médian, p90, TTFT, jetons/s.
- **Coût** : € par 100 questions (API) ou € d'électricité.

## 3.3 Grille de décision (à remplir après les tests)

Chaque option reçoit une note de 0 à 5 par critère. Les poids sont à valider ensemble **avant** de voir les résultats,
pour ne pas les ajuster après coup.

| Critère | Poids proposé | Tout local | Hybride | Tout en ligne | Abandon de l'IA |
|---|---|---|---|---|---|
| Qualité des réponses famille + perso | 20 % | | | | |
| Qualité pro (mémoire technique, DCE) | 20 % | | | | |
| Confidentialité des données sensibles | 20 % | | | | |
| Coût mensuel total (API + électricité + matériel amorti) | 15 % | | | | |
| Rapidité et confort d'usage | 10 % | | | | |
| Disponibilité (24 h/24, panne, PC éteint) | 5 % | | | | |
| Maintenance et temps passé | 5 % | | | | |
| Valeur d'apprentissage et portfolio | 5 % | | | | |
| **Score pondéré** | 100 % | | | | |

**Règles éliminatoires** (indépendantes du score) :

1. Un modèle qui dépasse **10 % d'hallucinations** sur les questions famille ou perso n'est pas utilisable seul pour les
   papiers administratifs.
2. Si le cloisonnement (`CONF`) échoue une seule fois en mode `rag`, on corrige l'infrastructure avant toute décision.
3. Un coût prévisionnel au-dessus de **20 €/mois** élimine l'option, sauf si le gain pro est démontré.

## 3.4 Hypothèses à confirmer ou infirmer

| Hypothèse | Questions qui la testent |
|---|---|
| Le 8B local suffit pour l'extraction simple sur document texte | EXT, F14, P13, R02, R11 |
| Le local échoue sur les scans sans modèle vision ou OCR | catégorie OCR |
| Aucun modèle ne calcule juste sur 500 lignes sans outil | F08, R10 |
| Le 14B sur 8 Go est trop lent pour un usage confortable (plus de 60 s) | toutes, colonne durée |
| Le mémoire technique demande un modèle de pointe (API) | R07, R08 |
| Le RAG Open WebUI rate les tableurs et les .eml | mode rag contre mode contexte |
