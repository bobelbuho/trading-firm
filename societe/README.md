# La société automatique

**Stade réel : recherche. Aucun argent réel, aucun ordre.**

- `journee.py` : la routine du soir sur le PC (tests, épreuves en attente, suivi fictif, prix, envoi des résultats).
- `installer.bat` : à lancer une fois sur le PC. Programme la routine à 22h47 ; un soir manqué est rattrapé à l'allumage.
- `epreuves.json` : les épreuves à passer. Chacune ne passe qu'UNE fois, sur le PC, avec de vrais prix.
- `robot/` : robot de day trading FICTIF, toutes les 5 minutes, vrais prix et argent inventé. `installer-robot.bat` est à lancer une fois. Panne en cours et nombre de tours ratés dans `../resultats/robot_fictif_panne.json`.
- `robot/mise_a_jour.py` : toutes les 30 minutes, relance la routine du PC si `societe/` a changé sur GitHub. Plus aucun clic nécessaire.
- `robot/usine.py` : essaie tout le catalogue de stratégies sur les prix 2018-2020, sans clic. Un tri, jamais une validation. État, panne et empreintes dans `../resultats/usine_etat.json`, prix du tri dans `prix_tri_*.csv.gz`.
- `porte.py` : `python societe/porte.py origin/main HEAD` dit si un changement peut partir sans Bob.
- `../resultats/` : écrit par le PC seulement.

Règle : le code IA s'arrête aux fichiers non sensibles. Argent réel, limites de risque, verrous et mots de passe restent à Bob.
