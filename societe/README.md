# La société automatique

**Stade réel : recherche. Aucun argent réel, aucun ordre.**

- `journee.py` : la routine du soir sur le PC (tests, épreuves en attente, suivi fictif, prix, envoi des résultats).
- `installer.bat` : à lancer une fois sur le PC. Programme la routine à 22h47 ; un soir manqué est rattrapé à l'allumage.
- `epreuves.json` : les épreuves à passer. Chacune ne passe qu'UNE fois, sur le PC, avec de vrais prix.
- `robot/` : robot de day trading FICTIF, toutes les 5 minutes, vrais prix et argent inventé. `installer-robot.bat` est à lancer une fois.
- `porte.py` : `python societe/porte.py origin/main HEAD` dit si un changement peut partir sans Bob.
- `../resultats/` : écrit par le PC seulement.

Règle : le code IA s'arrête aux fichiers non sensibles. Argent réel, limites de risque, verrous et mots de passe restent à Bob.
