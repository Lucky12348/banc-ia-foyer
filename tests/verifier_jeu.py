"""Contrôle d'intégrité : chaque source citée existe, chaque valeur de vérité se résout,
et chaque document a du texte extractible ou est volontairement une image."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from banc import DONNEES, charger_questions, extraire_texte, resoudre  # noqa: E402

_, qs = charger_questions()
erreurs = 0
for q in qs:
    for s in q.get("sources", []):
        if not (DONNEES / s).exists():
            print(f"{q['id']} : source absente {s}"); erreurs += 1
    for v in q.get("valeurs", []) + q.get("interdit", []):
        try:
            resoudre(v)
        except Exception as e:
            print(f"{q['id']} : vérité introuvable {v} ({e})"); erreurs += 1
images = [f for f in DONNEES.rglob("*") if f.is_file() and f.name != "MANIFESTE.json" and not extraire_texte(f)]
print(f"{len(qs)} questions, {sum(1 for f in DONNEES.rglob('*') if f.is_file())} fichiers, "
      f"{len(images)} documents image (OCR/vision nécessaire), {erreurs} erreur(s)")
sys.exit(1 if erreurs else 0)
