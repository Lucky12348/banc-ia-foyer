# Test technique – StartUp Fictive (à rendre avant le 13/12/2026)
Table `commandes(id, client_id, date_cmd, montant_ht, statut)` et `clients(id, nom, ville, date_inscription)`.
1. Écrire la requête SQL donnant, par ville, le chiffre d'affaires HT des commandes livrées en 2026 et le panier moyen.
2. Écrire la requête donnant les clients inscrits depuis plus d'un an sans commande depuis 6 mois.
3. Proposer un modèle en étoile pour analyser les ventes par jour, client et produit.
4. Décrire (10 lignes max) comment rendre idempotent un job Airflow qui charge chaque nuit les commandes de la veille.
