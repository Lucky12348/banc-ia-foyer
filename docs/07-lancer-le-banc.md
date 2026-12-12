# 7. Lancer le banc d'essai sur le homelab

Le banc tourne sur une machine du réseau local qui voit LiteLLM et Open WebUI (ici un conteneur Proxmox).
Compter environ 15 min de préparation, une nuit pour les modèles locaux, et environ 2 $ de crédits API.

## 1. Préparer (une fois)

```bash
# sur le CT 115
apt install -y python3-venv poppler-utils unzip
git clone https://github.com/<compte>/banc-ia-foyer.git && cd banc-ia-foyer
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp tests/config.exemple.yaml tests/config.yaml   # puis renseigner URL et ids des bases
```

Clé LiteLLM pour le banc (sur le CT 115) :

```bash
K=$(curl -s localhost:4000/key/generate -H "Authorization: Bearer $LITELLM_MASTER_KEY" -H "Content-Type: application/json" \
  -d '{"key_alias":"banc","max_budget":4}' | python3 -c "import sys,json;print(json.load(sys.stdin)['key'])")
echo "export LITELLM_KEY=$K" > .env; chmod 600 .env; unset K; . ./.env     # .env est ignoré par git
```

## 2. Clés Open WebUI des 4 comptes de test (mode rag)

1. Admin Open WebUI → **Panneau d'administration → Réglages → Général** : activer « Clés API ».
2. **Utilisateurs → Groupes → banc-foyer → Permissions** : autoriser les clés API (si l'option existe dans ta version).
3. Se connecter successivement avec karim@banc.test, nathalie@, yanis@, ines@ → **Paramètres → Compte → Clés API →
   Créer**, puis :

```bash
read -rsp "Cle Karim : " K; echo "export OWUI_KARIM=$K" >> .env; unset K   # idem pour NATHALIE, YANIS, INES
```

4. **Panneau d'administration → Réglages → Modèles** : ouvrir chaque modèle LiteLLM au groupe de test (sinon « Model
   not found »).

Vérifier que chaque compte voit **seulement** ses bases (Karim : Famille + Karim ; Yanis : Famille + Yanis ; Nathalie et
Inès : Famille).

## 3. Lancer (dans l'ordre, pour maîtriser le budget)

```bash
# a) modèles locaux, modèle seul, 3 répétitions, un processus par GPU : à lancer le soir
nohup python -u tests/banc.py lancer --mode contexte --repetitions 3 --modeles qwen3-14b-local-5080 qwen-vl-local-5080 > local5080.log 2>&1 &
nohup python -u tests/banc.py lancer --mode contexte --repetitions 3 --modeles qwen3-8b-local-2070 qwen3-14b-local-2070 > local2070.log 2>&1 &

# b) API, modèle seul, 1 passe (≈ 0,85 $)
python tests/banc.py lancer --mode contexte --modeles claude-haiku-api claude-sonnet-api

# c) chaîne complète Open WebUI : modèles locaux + Haiku
python tests/banc.py lancer --mode rag --modeles qwen3-8b-local-2070 qwen3-14b-local-5080 claude-haiku-api
# d) Sonnet en rag sur le pro seulement (≈ 0,30 $)
python tests/banc.py lancer --mode rag --modeles claude-sonnet-api --questions pro_karim
```

Le PC 5080 doit rester allumé pendant a) et c). Chaque commande affiche le coût API cumulé et s'arrête seule à 4 €.

## 4. Noter et me renvoyer

```bash
for f in resultats/*.jsonl; do python tests/banc.py noter "$f" --juge; done    # juge Claude Haiku ≈ 0,25 $
python tests/banc.py rapport resultats/*_notes.csv > resultats/RAPPORT.md
```

Relire ensuite à la main les rédactions (REDAC) et les réponses plafonnées par le juge, puis remplir la grille de
décision (doc 3).
