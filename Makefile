# Régénère tout le jeu de données de façon déterministe (graines fixes).
PY ?= python3
.PHONY: donnees verifier propre

donnees: propre
	$(PY) generateur/gen_famille.py donnees tests/verite
	$(PY) generateur/gen_perso.py   donnees tests/verite
	$(PY) generateur/gen_pro.py     donnees tests/verite

verifier:
	$(PY) tests/verifier_jeu.py

propre:
	rm -rf donnees/famille donnees/perso_yanis donnees/pro_karim
