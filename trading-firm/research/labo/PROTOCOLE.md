# Protocole du labo — figé le 19/12/2026, AVANT tout calcul de résultat

6 hypothèses testées d'un bloc. Chacune est comparée à « garder un fonds actions US »,
dividendes compris, après frais. Plus on teste d'idées, plus le hasard en fait
réussir une : les probabilités sont donc corrigées (méthode de Holm, 6 essais).

| # | Idée | Pourquoi ça pourrait marcher | Mise au point | Période réservée |
|---|---|---|---|---|
| H1 | Sortir des actions quand l'indice passe sous sa moyenne 200 jours (contrôle mensuel) | Les krachs longs se construisent lentement | 1951-2006 | 2007-2022 (après publication de Faber) |
| H2 | Levier x2 au-dessus de la moyenne 200 jours, liquidités en dessous | Le levier coûte surtout en marché agité, donc sous la moyenne | 1951-10/2015 | 11/2015-2022 (après publication) |
| H3 | Réduire l'exposition quand la volatilité monte, jamais plus de 100 % | La volatilité dure, le gain attendu n'augmente pas autant | 1951-2016 | 2017-2022 |
| H4 | Être investi seulement autour de la fin du mois (dernier jour + 3 premiers) | Salaires et fonds investissent à ces dates | 1951-1988 | 1989-2022 |
| H5 | Suivre la tendance à 12 mois de 8 devises contre le dollar | Banques centrales et entreprises ajustent lentement | 1975-1999 | 2000-12/2026 |
| H6 | Garder les versements de côté et n'investir qu'après une baisse de 10 % | Acheter moins cher | 1951-1990 | 1991-2022 |

## Réussite sur la mise au point (toutes les conditions)
- H1, H3 : Sharpe supérieur à « garder », pire baisse réduite d'au moins 25 %, rendement pas plus de 1 point/an en dessous, p < 0,10.
- H2, H4 : rendement ET Sharpe supérieurs à « garder », p < 0,10.
- H5 : gain net positif, Sharpe d'au moins 0,30, p < 0,10.
- H6 : sur toutes les fenêtres de 10 ans, gagne contre le versement immédiat dans au moins 60 % des cas, médiane positive.

La période réservée n'est ouverte que si la mise au point réussit, une seule fois.
- PROUVÉE : mêmes conditions, avec p corrigée (Holm) < 0,05.
- PROMETTEUSE : mêmes conditions hors p. Pas d'argent dessus, seulement un suivi en démo.
- REJETÉE : sinon.

## Frais
Achat ou vente d'actions 0,05 %. Fonds x2 : 0,45 %/an de frais, emprunt au taux court + 0,60 %.
Devises : 0,03 % par changement, 1,5 %/an de marge de financement. Le différentiel de taux
d'intérêt entre pays n'est PAS disponible et n'est pas compté (limite de H5).

## Limites connues d'avance
Les États-Unis sont un des marchés les plus performants de l'histoire : résultats optimistes
pour un fonds monde. Idées H1 à H4 déjà publiées : la mise au point ne prouve rien seule.
Taux courts 2019-2022 approchés par an (2,1 ; 0,4 ; 0,05 ; 2,0 %). p = bootstrap par blocs
de 21 jours, 2 000 tirages, graine fixe 20261219.

---

# Vague 2 — figée le 19/12/2026, après la vague 1 et AVANT tout calcul de la vague 2

La vague 1 a rejeté ses 6 hypothèses (H3 pour 0,009 point de rendement et H2 pour p = 0,103
contre 0,10 : un seuil manqué est manqué, on ne les repêche pas).

But différent : des positions courtes sur l'indice américain, pour le ROBOT. Le résultat compté
est celui d'un CFD : variation de l'indice, moins financement (taux court + 3 %/an, jours
calendaires), moins 0,03 % par achat et par vente. L'argent non utilisé ne rapporte rien.

| # | Règle (achat seulement) | Raison | Mise au point | Période réservée |
|---|---|---|---|---|
| H7 | Dernier jour de bourse du mois et 3 premiers | Versements de salaires et de fonds. Idée née de H4, dont la période réservée n'a jamais été ouverte | 1951-1988 | 1989-2022 |
| H8 | Indice au-dessus de sa moyenne 200 jours ET 3 baisses de suite : achat, sortie à la 1re hausse ou après 5 jours | Celui qui achète quand les autres doivent vendre est payé pour ce service | 1990-2008 | 2009-2022 |
| H9 | VIX au-dessus de 30 en clôture : achat, gardé 20 jours | La peur fait baisser les prix plus que nécessaire | 1990-2008 | 2009-2022 |

Réussite (mise au point) : gain net positif, Sharpe ≥ 0,40, p < 0,10.
Réserve : PROUVÉE si gain net positif, Sharpe ≥ 0,40 et p corrigée < 0,05, en comptant 19 essais
(10 anciens du projet + 6 de la vague 1 + 3). PROMETTEUSE si tout sauf p. Sinon REJETÉE.

Résultat vague 2 : H7 et H9 REJETÉES, H8 PROMETTEUSE (Sharpe 0,44 en réserve, p corrigée 0,47).
Elle casse avec 2 baisses au lieu de 3 ou des frais x4 (voir casser_h8.py).

---

# Vague 3 — épreuve finale de H8, figée le 19/12/2026 AVANT d'avoir vu ces prix

Hypothèse `trois_baisses_v1`, règle de H8 SANS AUCUN changement.
1. **Étranger** : DAX, CAC 40, FTSE 100, Euro Stoxx 50, Nikkei, à parts égales, de 1990 (ou leur
   début) au 18/12/2026. Réussite si Sharpe net ≥ 0,40, au moins 4 indices sur 5 positifs et p < 0,05.
2. **Récent** : S&P 500 du 01/01/2023 au 18/12/2026. Réussite si gain net positif.
Frais : 0,03 % par achat et par vente, financement 6 %/an (3 % de taux court moyen + 3 % de marge).
Dividendes étrangers non comptés (prudent, sauf DAX qui les inclut).
VALIDÉE pour la DÉMO si 1 et 2 réussissent. PROUVÉE seulement si en plus p corrigée (20 essais) < 0,05.

Résultat vague 3 (27/12/2026, 17h01) : `trois_baisses_v1` REJETÉE. Sharpe étranger 0,324 pour 0,40 requis.
Les autres critères passaient (5 indices sur 5 positifs, p 0,0075, S&P 500 récent +3,37 %/an). On ne la repêche pas.

---

# Vague 5 — tendance crypto, figée le 27/12/2026 AVANT d'avoir ouvert 2023-2026

Hypothèse `tendance_crypto_v1`. Règle et code : `research/labo/tendance_crypto.py`. (La vague 4 du 19/12, dont le code
est perdu, n'a jamais été lancée ; ceci remplace son H12.)

**Idée** : « Catching Crypto Trends » (Zarattini, Pagani, Barbon, avril 2025), Sharpe supérieur à 1,5 annoncé sur 2015-2025.
**Changements par rapport à l'étude, décidés d'avance** : pas de levier ; 10 monnaies fixes, les plus grosses au 31/12/2017,
au lieu d'une rotation sur 20 ; frais de 0,50 % par achat ou vente (petit compte) au lieu de 0,10 %.

**Mise au point, 2018-2022** (prix Coin Metrics, 9 monnaies car IOTA manque), 2 variantes seulement :

| Durées | Sharpe à 0,5 % de frais | Sharpe à 0,9 % | Rendement/an | Pire baisse | Achats et ventes/an |
|---|---|---|---|---|---|
| 5 à 360 jours (étude) | 0,82 | 0,65 | 6,9 % | 15,1 % | 368 % du capital |
| **20 à 360 jours (retenue)** | **0,87** | **0,80** | **7,1 %** | **12,7 %** | **144 % du capital** |

Même exposition gardée constante : Sharpe 0,33. Variante lente retenue car elle paie moins de frais.

**Épreuve unique, sur le PC** : Yahoo, 10 monnaies, 01/01/2023 → 26/12/2026. Réussite si TOUT est vrai :
Sharpe ≥ 0,60 ; pire baisse ≤ 20 % ; p < 0,05 ; gain positif avec 0,90 % de frais ; Sharpe supérieur à la même exposition constante.
Essais n° 21 et 22. VALIDÉE = pour la DÉMO seulement. PROUVÉE si p corrigée (22 essais) < 0,05.
Une monnaie absente ou incomplète annule l'épreuve : écarter une perdante gonflerait le résultat.

**Limites connues d'avance**
- 2023-avril 2025 fait partie de la période de l'étude : seul l'après-publication (depuis mai 2025) est vraiment neuf. Il est affiché, sans être un critère, car trop court.
- p < 0,05 sur 4 ans demande un Sharpe d'environ 0,82 : une vraie stratégie de cette qualité échouerait près d'une fois sur deux.
- L'argent est investi à 6 % en moyenne : le gain annuel est donc faible sans agrandir les positions (décision de Bob).
- Ordre minimum de 5 € chez Kraken, part médiane de 1,2 % par monnaie : il faut environ 430 € pour copier la règle.

---

# Vague 5 bis — tendance crypto sans bitcoin, figée le 27/12/2026 AVANT d'avoir ouvert 2023-2026

`tendance_crypto_v1` est ABANDONNÉE sans avoir été passée, sur objection du Contrôle : les prix 2023-2026 du bitcoin
avaient déjà servi à `btc_momentum_ma_cross` le 23/08/2026. Elle ne doit jamais être inscrite dans `epreuves.json`.

`tendance_crypto_v2` : même règle, mêmes durées, mêmes frais, **9 monnaies sans bitcoin**.
L'éther reste : `PAIRS-COINT-BTC-ETH-001` n'a lu que BTC/USDT (voir son champ `donnees_test`), jamais les prix de l'éther.

Mise au point 2018-2022 sans bitcoin (8 monnaies, IOTA manque), frais 0,5 % : Sharpe 0,76, +6,0 %/an, pire baisse 12,4 % ;
frais 0,9 % : Sharpe 0,70. C'est moins bon qu'avec le bitcoin. Sans bitcoin ni éther, mesuré pour information : Sharpe 0,58.
Ces deux mesures comptent : essais n° 23 et 24. La version retenue l'est pour la raison ci-dessus, pas pour son chiffre.

**Critères : ceux de la vague 5, aucun adouci, et deux exigences de plus**
- gain net positif depuis mai 2025, après la publication de l'étude ;
- p = la plus sévère de deux méthodes (bootstrap par blocs et calcul simple), car le Contrôle juge la première optimiste.

**Ce qui est neuf** : 48 mois jamais ouverts chez nous pour ces 9 monnaies, dont 28 mois déjà dans l'étude copiée et 20 mois vraiment neufs.
**Ce que VALIDÉE veut dire** : autorisée en démo, sans argent. Ce n'est PAS une preuve : la preuve viendra du suivi en direct.
**Limite** : ces monnaies suivent souvent le bitcoin. Savoir qu'il a monté de 2023 à 2025 enlève une part de surprise.

**Reprise du 27/12/2026.** Le passage de 19h29 s'est arrêté pendant le chargement : Yahoo n'a pas l'historique complet d'IOTA.
Aucun résultat de la stratégie n'a été calculé. Ont été vus seulement le premier et le dernier prix de XRP, ETH, BCH, ADA et LTC,
et des prix isolés d'IOTA en cherchant une autre source. Rien n'a été changé à la règle, aux frais ni aux critères.
`validate_tendance_crypto_v2_sources.py` ne remplace que le chargement : Yahoo d'abord, sinon Binance (prix publics en USDT).
IOTA n'est PAS retirée : c'est une grande perdante, l'écarter gonflerait le résultat. Pas de nouvel essai compté : 24.
Les prix IOTA de Binance sont dans une autre devise (USDT) et une autre place que Yahoo : écart attendu faible, non mesuré.

Résultat vague 5 bis (27/12/2026, 19h47) : `tendance_crypto_v2` REJETÉE. Sharpe 0,599 pour 0,60 requis ; p 0,185 pour moins
de 0,05 ; −1,8 % depuis la publication de l'étude (Sharpe −0,20). +4,6 %/an, pire baisse 10,9 %. On ne la repêche pas.

---

# Mesure de faisabilité — offres de rachat allemandes, priorité jusqu'à 100 actions, figée le 28/12/2026 AVANT lecture des cours

**Ce n'est PAS une hypothèse ni une épreuve** : une seule question, « peut-on espérer au moins 30 €/an net avec 650 € ? ».
Si non, la piste est classée. Si oui, elle reste seulement ouverte. Essai n° 25 (mesure principale) ; les lectures annexes ci-dessous
sont affichées avec elle et ne servent pas à choisir une règle.

**Offres** : les 8 trouvées où le document ou le résultat confirme la priorité. SVB 05/2021, MBB 02/2024, edding 06/2024, Aumann 03/2025,
All for One 02/2026, Funkwerk 03/2026, Aumann 06/2026, DEFAMA 11/2026. Liste INCOMPLÈTE et trouvée en cherchant la clause : biais favorable.

**Règle** : achat au premier cours de fin de semaine tombant le premier jour d'acceptation ou après, plus 1 % d'écart ; 650 € au plus,
100 actions au plus, nombre entier ; 3 € de frais d'achat, apport gratuit (Interactive Brokers). On n'achète que si le gain net calculé
avec le prix offert CE JOUR-LÀ est positif. On apporte tout, payé au prix final de l'offre.

**Seuil** : somme des gains de 2024, 2025 et 2026 divisée par 3. Moins de 30 €/an : piste classée.
Cours introuvable : gain « non mesuré », compté 0. **Lectures annexes** : sans les hausses de prix en cours d'offre ; sans la meilleure offre.

**Déjà vu avant cette mesure** (articles de presse) : MBB 94,10 € ; All for One 37,10 € ; Aumann 2026 14,60 €, 15,65 € et 14,80 € ;
Aumann 13,26 € le 02/05/2025 ; SVB 116 € ; moyennes d'avant l'offre d'edding, Funkwerk et Aumann 2025. Ces offres ne pourront plus servir de preuve neuve.

**Résultat (28/12/2026), règle inchangée** : 75,9 €/an pour 30 requis, donc la piste RESTE OUVERTE. Ce n'est ni une validation ni une preuve.
| Offre | Cours d'achat | Payé | Gain net |
|---|---|---|---|
| MBB 2024 | 95,00 | 96,00 | pas d'achat, ne paie pas les frais |
| edding 2024 | 41,40 | 39,00 | pas d'achat, cours au-dessus de l'offre |
| Aumann 2025 | 12,06 | 14,25 | 106,68 € |
| All for One 2026 | 37,30 | 38,60 | 12,76 € |
| Aumann 2026 | 15,00 | 17,80 | 108,30 € |
| DEFAMA 2026 | 18,05 | 18,00 | pas d'achat, cours au-dessus de l'offre |
| Funkwerk 2026, SVB 2021 | non mesuré, pas de cours | | |

Lectures annexes : sans les hausses de prix en cours d'offre, **24,5 €/an, sous le seuil** ; sans la meilleure offre, 39,8.
Calcul ajouté APRÈS avoir vu le résultat : Aumann fait 94 % du gain ; sans cette société, il reste 4,3 €/an.
Hors calcul : impôt français, risque que le cours baisse avant la fin si l'offre est annulée, volumes très faibles (edding : 518 titres la semaine d'achat).
Séries lues (Alpha Vantage, cours de fin de semaine, historique entier reçu) : AAG.DEX, MBB.DEX, DEF.DEX, A1OS.DEX, EDD3.FRK, FEW.FRK.
Ces 6 actions sont donc déjà vues, y compris 2023-2026. Total : 25 essais comptés.

---

# Essais à déclarer — analyse de 22 marchés du 27/12/2026 (inscrit le 29/12/2026, exigé par le Contrôle)

65 schémas sur 22 marchés, soit **1 430 essais**, recherche jusqu'à fin 2012 (cryptos : 2019), confirmation jusqu'à fin 2022. 2023-2026 non ouvert.
S'y ajoutent les variantes de la tendance lente (120/250 jours) : durées 90/180 et 60/250, un jour de retard, frais x3, financement 3 %.
Le nombre exact de variantes essayées n'a pas été noté : c'est donc un minimum.
**Toute hypothèse tirée de cette analyse, tendance lente comprise, corrige ses probabilités pour au moins 1 430 essais EN PLUS du compteur ordinaire.**
Ce compteur ordinaire (25 au 28/12/2026) reste celui des idées qui n'en viennent pas.

---

# Mesure de faisabilité, suite — offres allemandes 2021-2023, figée le 29/12/2026 AVANT lecture des clauses et des cours

Ni hypothèse ni épreuve. Essai n° 26. Même question et même seuil que le 28/12 : moins de 30 €/an net avec 650 €, piste CLASSÉE.

**Liste** : `offres_allemandes_2015_2023.csv`, 59 offres, faite d'après les titres, sans ouvrir un document ni chercher la clause.
- Origine DEAID : toutes les pages de résultats du site pour « Aktienrückkaufangebot » (12 pages), complétées par deux autres recherches.
  Le site ne montre rien avant décembre 2020. Origine presse : moteurs de recherche.
- **2021-2023 : 35 offres, liste systématique. 2015-2020 : 24 offres trouvées par la presse, liste sûrement incomplète.**

**Période jugée : 2021, 2022 et 2023**, la seule où la liste ne dépend pas de ce que la presse a mis en avant. 2015-2020 n'entre pas dans le verdict.
**Règle : celle du 28/12, inchangée** (`petits_porteurs.py`) : seulement les offres dont le document donne la priorité aux petits porteurs ;
premier cours de fin de semaine le jour du début ou dans les 7 jours, plus 1 % ; 650 € et 100 actions au plus (moins si la clause fixe moins) ; 3 € de frais ;
achat seulement si le prix offert ce jour-là paie les frais. Fourchette de prix : le bas compte pour décider, le prix payé pour le gain.
**Seuil** : somme des gains de 2021 à 2023 divisée par 3. Document ou cours introuvable : « non mesuré », compté 0 et affiché.
**Lectures annexes, fixées d'avance** : sans les hausses de prix ; avec 3 % d'écart ; sans la meilleure offre ;
plafond « comme si toutes les offres mesurables avaient la priorité ». Aucune ne change le verdict.

**Déjà vu avant** : prix offerts figurant dans les titres ; hausse du prix d'Elmos 2021 ; SVB 2021 (cours de 116 €, clause connue) ; 3U et audius 2023 (pas de priorité) ;
Westag 11/2021 (pas de priorité) ; Datron 2024 et 2025 (pas de priorité). Aucun cours de ces offres n'a été lu chez Alpha Vantage.

**Résultat (29/12/2026), règle inchangée : 23,0 €/an pour 30 requis. PISTE CLASSÉE selon la règle.** Mesure incomplète, voir plus bas.

Les 35 lignes 2021-2023 font 33 vraies offres : Netfonds était un achat en bourse, et 3U du 08/11/2023 est le résultat de l'offre du 05/10.
17 documents lus ou déjà connus : **4 donnent la priorité** (SVB, Elmos, Hövelrat, Amadeus Fire), 13 non. USU la disait seulement « possible » :
le résultat publié montre 36,96 % pour tout le monde. **Une clause « possible » ne vaut donc rien.**

| Offre avec priorité | Cours d'achat | Payé | Gain net |
|---|---|---|---|
| Elmos 2021 | 34,65 | 39,00 (36,00 au départ) | 69,06 € |
| Amadeus Fire 2023 | 111,80 | 112,50 | pas d'achat, ne paie pas les frais |
| SVB 2021, Hövelrat 2021 | non mesuré, pas de cours | | compté 0 |

Lectures annexes : sans la hausse de prix **5,0 €/an** ; avec 3 % d'écart 18,9 ; sans la meilleure offre 0 ; plafond « priorité partout » 40,9.
**Trous de la mesure**
- 16 documents non lus (adresse trop longue pour l'outil, ou page introuvable). 5 ont un cours : Scout24 aurait donné 24,00 €, KST 5,48 €,
  Bavaria 02/2021, Datron et Advanced Blockchain 0. Les 11 autres n'ont ni document lu ni cours : TLG, capsensixx 11/2021, Beta Systems 2022,
  Westag 02/2022 et 03/2023, Prostep 2022 et 2023, Bavaria 10/2022, Deutsche Balaton 2022, Centrotec 03 et 11/2023.
- Il manque 20,9 € sur trois ans pour atteindre le seuil. SVB au cours de presse de 116 € ferait 11,2 € ; il faudrait alors 9,7 € sur Hövelrat,
  soit un cours d'achat de 6,40 € environ ou moins. **Ces deux cours peuvent donc changer le verdict**, pas le fait que le gain dépend de rares hausses de prix.
Calcul fait APRÈS avoir vu le résultat, 2021 à 2026 ensemble : 49,5 €/an, mais 14,8 sans les hausses de prix ; Elmos et Aumann font 96 % du gain.

Séries lues (Alpha Vantage, historique entier reçu, donc déjà vues y compris 2023-2026) : AAD.DEX, ELG.DEX, G24.DEX, OSP2.DEX, B8A.DEX, DAR.DEX,
KSW.FRK, ABX.DEX. Total : 26 essais comptés, plus les 1 430 de l'analyse des marchés.

---

# Correction du 29/12/2026 — offres allemandes 2021-2023 (exigée par le Contrôle, l'ancien résultat reste écrit plus haut)

**À citer désormais : 29,8 €/an pour 30 requis, dont 11,8 sans la hausse de prix d'Elmos. Classée DE JUSTESSE. Ne plus citer 23,0.**
- **La liste n'était pas « systématique »** : elle oubliait SGT German Private Equity (10/2022, priorité jusqu'à 100 actions, achat 1,75,
  payé 2,00, gain 20,25 €) et Rocket Internet (02/2022, aucune priorité trouvée). D'autres oublis sont possibles.
- **SVB 2021** : cours trouvé, 119,00 le 14/05/2021. Avec 1 % d'écart, pas d'achat : 0 €, et non les 11,2 € espérés.
- Autres lectures corrigées : 24,4 avec 3 % d'écart ; 6,7 sans la meilleure offre.
- Séries de plus déjà vues : SVE.DEX et SGF.FRK. Total inchangé : 26 essais, plus les 1 430.

**Dernier essai de lecture (Scout24 et KST) : aucun des deux documents d'offre n'a été trouvé. La piste reste classée.**
- **KST 2022 — fait contraire, à ne pas cacher** : tous les petits actionnaires ONT été servis en entier. Mais ce fut parce qu'un gros
  actionnaire (Q-Soft) a retiré 45 560 actions après coup. Aucune priorité n'est mentionnée dans les annonces lues.
  La règle ne compte que les offres dont le DOCUMENT donne la priorité : KST compte donc 0. Si on la comptait (5,48 €), on aurait 31,6 €/an.
- **Scout24 2021** : il fallait 7 droits de vente pour vendre 1 action. Avec 650 €, soit 9 actions, on n'en vend qu'une sans acheter d'autres droits.
  Les 24,00 € du plafond supposaient de tout vendre : ils ne sont pas atteignables ainsi.
- Il reste un seul point ouvert, le cours d'Hövelrat. Passer 30 € rouvrirait l'étude, ce ne serait pas une preuve.

---

# Décisions de tri du 29/12/2026 — aucun prix de marché lu, aucun essai de plus

**Tendance lente sur 13 marchés : CLASSÉE pour 650 €.**
- En ETF au comptant, on ne peut pas vendre à découvert : la moitié de la règle disparaît (9 devises et 2 pétroles sur 13 marchés).
- Ordres par an, comptés sur des marchés inventés (`ordres_tendance_lente.py`, hasard pur ; de vraies tendances en feraient sans doute moins) :
  règle complète, revue tous les 5 jours : 95 ; achat seulement, revue mensuelle : 24, dont 12 ventes.
- Au moins cher (achats programmés gratuits, 1 € par vente) : 12 €/an de frais fixes, soit 1,9 % de 650 €.
  La règle COMPLÈTE rapportait environ 18 €/an au rythme 2013-2022, son meilleur, et rien ne dit que l'achat seul en garde autant. Écarts de prix non comptés.
- Réduire à quelques fonds redonne H1 ou `rotation_versements_v1`, déjà rejetées.
- À rouvrir seulement avec environ 5 000 € au comptant (frais fixes à 0,24 %/an) ou 15 000 € en CFD. Ses 1 430 essais restent à déclarer.

**H11 (S&P 500 seulement si VIX < VIX3M) : CLASSÉE sans test.** Une étude de 2019 (Fassas et Hourvouliades, 2010-2017) trouve l'inverse :
quand la courbe est inversée, les gains suivants du S&P 500 sont plutôt PLUS hauts. H11 vendrait donc au mauvais moment.
Limites : une seule étude, sans test hors échantillon, lue par un outil qui résume ; elle porte sur les contrats VIX, pas sur l'indice VIX3M.

---

# Robot de day trading FICTIF — règles figées le 29/12/2026, avant le premier tour

**Suivi en direct, argent inventé.** Ni épreuve ni validation : aucun prix passé n'a été utilisé pour choisir ces règles.
Code : `societe/robot/robot_fictif.py`. BTC et ETH en euros, prix publics de Kraken, achat seulement, sans levier.
Deux règles de plus sont comptées comme essais n° 27 et 28. Une réussite ici ne dispense PAS de l'épreuve unique et du Contrôle.

| Poche (325 €) | Achat | Sortie | Études |
|---|---|---|---|
| `rebond_v1` | heure en baisse de plus de 3 écarts (168 h) | stop à 5 écarts, ou 24 h | pour : Miralles-Quirós 2022, De Nicola 2021 ; contre : Caporale et Plastun 2018 |
| `cassure_v1` | 1re clôture au-dessus du plus haut des 2 premières heures UTC | stop au plus bas de ces 2 h, ou 23 h UTC | Zarattini et Aziz, sur actions ; gain net nul dans la reprise de 2026 sur 5 indices |
| `hasard` (témoin) | tirage au sort, 1 heure sur 48 | comme `rebond_v1` | |
| `garder` (témoin) | moitié BTC, moitié ETH au premier tour | jamais | |

Frais 0,80 % par ordre, achat au prix vendeur, vente au prix acheteur. Risque 0,5 % par trade, 25 % investis au plus.
Plus d'achat après −3 % dans la journée ; tout est vendu à −20 % ; pause d'une règle perdante après 30 trades.
**Jugement** : au moins 90 jours ET 30 trades, gain net positif, et mieux que `hasard`. Alors seulement, épreuve sur prix passés.
**Interdit** : changer une règle en cours de route. Toute amélioration = nouveau nom, nouvelle poche, un essai de plus, une par semaine au plus.
**Attente honnête** : un aller-retour coûte 1,6 %. Sans avantage réel, les deux règles perdent.

**Jugement automatisé (29/12/2026, 23 h, avant lecture de tout résultat).** Le robot calcule lui-même le gain par trade avant et après frais,
et donne un avis. Une exigence de plus que ci-dessus, aucune de moins : solidité t d'au moins 2 pour devenir candidate à l'épreuve.
L'avis « gagne avant frais, perd après » n'autorise qu'une chose : essayer une exécution moins chère, sous un nouveau nom.

---

# Vague 6 — la règle `rebond_v1` du robot, sur prix horaires passés, figée le 29/12/2026 AVANT d'avoir vu ces prix

Hypothèse `rebond_horaire_v1`, essai n° 27 (déjà compté avec le robot). **Seule nouvelle hypothèse de la semaine du 28/12/2026.**
But : une première réponse en un soir au lieu de 90 jours. Script : `research/validate_rebond_horaire.py`, passé une seule fois, sur le PC.

**Règle** : celle du robot, sans aucun réglage (un test vérifie que le signal, le stop et la durée sont identiques). Heure en baisse de plus
de 3 écarts des 168 heures d'avant ; achat à l'ouverture suivante ; stop à 5 écarts ; sortie après 24 h ; une position à la fois par monnaie.
**Prix** : Binance, BTCUSDT et ETHUSDT heure par heure, 01/01/2021 au 28/12/2026. Plus de 0,5 % d'heures absentes annule l'épreuve.
**Frais** : 0,80 % par ordre plus 0,02 % d'écart. Un stop sauté est payé au prix d'ouverture, plus bas.

**Réussite si TOUT est vrai** : au moins 100 trades ; gain net moyen par trade positif ; p < 0,05 (semaines entières tirées ensemble) ;
bat au moins 95 % de 1 000 tirages d'entrées au hasard ; net positif depuis 2023, après la publication de l'étude ; net positif sur chaque monnaie.
PROUVÉE seulement si en plus p corrigée (27 essais) < 0,05. Les lignes « info » ne comptent pas dans le verdict.
VALIDÉE = démo seulement, après relecture du Contrôle. REJETÉE = la règle s'arrête aussi dans le robot, on ne la repêche pas.

**Limites connues d'avance**
- Les prix JOURNALIERS du bitcoin (tendance, 08/2026) et de l'éther (`tendance_crypto_v2`) ont déjà servi. Règle et pas de temps différents, mais ce n'est pas du neuf complet.
- 2021-2022 peut faire partie de la période des études lues ; seul 2023-2026 est sûrement postérieur à leur publication.
- Binance en USDT remplace Kraken en euros. Frais de 1,6 % l'aller-retour : l'échec est l'issue la plus probable.
- Contrôle au hasard pur : 0 réussite sur 40 tirages inventés.

---

# Usine à tri — figée le 29/12/2026 AVANT le premier passage (demande de Bob : au moins 20 stratégies essayées par jour)

**But : aller vite sur le TRI, sans toucher à la preuve.** Code : `societe/robot/usine.py`. 131 stratégies de 18 familles au départ.
- **Prix de tri** : Binance, heure par heure, BTC, ETH, XRP, LTC, ADA, du 01/07/2018 au 31/12/2020. 2021 et la suite ne sont pas téléchargés par l'usine.
- **Candidate** si TOUT est vrai : 50 trades ; net positif sur chaque moitié (07/2018-09/2019 et 10/2019-12/2020) ; p < 0,01 pour le gain
  au-dessus de la même exposition constante. Frais 0,82 % par ordre.
- **Au hasard, environ 1 stratégie sur 100 peut passer ce tri** : une candidate n'est PAS une stratégie validée, ni « gagnante ».
- **Ensuite** : au plus une candidate par semaine va à l'épreuve unique sur 2021 et après, avec règle et critères figés et relecture du Contrôle.
  Si plusieurs, la plus petite p passe d'abord. La p de l'épreuve est corrigée pour toutes les épreuves ouvertes sur cette période.
- **Compteur séparé** : `resultats/usine.csv` garde chaque essai, raté compris. Un essai ne se refait pas et ne s'efface pas.
- **Ajouter des idées** : nouvelles familles ou réglages dans `CATALOGUE`, avant de voir leur résultat. Changer un critère de tri est interdit.
- **Limites** : 5 monnaies encore connues aujourd'hui (biais favorable) ; forte hausse fin 2020 ; achat seulement.
  Les tendances crypto de 20 à 360 jours restent exclues, déjà rejetées.

---

# Vague 6 bis — `rebond_horaire_v2`, corrigée le 29/12/2026 après l'objection du Contrôle, AVANT lecture de tout prix de l'épreuve

`rebond_horaire_v1` est ABANDONNÉE sans avoir été passée : ne jamais l'inscrire. L'objection est acceptée : j'avais écrit « règle fixée sans voir
ces prix horaires » alors que le bitcoin horaire de 08/2024 à 08/2026 avait servi à Turtle Soup. C'est toujours l'hypothèse de la semaine du 28/12.
- **Exclus** : les achats de bitcoin du 01/07/2024 au 31/08/2026 (Turtle Soup horaire, cointégration en 5 minutes).
- **Déclaré** : éther journalier jusqu'à fin 2022 avec une règle « acheter après un choc de baisse » (analyse des 22 marchés, ses 1 430 essais).
- **28 essais**, `cassure_v1` comprise.
- **« Bat 95 % du hasard » n'est plus un critère**, seulement une information : le Contrôle a mesuré qu'il laissait passer 54 % du hasard pur. Tous les autres critères restent.
- Les quatre prix sont gardés dans `resultats/prix_horaires_*.csv.gz` avec leur empreinte.
- **Réserve** : le robot passe toutes les 5 minutes et fera sans doute un peu moins bien que l'épreuve.
- Rien d'autre ne change : règle, frais, période, seuils.

---

# Résultats du 29/12/2026 au soir (passés seuls par le PC, 23h51)

**`rebond_horaire_v2` : REJETÉE.** 787 trades, −1,764 % par trade après frais, p = 1,0, perd sur le bitcoin et sur l'éther, et depuis 2023.
Sans aucun frais, il reste −0,18 % (0,02 % d'écart par ordre compté) : le rebond n'existe pas sous cette forme, des frais plus bas n'y changeraient rien.
On ne la repêche pas. La poche `rebond_v1` du robot n'achète plus ; elle reste affichée.

**Usine, 131 stratégies sur 07/2018-12/2020 : 0 candidate.** Les frais mangent le gain de 80, 32 perdent même sans frais, 5 ne gagnent que sur
une moitié, 9 gagnent sans se distinguer du marché ou de la chance, 5 font trop peu de trades. Ces 9 ne sont PAS des candidates : pas d'épreuve.

---

# Usine : réponse aux points 1, 2 et 5 du Contrôle — écrite le 30/12/2026, AVANT toute épreuve d'une candidate

**Point 5, corrigé** : le catalogue du 29/12 a 16 familles, pas 18. Les 131 stratégies ne changent pas.

**Point 1 : « 2021 et après » n'est pas entièrement neuf.** Prix déjà lus par une règle :
| Prix | Lus par |
|---|---|
| Bitcoin journalier, tout | `btc_momentum_ma_cross` (tendance), Turtle Soup (faux plongeon) |
| Bitcoin horaire, environ 08/2024 à 08/2026 | Turtle Soup |
| Bitcoin et éther horaires, 01/2021 à 28/12/2026 | `rebond_horaire_v2` (achat après une chute) |
| Éther, XRP, LTC, ADA journaliers, 2023 à 26/12/2026 | `tendance_crypto_v2` (tendance) |
| Éther, XRP, LTC, ADA journaliers, jusqu'à fin 2022 | analyse des 22 marchés (séries, tendance, cassures, excès, chocs, calendrier) |

Règle pour toute épreuve d'une candidate : les prix déjà lus par une règle de la MÊME famille sont exclus, les autres sont déclarés. Donc :
- **Tendance et cassure** (`elan`, `moyennes`, `cassure`, `bande_haute`, `macd`, `hausse_brutale`, `volume_et_hausse`, `calme_puis_cassure`) :
  il ne reste presque rien de neuf. Une candidate de ces familles ne pourra être prouvée que par un suivi en direct.
- **Achat après une chute** (`survente`, `bande_basse`, `baisses_de_suite`, `meche_basse`, `volume_et_baisse`, `creux_en_hausse`) :
  seulement XRP, LTC et ADA à partir de 2023.
- **Calendrier** (`heures_du_jour`, `jour_de_semaine`) : quatre monnaies exclues jusqu'à fin 2022.
- **Usage et `suiveuse`** (vague ci-dessous) : aucune règle de cette sorte trouvée dans le dépôt. Prix à déclarer, pas exclus.

**Point 2 : correction de la p.** On multiplie par le compteur ordinaire du projet (28 au 30/12/2026, toutes épreuves comprises), plus 1 pour chaque
épreuve d'une candidate déjà passée ou prévue, celle-ci comprise. Les 1 430 essais s'ajoutent si la famille vient de l'analyse des marchés.
Le nombre d'essais de l'usine est affiché à côté : il a servi à choisir, sur d'autres années.

---

# Usine, vague du 30/12/2026 — 20 stratégies à peu de trades, figées AVANT leur premier passage

**Pourquoi** : la vague du 29/12 perdait par les frais. Ici, une seule décision par semaine (dimanche, 23 h UTC). Critères de tri inchangés.
| Famille | Achat pour la semaine si | Réglages | Étude |
|---|---|---|---|
| `adresses` | les adresses actives (moyenne 7 j) ont grandi de plus de 0 ou 10 % | sur 7, 28 j | Cong et al. ; Shelton 2024 |
| `detenteurs` | les adresses qui possèdent la monnaie grandissent plus vite que leur médiane | 7, 28 j ; médiane 90, 180 j | Cong et al. |
| `valeur` | adresses actives / valeur totale : au-dessus de 50 ou 70 % de son passé | 90, 180 j | Management Science 2024.05875 |
| `usage_devant_prix` | les adresses actives grandissent plus vite que le prix | 28, 56 j | même idée, règle à nous |
| `suiveuse` | les 4 autres montent de plus de 0 ou 5 %, et celle-ci est en retard | 24, 72, 168 h | Guo et al. 2024 |

**Pourquoi quelqu'un paierait ce gain** : l'usage d'un réseau se lit lentement et demande un effort, le prix réagirait donc en retard.
**Contre l'idée** : Shelton trouve que les adresses actives n'annoncent PAS mieux que la moyenne le mois suivant hors échantillon (117 mois, bitcoin).
Cong et al. comparent des centaines de monnaies, acheteuses et vendeuses, sans compter de frais. Nous n'avons que 5 grosses monnaies, à l'achat.
Ces études couvrent 2018-2020 : le tri n'est donc pas une preuve neuve, même réussi.

**Données** : Coin Metrics, fichiers publics sur GitHub, sans clé. La lecture s'arrête à la première ligne de 2021. Le chiffre du jour J sert à partir de J+2.
Regardé avant de figer : le nombre de jours présents et les dates, aucune valeur. Les chiffres sont ceux publiés aujourd'hui : une correction faite après coup ne se voit pas.
**Limites** : licence CC BY-NC, donc non commerciale, à éclaircir avant tout argent réel. Série arrêtée au 23/05/2026 d'après le Contrôle :
une épreuve s'arrêterait là, et un suivi en direct demanderait une autre source. Source en panne : les autres stratégies passent, celles-ci attendent.

**Essai sur des mondes inventés** (`research/labo/puissance_usine.py`) :
| Avantage ajouté à `adresses_28_0`, par semaine tenue | Mondes | Au moins une candidate | La bonne règle trouvée |
|---|---|---|---|
| aucun | 60 | 1 | 0 |
| aucun, marché qui monte | 60 | 1 | 0 |
| 1 % | 40 | 3 | 2 |
| 2 % | 40 | 17 | 13 |
| 3 % | 40 | 31 | 30 |
| 4 % | 40 | 39 | 39 |

Le tri ne voit donc bien que les gros avantages, 3 % par semaine ou plus. Zéro candidate ne prouvera pas que l'usage est inutile.
Total de l'usine après ce passage : 151 essais, 21 familles. Compteur ordinaire inchangé : 28. **Aucune nouvelle hypothèse cette semaine.**

---

# Usine : objection du 9e passage du Contrôle acceptée — écrite le 30/12/2026 au soir

**Ordre des faits, à ne pas cacher** : le Contrôle voulait ce texte AVANT la lecture du résultat des 20 stratégies. Le PC l'a publié à 4h48 et
je l'ai lu avant d'écrire ceci. Résultat : 151 essais, 0 candidate. Ce texte n'en sauve et n'en écarte donc aucune, et aucun critère de tri ne change.

J'avais écrit « aucune règle de cette sorte » pour l'usage et `suiveuse`. C'est faux en pratique : d'après le Contrôle, `valeur` et `usage_devant_prix`
décident comme « le prix a baissé » 80 à 92 % des semaines sur le bitcoin et l'éther, 74 à 83 % sur LTC. Règles pour toute épreuve d'une candidate :
- **`valeur` et `usage_devant_prix`, sur bitcoin, éther et LTC** : traitées comme « achat après une chute » (tableau du 30/12 ci-dessus). Bitcoin et éther
  sont donc exclus, et LTC ne compte qu'à partir de 2023. XRP et ADA : prix déclarés, pas exclus.
- **Jumelle sans donnée d'usage** : la candidate doit gagner plus, après frais, que sa jumelle sur les mêmes semaines et les mêmes monnaies. Sinon elle est rejetée.

| Candidate | Jumelle, qui ne regarde que le prix |
|---|---|
| `valeur_b_q` | même règle, avec le nombre d'adresses remplacé par une constante |
| `usage_devant_prix_n` | achat si le prix a baissé sur n jours |
| `suiveuse_h_s` | achat si les 4 autres ont monté de plus de s sur h heures, sans regarder le retard |

Les jumelles ne passent pas dans l'usine et ne peuvent pas devenir candidates : elles servent seulement de comparaison.

---

# Six idées neuves triées le 30/12/2026 — aucun cours de bourse lu, aucun essai de plus

Filtre : 650 €, et frais fixes sous le tiers du gain espéré. Chiffres venant d'études, lues par un outil qui résume ; aucun n'est mesuré par nous.
| Idée | Qui paierait | Ce que disent les études | Décision |
|---|---|---|---|
| **Retraits forcés allemands**, complément fixé par un tribunal | le gros actionnaire | complément moyen de 10,6 à 25,9 % selon l'année (2022-2026), cas nuls compris | **gardée, à mesurer** |
| Copier les achats des dirigeants | vendeurs moins informés | Allemagne 2002-2007, actions les plus difficiles à arbitrer : 3,27 % en 20 jours, 0,53 % après écart de prix, non significatif | classée : l'écart mange le gain |
| Acheter après une offre en espèces | porteurs pressés | États-Unis 2000-2020 : 1,5 % par opération avant frais ; 18 offres en France en 2025 | classée : 3 € + 1 % d'écart dépassent le tiers du gain |
| Fonds cotés en liquidation | porteurs pressés | États-Unis 1973-2005 : l'écart se réduit de 4,3 points après l'annonce, aucun gain net les jours 2 à 10 ; Royaume-Uni : nombreux échecs | classée : gain petit, durée inconnue |
| Actions sorties d'un indice | fonds obligés de vendre | +5 %/an annoncés ; le fonds réel fait 18,1 %/an contre 21,0 pour le marché (09/2024 à 06/2026) avec 209 lignes | classée : trop de lignes, environ 39 ans pour le prouver |
| Droits de souscription décotés | porteurs qui ne souscrivent pas | 27 pays, 2000-2020 : résultat médian de −2,3 % après 2 % de frais, avec vente à découvert | classée : vente à découvert nécessaire |

Les introductions en bourse ont été regardées aussi : 41 sur 48 sous leur prix d'introduction en juin 2025, et 2 opérations seulement à Paris en 2025.
« Environ 39 ans » : (1,65 x 19 % d'écart au marché / 5 % de gain)², calcul simple.

---

# Mesure de faisabilité — retraits forcés allemands, figée le 30/12/2026 AVANT lecture de tout cours

**Ni hypothèse ni épreuve.** Une seule question : à quel prix ces actions se vendent-elles AUJOURD'HUI par rapport à la compensation ?
Tout en dépend (`retraits_forces.py`) : on paie une surcote tout de suite, le complément n'arrive que des années après. Ce sera l'essai n° 29, compté le jour de la mesure.

**Pourquoi le gain existerait** : la loi (SpruchG, § 13) donne le complément à tous les anciens porteurs, même sans procès de leur part.
**Contre l'idée, connu d'avance**
- Ancienne étude (323 cas, 2002-2011) : le cours dépassait DÉJÀ la compensation d'environ 6,8 % le jour de l'assemblée.
- La Cour fédérale accepte depuis 2023 le cours de bourse comme base : les compléments futurs seront peut-être plus rares. Les 10,6 à 25,9 % viennent surtout de vieux dossiers.
- Durée : 43 mois en moyenne autrefois, mais plus de douze ans pour Generali. Nous n'aurions donc pas de preuve en direct avant des années.
- Avec la surcote ancienne et 2 opérations par an, 650 € tombent à 337 € si le complément met 4 ans, à 166 € s'il met 8 ans.

**Liste, à écrire et à envoyer sur GitHub avant tout cours** : tous les retraits forcés de sociétés cotées dont l'assemblée a eu lieu du 01/03/2023 au 30/09/2026,
avec compensation en espèces et possibilité de complément par un tribunal. Ceux de la loi sur les offres publiques (WpÜG, § 39a) sont exclus : ils évitent cette procédure.
Sources : SpruchZ et VzfK, tous les mois de la période. Aucun cas retiré à cause de son résultat.
**Règle** : premier cours de fin de semaine le jour de l'assemblée ou dans les 7 jours, plus 1 % d'écart ; 3 € d'achat ; 650 € sur une seule action à la fois.
**Surcote** = cours / compensation − 1, en moyenne sur la liste. Complément retenu : 10,6 %, la pire des cinq années connues.
**La piste reste ouverte seulement si TOUT est vrai**, sinon elle est classée :
1. au moins 30 €/an net, avec le nombre d'opérations réellement possibles l'une après l'autre, 2 par an au plus ; argent supposé rendu 6 mois après l'assemblée ;
2. même calcul avec 3 % d'écart : gain encore positif ;
3. complément après 8 ans, sans versement : l'argent disponible ne passe jamais sous 325 € ;
4. un cours trouvé pour au moins deux tiers de la liste.
**Affiché sans changer le verdict** : surcote médiane ; résultat avec le complément moyen de 16,6 % ; chaque cas sans cours.
**Non vérifié** : versement automatique du complément chez un courtier étranger dix ans plus tard, impôt, retenue allemande sur les intérêts.
Rester ouverte ne prouverait rien : une hypothèse demanderait encore des cas passés complets, avec cours et complément final.
Toute action dont un cours est lu devient « déjà vue ». Compteur au 30/12/2026 : 28 essais, plus les 1 430. **Aucune nouvelle hypothèse cette semaine.**

---

# Retraits forcés allemands : objection du Contrôle acceptée, puis piste CLASSÉE — 31/12/2026, aucun cours lu, aucun essai de plus

**1. Les trois défauts signalés au 10e passage sont acceptés.** Le texte figé le 30/12 reste écrit plus haut. Corrections, toutes plus sévères ou neutres :
- **Les 10,6 % viennent de TOUTES les procédures terminées** (contrats de domination, fusions, sorties de bourse), pas des seuls retraits forcés.
  Aucun chiffre propre aux retraits forcés n'a été trouvé. Un retrait sans procédure compte 0. Sans les intérêts, 7,2 %, à afficher à côté.
- **Nombre d'opérations** : la condition 3 se calcule toujours avec 2 opérations par an, quel que soit le nombre d'achats réels. Surcote permise : 2,7 %.
- **Ordre des achats** : date d'assemblée, puis ordre alphabétique si même jour ; un retrait qui tombe pendant qu'un autre est en cours est sauté.
  La surcote moyenne porte sur toute la liste ; celle des seuls achats faits est affichée aussi, et la plus haute des deux est retenue.
- Les quatre conditions ne changent pas.

| Complément, 2 opérations par an | Surcote permise, condition 1 | Surcote permise, condition 3 |
|---|---|---|
| 10,6 % (règle figée) | 6,5 % | 2,7 % |
| 7,2 % (sans les intérêts) | 3,3 % | 2,7 % |
| 0 % | impossible (−3,7 %) | 1,2 % |

**2. Décision : piste classée SANS faire la mesure.** Ce n'est donc pas un échec mesuré : la surcote d'aujourd'hui reste **non mesurée**. Raisons :
- **Même réussie, la mesure ne mènerait à rien avant des années.** Le 30/12, il était écrit qu'une hypothèse demanderait des cas complets, avec cours
  ET complément final. Or la page de la VzfK range encore parmi les procédures « en cours » 25 retraits dont l'assemblée date de 02/2023 à 07/2026.
  Aucun complément définitif n'a été trouvé pour un retrait décidé depuis la décision fédérale de 2023.
- **Les deux seules décisions trouvées pour ces retraits récents donnent 0 €** : EQS Group (assemblée de 2024, Munich, 13/02/2026) et MorphoSys (assemblée
  du 27/08/2024, 68,00 €, Munich, 18/12/2026). Première instance, même tribunal : cela ne fait pas une moyenne.
- **D'autres retraits de 2021 finissent aussi à 0 €** : Agosi (définitif, 01/12/2026), Sachsenmilch (25/08/2026, appel rejeté), HumanOptics (14/07/2026, première instance).
  Pour EQS, Agosi et HumanOptics, le cours de bourse servait de base.
- **Coût de l'attente** : avec 0 % de complément, chaque opération de 650 € perd au moins 9 € sans surcote, 26 € à 2,7 % de surcote.

**Ce qui va dans l'autre sens** : des hausses existent toujours, surtout dans de vieux dossiers : Generali, 107,77 à 130,67 € après douze ans ;
Elektrische Licht- und Kraftanlagen, +12,1 % ; Softship, 11,66 à 14,35 €. Les cas cités ici ont été trouvés en cherchant, ce n'est PAS une fréquence.
**Rouvrir seulement si** au moins 15 retraits décidés depuis 03/2023 ont une décision définitive ET que leur complément moyen, zéros compris, dépasse 10,6 %.
**Déclaré** : aucune série de cours lue. Vus dans des textes : le plus haut d'Agosi avant l'assemblée (172,00 €) et un prix hors bourse de Sachsenmilch.

Compteur inchangé : 28 essais, plus les 1 430 ; usine : 151 stratégies. **Aucune nouvelle hypothèse.**

---

# Usine, vague du 31/12/2026 — 20 stratégies sur le risque, l'attention et les vendeurs forcés, figées AVANT leur premier passage

Une seule décision par semaine (dimanche, 23 h UTC), achat seulement. Critères de tri et frais inchangés. Aucun gain calculé à cette date.
| Famille | Achat pour la semaine si | Réglages | Étude |
|---|---|---|---|
| `periode_calme` | la monnaie bouge peu, comparée à ses 90 derniers jours (rang sous 30 ou 50 %) | sur 7, 28 j | Lee et Wang 2024 |
| `plus_calme_que_les_autres` | elle bouge moins que la moyenne des 4 autres | 3, 7 j | Lee et Wang ; Kaya et Mostowfi 2022 |
| `peu_echangee` | son volume est sous celui des 30 jours d'avant (0 ou 0,5 écart) | 1, 7 j | Garfinkel et coauteurs |
| `sans_gros_bond` | pas de grands sauts vers le haut (asymétrie sous 0 ou −0,5) | 7 j ; 28 j à 0 | Jia, Liu et Yan 2021 |
| `mineurs` | la puissance de calcul remonte (moyenne courte au-dessus de la longue) ; BTC, ETH, LTC | 3/14, 7/14, 7/28 j | Wei et coauteurs 2024 |
| `sorties_des_plateformes` | plus de monnaie quitte les plateformes qu'il n'en arrive, ou plus que d'habitude ; BTC, ETH | 3, 7 j | arXiv 2411.06327 |

**Qui paierait ce gain** : ceux qui paient trop cher les monnaies agitées, à la mode ou « billet de loterie » (quatre premières familles) ;
les vendeurs pressés, mineurs ou déposants, qui font baisser le prix un moment (deux dernières).

**Contre ces idées**
- Lee et Wang : 3,0 à 3,7 % par semaine entre les plus calmes et les plus agitées, mais sur 100 monnaies, avec ventes à découvert et sans frais. Nous en avons 5, à l'achat.
- Jia, Liu et Yan trouvent le signe CONTRAIRE pour l'agitation : plus elle est forte, plus le gain suivant est haut.
- Garfinkel : l'effet est surtout sur un ou deux jours, et disparaît quand la vente à découvert est possible, ce qui est le cas de nos 5 monnaies.
- Wei : la prévision hors échantillon de la puissance de calcul est minuscule (0,02 à 0,84 % des variations), avec 0,044 % de frais au lieu de 0,82 %.
- arXiv 2411.06327 : l'effet est mesuré sur 1 à 6 heures. Il existe pour l'éther, presque pas pour le bitcoin. Rien ne dit qu'il dure une semaine.
- Ces études couvrent en tout ou partie 2018-2020 : une candidate resterait entièrement à prouver.

**Lu avant de figer** : les prix du tri, pour compter les achats, sans calculer aucun gain. Cinq réglages prévus au départ faisaient 20 à 34 trades, donc
ne pouvaient jamais atteindre les 50 exigés (`plus_calme` 28 j, `mineurs` 14/56 et 30/60, `sorties` 28 j deux fois). Remplacés par des réglages plus courts, avant tout gain.
Les 20 retenus font de 52 à 175 trades. Comparés à « le prix a baissé sur 7 jours », la plupart ont peu de lien (environ 40 à 60 % des semaines pareilles).
`peu_echangee` décide un peu comme une baisse sur ADA (60 à 68 %), et `mineurs` comme une hausse sur LTC (60 à 69 % des semaines).
**Exception : `sans_gros_bond` sur 7 jours décide comme « le prix a baissé sur 7 jours » 65 à 73 % des semaines.**

**Règles pour l'épreuve d'une candidate, écrites avant tout résultat**
- `sans_gros_bond_7_*` : traitée comme « achat après une chute » (seulement XRP, LTC et ADA à partir de 2023).
- Les autres : prix déjà lus à déclarer (tableau du 30/12). La taille selon l'agitation a déjà servi dans `tendance_crypto_v2` : à déclarer pour les deux familles de calme.
- **Jumelle à battre après frais**, sur les mêmes semaines et monnaies : `plus_calme_que_les_autres` contre la garde du bitcoin seul (elle le choisit 92 % des semaines) ;
  `sans_gros_bond_n` contre « le prix a baissé sur n jours » ; `mineurs` contre « le prix a monté sur n jours », n étant la moyenne longue ;
  `peu_echangee_n` contre « le prix a baissé sur 7 jours » ; et en plus `periode_calme`, `peu_echangee` et `sorties_des_plateformes` contre la même part d'argent investie en permanence.

**Données** : prix du tri, et Coin Metrics pour la puissance de calcul et les passages par les plateformes, avec un jour entier de retard. Lecture arrêtée à la première
ligne de 2021. Regardé avant de figer : dates et cases vides, puis les seules décisions. Mêmes limites que le 30/12 : licence non commerciale, série arrêtée au
23/05/2026, corrections après coup invisibles. Une monnaie sans la donnée n'est jamais achetée : pour `mineurs` et `sorties`, le gain affiché, moyenne des 5, est donc dilué.

**Essai sur des mondes inventés, agitation par vagues** (`research/labo/puissance_usine_2.py`) :
| Avantage ajouté à `periode_calme_7_50`, par semaine tenue | Mondes | Au moins une candidate | La bonne règle trouvée |
|---|---|---|---|
| aucun | 100 | 1 | 0 |
| aucun, marché qui monte | 100 | 1 | 0 |
| 1 % | 40 | 0 | 0 |
| 2 % | 40 | 1 | 1 |
| 3 % | 40 | 5 | 5 |
| 4 % | 40 | 13 | 13 |

**Le tri voit très mal ce type d'avantage** : même 4 % par semaine est raté deux fois sur trois. Zéro candidate voudra dire « pas d'avantage énorme », pas « idée fausse ».
Ce n'est PAS une raison d'adoucir le tri.

Écarté : « MAX momentum » (acheter après le plus gros jour de hausse), car c'est une tendance, dont les prix récents sont déjà vus ; valeur du marché / prix de revient (MVRV),
car l'étude lue ne compte que 3 trades en onze ans ; nombre de transactions, variante de `adresses`.
Vérifié : avec le nouveau code et les prix publiés par le PC, les 151 anciennes stratégies redonnent exactement les 151 lignes de `usine.csv`.
Total de l'usine après ce passage : 171 essais, 27 familles. Compteur ordinaire inchangé : 28. **Aucune nouvelle hypothèse.**

---

# Cinq ajouts décidés avec Bob le 31/12/2026 à 23h52 (tirés d'un guide anonyme, sans résultat publié)

**Robot fictif : seules les limites de sécurité changent.** Règles d'achat, stops, durées et frais identiques ; ni nouvelle poche ni nouvel essai.
Avant ce changement : 2 trades finis, portefeuille à 649,80 €.
1. Plus d'achat après **−1 %** dans la journée (3 % avant). Tout est vendu à **−5 %** depuis le sommet (20 % avant), et le robot attend Bob.
2. **Limite par famille** : les idées qui se ressemblent (`FAMILLES`) ne peuvent pas perdre plus de 0,5 % du portefeuille en tout si leurs stops sont touchés, frais compris.
   Un prix qui saute sous le stop peut faire perdre plus. Une nouvelle règle doit déclarer sa famille.
3. **Signaux non suivis** : suivis comme trades IMAGINAIRES dans `resultats/robot_fictif_rates.csv`, avec la raison. Ils ne comptent ni dans le portefeuille ni dans le
   jugement, et ne servent jamais à repêcher une règle. Une règle rejetée n'est pas suivie. Heures entières manquées PC éteint : non vues.

**Toute NOUVELLE épreuve** passe en plus `research/labo/controles_evenement.py`. Rien n'est retiré aux critères habituels.
4. **Jumeaux** : battre le même achat fait 24 h plus tard, et 24 h plus tôt si l'événement est connu d'avance (calendrier). Achats qui croisent un autre vrai événement écartés ;
   30 trades au moins par jumeau. **Le guide compte toujours les deux : c'est faux pour un signal de prix**, car le jumeau « plus tôt » contient le mouvement
   qui a créé le signal. Il est alors affiché, pas compté.
5. **Rester positif** en entrant une heure plus tard, et sans les 3 meilleurs trades.

Battre un jumeau n'est PAS une preuve : au hasard, chacun est battu environ une fois sur deux. La p corrigée reste exigée.
Le tri de l'usine et les épreuves passées ne changent pas. **Écarté du guide** : les passages toutes les heures ou 2 heures (limite d'usage), et le test « 12 cas sur 20 », trop facile.

---

# Tri refait avec les frais des contrats perpétuels — figé le 01/01/2027 AVANT de lancer le calcul

**Pourquoi** : 87 stratégies sur 171 gagnaient avant frais et perdaient après, à 0,82 % par ordre. Sur les contrats perpétuels de Kraken ouverts à l'Espace économique
européen, un ordre immédiat coûte 0,05 % au premier palier. Le levier n'est PAS utilisé : une fois l'argent investi, jamais plus.
**Calcul** : `research/labo/tri_contrats.py`. Mêmes 171 décisions, mêmes prix 2018-2020, mêmes critères (50 trades, deux moitiés positives, p < 0,01).
Seuls changent les coûts : 0,07 % par ordre, écart compris, et **15 % par an de financement payé par l'acheteur** (moyenne du bitcoin 2020-2024 d'une étude).
Affichés sans changer l'avis : financement à 0 et 30 %, frais doublés.
**À savoir** : les gains sans frais de ces 171 stratégies étaient déjà lus ; leur p ne l'était pas. Ce sont **171 essais de plus** (342 pour l'usine).
Au hasard, 1 ou 2 candidates sont attendues. Une candidate n'est pas validée. Avec 171 essais, seule une p sous 0,0003 résisterait à la correction.
**Limites** : prix au comptant en guise de prix du contrat ; vrai financement non utilisé, il monte justement quand le marché monte ; tendances de plus de 20 jours toujours exclues.

**Résultat (01/01/2027, `tri_contrats.csv`)** : 108 stratégies sur 171 gagnent après frais, **9 candidates**, contre 0 au comptant. L'ancien calcul est retrouvé à l'identique.
| Famille | Candidates | Plus petite p |
|---|---|---|
| `volume_et_hausse` (volume 3 ou 6 fois la normale et heure en hausse) | 3 | 0,00054 (`_6_72`) |
| `bande_haute` (prix loin au-dessus de sa moyenne) | 5 | 0,00072 (`_72_3`) |
| `calme_puis_cassure` | 1 | 0,0066 (`_72_24`) |

- **Test au hasard, écrit après avoir vu les 9** (`hasard_contrats.py`, 200 mondes, sens de chaque heure tiré au sort) : 0,6 candidate en moyenne, au moins 9 dans 1 monde sur 200,
  p la plus petite aussi basse dans 2 % des mondes. L'effet n'est donc sans doute pas une simple chance SUR 2018-2020.
- **Ce n'est PAS neuf fois une preuve** : c'est une seule idée, « suivre une forte hausse quelques jours ». Aucune p ne passe 0,0003.
- `volume_et_hausse_6_72` : +50,7 % par an additionnés, pire baisse 22,8 points, +24,7 % en 2018 quand garder les 5 monnaies perdait 56,4 %. Plus de la moitié du gain vient d'ADA et XRP.
- **Contre** : idée proche de `tendance_crypto_v2`, rejetée sur 2023-2026 (−1,8 % depuis mai 2025). Une étude trouve qu'un volume anormal annonce des gains plus BAS.
  2018-2020 est ancien. Aucun gain futur ne s'en déduit.

**Suite, figée ici** : l'unique hypothèse de la semaine du 04/01/2027 sera `volume_et_hausse_6_72`, sans aucun réglage, car sa p est la plus petite. Les huit autres n'iront pas à l'épreuve à sa place si elle échoue.
- **Monnaies jamais lues chez nous** : les 15 plus grosses au 31/12/2020 selon un classement daté, hors monnaies stables et hors toutes celles déjà lues dans le dépôt.
  Les monnaies mortes ou effondrées depuis restent dans la liste. Liste écrite et envoyée AVANT tout prix.
- **Période** : 01/01/2021 à la veille de l'épreuve. **Coûts** : 0,07 % par ordre et le VRAI financement heure par heure ; s'il manque, 15 % par an.
- Critères habituels, `controles_evenement.py` (signal de prix : jumeau « après » compté), et gain net positif depuis 2024. Essai n° 29, plus les 342 de l'usine affichés.

---

# Vague 7 — `volume_et_hausse_6_72` : liste des 15 monnaies et derniers détails, écrits le 01/01/2027 AVANT tout prix et avant le code

Complète la « Suite, figée ici » ci-dessus, sans rien adoucir. Unique hypothèse de la semaine du 04/01/2027. **Essai n° 29.** Rien ne peut être passé avant le 04/01/2027.

**Classement daté** : CoinMarketCap, photo du 31/12/2020 (https://coinmarketcap.com/historical/20201231/). Rangs 1 à 20 écrits sur la page ; la suite est
l'ordre d'apparition, lu par un outil qui résume. Le 21e au 26e peuvent donc être mal placés entre eux, mais les six sont dans la liste : leur ordre ne change rien.

| Décision | Monnaies, dans l'ordre du classement |
|---|---|
| **Gardées, 15** | DOT, BNB, LINK, BSV, XMR, EOS, TRX, THETA, XTZ, UNI, LEO, ATOM, CRO, CEL, VET |
| Écartées, déjà lues par une règle chez nous | BTC, ETH, XRP, LTC, BCH, ADA, XLM, XEM (plus loin : DASH, IOTA) |
| Écartées, monnaies stables | USDT, USDC (plus loin : DAI) |
| Écartée, copie du bitcoin | WBTC : son prix EST celui du bitcoin, déjà lu |

- **Première non retenue** : Filecoin, puis Aave et Neo. La photo de la veille donne les mêmes 15 ; celle du 27/12 aurait mis Neo à la place d'Uniswap.
- **BNB** : ses prix journaliers sont téléchargés dans `prix.zip` par la collecte, mais aucune règle ne les a lus. Même lecture que celle du Contrôle le 27/12 pour XRP
  (« seulement téléchargé, sans calcul de résultat »). Solana est dans le même cas, mais hors du classement.
- **Monnaies sans contrat** : une monnaie ne s'achète que pendant que son contrat perpétuel en USDT existe dans l'archive de Binance. LEO, CRO, CEL et BSV n'en avaient
  probablement pas au départ. Elles restent dans la liste, comptent 0 trade sans contrat, et ne sont **jamais remplacées**. CEL s'est effondrée en 2022 : sans contrat,
  sa chute ne se verra pas, c'est un biais favorable à garder en tête. Contrat retiré : position vendue au dernier prix connu, frais comptés ; pas de suite sous un autre nom.
- **Attendues dès 2021**, sinon l'épreuve s'annule : DOT, BNB, LINK, XMR, EOS, TRX, THETA, XTZ, UNI, ATOM, VET (contrats de 2020, de mémoire, non vérifié).

**Règle, inchangée** : `usine.volume_et_hausse(d, 6, 72)`. Heure en hausse, volume supérieur à 6 fois la moyenne des 168 heures d'avant ; achat à l'ouverture suivante ;
vente 72 heures après le DERNIER signal. Un trade = du premier achat à la vente. 15 poches égales, jamais plus que l'argent de la poche, donc pas de levier.

**Prix** : contrats perpétuels USDT de Binance, heure par heure (`data.binance.vision`), décembre 2020 pour le démarrage, achats du 01/01/2021 au 31/12/2026.
Fin au 31/12 et non « la veille de l'épreuve » : le financement n'est publié que par mois entier.
**Secours** : si l'archive ne répond pas dès le premier fichier, TOUTES les monnaies passent sur les prix au comptant de `data-api.binance.vision`, avec 15 %/an de financement.
Jamais un mélange des deux. Une panne en cours de route, un trou de mois ou plus de 0,5 % d'heures absentes annule l'épreuve, sans rien consommer.
**Coûts** : 0,07 % par ordre ; financement réel de Binance (toutes les 8 heures ou moins) payé ou reçu si la position est tenue à cette heure ; 15 %/an là où il manque.

**Réussite si TOUT est vrai**
1. au moins 100 trades ;
2. gain net moyen par trade positif ;
3. p < 0,05, la plus sévère de deux méthodes : semaines de trades tirées ensemble (vague 6), et gain au-dessus de la même exposition constante (tri de l'usine) ;
4. gain net moyen positif pour les achats faits depuis le 01/01/2024 ;
5. encore positif avec des frais doublés (0,14 %) ;
6. encore positif sans la monnaie qui rapporte le plus ;
7. pire baisse du portefeuille des 15 poches : 20 % au plus ;
8. les trois contrôles de `controles_evenement.py` : bat le même achat 24 h plus tard, positif une heure plus tard, positif sans les 3 meilleurs trades.
   Un événement = le début d'un trade ; le jumeau garde la durée du vrai trade.

Statistiquement prouvée seulement si p x 29 < 0,05 ; p x 371 (avec les 342 essais de l'usine) est affichée à côté. VALIDÉE = démo seulement, après relecture du Contrôle.
REJETÉE = pas de repêchage, et aucune des huit autres candidates du tri ne prend sa place.

**Ce qui joue contre, écrit avant le résultat**
- Garfinkel et coauteurs (356 monnaies de Binance, 08/2018-12/2021) : un volume anormal annonce un lendemain plus BAS, −0,50 % par jour entre extrêmes.
  Effet nul quand la vente à découvert est possible, ce qui est le cas sur ces contrats : au mieux, pas d'aide.
- Document CERGE-EI n° 730 (2017-2022) : retour en arrière à court terme, mais moins fort quand le volume est élevé. Va un peu dans notre sens, sans prouver un gain.
- Les 15 monnaies suivent souvent le bitcoin, dont la hausse 2023-2025 est connue. Prix neufs, mais pas une surprise complète.
- Binance remplace Kraken : 11 des 15 monnaies ont un contrat Kraken pour l'Espace économique européen (ni BSV, EOS, LEO, CEL). Accès réel d'un Français : non confirmé.
- **650 €** : environ 43 € par poche. Tailles minimales de Kraken de 0,01 BNB ou XMR à 10 CRO : jouable à première vue, valeur en euros non calculée pour ne lire aucun prix.

**Prix non publiés** : les conditions de Binance ne permettent pas de les redistribuer. Le PC garde les fichiers dans `journal/` ; `resultats/` ne reçoit que
l'empreinte de chaque série et la liste des trades (dates, durée, gain).

**Code écrit le 01/01/2027, après l'envoi de la liste** : `research/validate_volume_et_hausse_6_72.py`. Il refuse de tourner avant le 04/01/2027. Aucun prix lu.
Un trade est compté comme un vrai contrat : financement sur la valeur du moment, frais sur l'achat et sur la vente.

**Essai sur prix INVENTÉS** (`puissance_volume_et_hausse.py`, 400 mondes par ligne, 11 monnaies liées au même marché, financement 15 %/an, environ 490 trades)
| Monde | L'épreuve dit oui |
|---|---|
| Hasard, marché plat | 2,5 % |
| Hasard, marché qui monte de 60 % par an | 3,5 % |
| Hasard, marché qui monte quand il s'agite | 5,0 % |
| Vrai avantage de 1 % sur les 72 h | 49 % |
| Vrai avantage de 2 % / 3 % / 5 % | 93 % / 99 % / 100 % |

- **Une réussite peut donc rester un coup de chance**, jusqu'à 1 fois sur 20 : c'est pour cela que la p corrigée et le suivi en démo restent exigés.
- **Un échec ne prouvera pas qu'un petit avantage de 1 % n'existe pas.** Il ne sera pas repêché pour autant.
- Le gain moyen par trade est positif même au hasard (+0,26 % en marché plat) : une monnaie agitée monte un peu plus en % qu'elle ne baisse. Ne jamais citer ce chiffre seul.
- **Non vérifié d'ici** : la vraie archive de Binance (accès refusé depuis le cloud), ses colonnes de financement et le nombre réel de trades.

---

# Usine : objection du 11e passage du Contrôle acceptée — écrite le 01/01/2027

**`sorties_des_plateformes`** : pour compter ces sorties, il faut savoir quelles adresses appartiennent aux plateformes. Cette liste s'allonge et l'historique est alors
recalculé : le passé affiché peut contenir ce que personne ne savait à l'époque. Le retard d'un jour ne corrige PAS ce défaut. Effet sur les décisions : non mesuré.
Une candidate de cette famille ne va en épreuve qu'avec des données gardées telles qu'elles étaient connues à l'époque. Sinon, seul un suivi en direct peut la juger.

**À savoir** : le Contrôle voulait ce texte avant la lecture des 20 résultats ; ils étaient déjà lus (essais 152 à 171). Sans effet : 0 candidate parmi les 20,
au comptant comme avec les frais des contrats. Usine au comptant : 171 essais, 0 candidate.

---

# Tendance lente 120/250 jours — LISTE des marchés, écrite le 01/01/2027 au soir AVANT tout prix. Ce n'est PAS encore une hypothèse

Prévue au plus tôt la semaine du 11/01/2027. Aucune série de prix lue, aucun essai compté ce soir. Liste : `tendance_lente_marches.csv`. Calculs : `jouable_tendance_lente.py`.
Le classement du 29/12/2026 pour 650 € est rouvert parce que la taille minimale a changé, pas la règle.

**Comment la liste est faite** : tous les marchés de `prix.zip` (90 séries), moins ceux-ci. Aucun choix d'après un prix ou un gain.
| Retirés | Pourquoi |
|---|---|
| Or, argent | Or : tendance, Turtle Soup, horaire. Argent : deux ans récents lus par la cointégration, et il suit l'or |
| Toutes les devises | H5 (tendance 12 mois jusqu'en 12/2026), euro et livre lus aussi par d'autres règles |
| S&P 500, Nasdaq, Dow, Russell, fonds d'actions US | S&P 500 lu jusqu'au 18/12/2026 ; les autres sont presque le même marché |
| DAX, CAC 40, FTSE 100, Euro Stoxx 50, Nikkei | Lus jusqu'au 18/12/2026 par `trois_baisses_v1`, qui contient un filtre de tendance à 200 jours |
| IBEX, AEX | Leurs plus grosses sociétés sont dans l'Euro Stoxx 50 |
| Crypto | Tendance déjà rejetée |
| VIX, taux en %, paniers (DBC, EEM, EFA, monde), crédit et immobilier US | Pas achetables tels quels, ou doublons d'un marché déjà compté |

**Gardés, 16** : pétrole WTI, gaz, cuivre, platine, maïs, blé, soja, obligations d'État US, Hong Kong, Australie, Canada, Brésil, Inde, Corée, Taïwan, Suisse.
Aucun remplacement ni retrait après lecture d'un prix. Un fonds introuvable annule l'épreuve ; il n'est pas remplacé.

**Prix : des FONDS réels, pas les séries `=F` de Yahoo.** Ces séries collent un contrat au suivant sans correction : chaque changement crée un faux gain ou une fausse perte
que personne n'a touché. Mesure trouvée pour le contrat S&P 500 (ES=F), 2023-2026 : +97,2 % affichés, +70,2 % corrigés. Pire ailleurs : de 2006 à 2012, l'écart entre la hausse
du prix et le vrai résultat du contrat est d'environ 11 points par an sur le pétrole, 9 sur le maïs, 39 sur le gaz (Main et coauteurs).
Fonds : USO, UNG, CPER, PPLT, CORN, WEAT, SOYB, TLT, EWH, EWA, EWC, EWZ, INDA, EWY, EWT, EWL, dividendes compris. Ils portent déjà le coût de renouvellement et leurs frais.
Le résultat publié du 27/12/2026 utilisait le pétrole au comptant : il a le même genre de défaut.

**À ne pas appeler « jamais vu »**
- Pétrole et gaz : lus par l'analyse du 27/12 jusqu'à fin 2022. Cuivre : 80 % anciens lus par `trend_vol_multi_v1`. Obligations : le fonds voisin IEF lu jusqu'à fin 2018.
  Ces quatre marchés ne comptent qu'à partir de 2023.
- **Niveaux récents connus sans règle** : les notes sur l'or d'automne 2026 citent le pétrole, le platine et les taux américains (30 ans au plus haut depuis 24 ans, donc obligations en baisse).
  L'épreuve devra rester positive SANS ces trois marchés.
- H10 (tendance sur 11 fonds, vague 4) est écrite « aucun résultat réel » ; son code n'est pas sur GitHub et la liste des 11 fonds n'est pas connue. Non vérifiable.

**Jouable avec 650 € ?** La liste Kraken pour l'Espace économique européen contient cinq de ces marchés, en très petites tailles : WTI (0,1 baril), gaz (1 MMBtu), cuivre (1 livre),
Corée (EWY) et Brésil (EWZ, 0,01 part). À cinq marchés, une position ferait environ 24 à 59 €, avec des agitations supposées. À seize, 7 à 27 €.
Les onze autres ne sont pas dans cette liste. Accès réel d'un particulier français : NON CONFIRMÉ.
Donc **condition exigée** : gain net positif aussi sur ces cinq marchés seuls. Sinon, une réussite serait injouable.

**L'épreuve sur 2023-2026 seulement ne peut presque rien prouver** (approximation normale, p < 0,05 d'un seul côté)
| Vrai Sharpe net | Chance de réussir sur 4 ans | Sur 14 ans |
|---|---|---|
| 0,56 (notre meilleure période, 2013-2022) | 30 % | 67 % |
| 0,28 (la moitié) | 14 % | 28 % |
| 0,06 (étude ci-dessous, 2009-2022) | 6 % | 8 % |

**Proposition, à juger par le Contrôle AVANT le code** : juger sur 2013-2026 les douze marchés qu'aucune règle n'a lus sur cette période, et sur 2023-2026 les quatre autres.
Exiger EN PLUS un gain net positif sur 2023-2026 seul. Réserve : la règle a été choisie sur d'autres marchés pendant 2013-2022, et les marchés bougent en partie ensemble ;
seul 2023-2026 est neuf dans le temps. Si le Contrôle refuse, l'épreuve reste sur 2023-2026 et un échec ne voudra presque rien dire.
Dans les deux cas, « statistiquement prouvée » est hors d'atteinte : avec au moins 1 460 essais, il faudrait un Sharpe de 1,06 sur 14 ans, 1,99 sur 4 ans.

**Ce qui joue contre, écrit avant tout prix**
- Goulding, Harvey et Mazzoleni (43 contrats) : tendance à 12 mois, Sharpe 1,07 de 1990 à 2008 mais **0,06 de 2009 à 2022**, AVANT frais. Notre 0,56 sur 13 marchés est bien plus haut : suspect.
- Le financement mange le gain : la même règle passait de 0,56 à 0,31 quand il montait de 1,5 à 3 % par an. À 5 %, il coûterait environ 1,6 % du capital par an sur seize marchés (agitations supposées).
- À l'inverse, sur cinq ans, un gérant fictif très lent (500 jours) fait mieux que l'indice des fonds de tendance, Sharpe 0,75 contre 0,38 (CFA Institute, résultat simulé).
- **Même réussie, le gain serait petit** : 18 €/an sur 650 € dans notre meilleure période. Ce n'est pas une prévision.

**Reste à figer avec le code** : coût (taux court plus marge ; IG affiche 3 % par an sur les matières premières ; financement de Kraken sur ces marchés non trouvé), critères chiffrés, source de secours,
fonds de tendance affiché à côté. Règle 120/250, revue tous les 5 jours, taille à risque égal : inchangées. Numéro d'essai : le suivant au moment du dépôt, plus les 1 430.

Sources : [ES=F](https://marketparquet.com/guides/free-es-mes-futures-historical-data), [Main et coauteurs](https://farmdoc.illinois.edu/assets/meetings/nccc134/conf_2013/pdf/Main_Irwin_Sanders_Smith_NCCC-134_2013.pdf),
[Goulding, Harvey et Mazzoleni](https://people.duke.edu/~charvey/Research/Published_Papers/P167_Breaking_bad_trends.pdf), [CFA Institute](https://rpc.cfainstitute.org/blogs/enterprising-investor/2026/decoding-cta-allocations-by-trend-horizon),
[Kraken, contrats EEE](https://support.kraken.com/articles/perpetual-contract-specifications-for-clients-in-the-eea), [IG, financement](https://ig.com/ie/markets/commodities/commodities-cfd-costs-and-details). Pages lues par un outil qui résume.

---

# Rythme accéléré — règle écrite le 02/01/2027 à la demande de Bob, AVANT toute épreuve de janvier

Bob juge une épreuve par semaine trop lente. La limite « une nouvelle hypothèse par semaine » est remplacée, pour toutes les épreuves déposées à partir d'aujourd'hui.

**Pourquoi la limite existait** : plus on essaie d'idées, plus le hasard en fait passer une. Quatre épreuves par mois à p < 0,05 laissaient jusqu'à 20 % de risque par mois d'en accepter une mauvaise.
**Nouvelle règle** : plus d'épreuves, chacune plus sévère.
| Janvier 2027 | Nombre | p exigée | Risque additionné |
|---|---|---|---|
| `volume_et_hausse_6_72` (essai 29), critères déjà figés, INCHANGÉS | 1 | < 0,05 | 5 % |
| Nouvelles épreuves | 10 au plus | **< 0,01** | 10 % |
| Total | 11 au plus | | 15 % au plus, contre 20 % avant |

- Ce risque suppose que chaque p est juste. Dans un marché qui monte quand il s'agite, le Contrôle a mesuré 6 % au lieu de 5 : il peut exiger plus.
- Chaque mois suivant : 10 épreuves au plus, p < 0,01. Une place non utilisée n'est pas reportée. Une épreuve annulée par une panne de prix, sans verdict, ne prend pas de place.
- Aucune limite par jour ni par semaine : dès que le Contrôle accepte une épreuve, elle peut passer.
- **Tout le reste est inchangé** : règle et critères écrits avant les prix, prix déjà vus déclarés, frais et financement, `controles_evenement.py` pour les signaux, relecture et veto du Contrôle,
  passage unique, aucun repêchage, compteur d'essais, p corrigée affichée, VALIDÉE = démo seulement.
- **Pas deux variantes de la même idée dans un mois.** Les huit autres candidates du tri du 01/01 restent exclues : elles ne remplacent pas `volume_et_hausse_6_72`.
- Deux épreuves sur les mêmes prix ne sont permises que si les deux sont figées et envoyées avant que la première ait lu ces prix.
- L'usine garde son compteur à part et ses critères de tri.

**Prix de la vitesse** : avec p < 0,01, un petit avantage réel sera plus souvent refusé. Viser d'abord les idées à beaucoup d'événements, donc mesurables.
**Objectif de Bob** : une stratégie qui passe avant le 31/01/2027. C'est un but de travail, pas une raison d'adoucir un critère. « Aucune n'a passé » reste une réponse possible.

---

# Vague 8 — grande épreuve de janvier : 60 stratégies la même nuit, figée le 02/01/2027 AVANT tout prix

Bob demande un test final toutes les 2 heures. Des épreuves séparées sur les mêmes prix useraient ces prix une par une. Mieux : toutes les stratégies prêtes passent ENSEMBLE,
avec une seule correction du hasard. Code : `research/validate_grande_epreuve_2027_01.py`. Essai n° 30. Elle prend **5 des 10 places** de janvier (risque de 5 %).

**Stratégies** : les 60 du `CATALOGUE` qui gagnent après frais sur les deux moitiés de 2018-2020 (`tri_contrats.csv`, 50 trades au moins), sans aucun réglage.
Exclues : `volume_et_hausse` (essai 29, jugée à part) et les règles qui demandent des données d'usage ou de réseau.
**Changement déclaré** : le 01/01, il était écrit que les huit autres candidates du tri ne remplaceraient pas `volume_et_hausse_6_72` si elle échouait. Elles sont ici examinées en même temps,
corrigées pour 60, et figées avant qu'un seul prix de ces monnaies soit lu par l'une des deux épreuves. Ce n'est permis QUE si ce texte est envoyé avant la lecture. Le Contrôle peut s'y opposer.
**Prix et coûts** : ceux de la vague 7 (15 monnaies, contrats, vrai financement, 0,07 % par ordre). Pas avant le 05/01/2027 ; un mois de décembre incomplet annule l'épreuve sans rien consommer.

**Examen, 2021-2025. Il faut TOUT**
1. au moins 100 trades ; 2. gain net positif ; 3. **p < 0,05 pour les 60 ensemble** : chance qu'au moins une stratégie sans valeur batte autant la même exposition constante (semaines tirées par blocs de 4) ;
4. positif avec frais doublés ; 5. positif sans la meilleure monnaie ; 6. positif avec une heure de retard ; 7. positif sans les 3 meilleures semaines ;
8. taille réduite jusqu'à ce que la pire baisse passée soit de 20 % : il doit rester au moins 10 % par an. Jamais de levier.
**Confirmation, année 2026** (idée de Bob), calculée pour les seules reçues à l'examen : gain net positif, positif avec frais doublés, et mieux que la même exposition constante.
REJETÉE = pas de repêchage. REÇUE = suivi fictif seulement.

**Essai sur prix INVENTÉS** (`puissance_grande_epreuve.py`)
| Monde | Au moins une reçue |
|---|---|
| Hasard, marché plat / +60 % par an / hausse par vagues | p jamais franchie : 0 sur 40 / 40 / 70 |
| Vraie tendance faible | 0 sur 40 (ancien critère 8) |
| Vraie tendance moyenne / forte | 6 sur 16 / 14 sur 16 |
Le critère 8 a été changé au vu de ces mondes inventés : l'ancien (« pire baisse 20 % au plus » à pleine taille) refusait 11 des 13 mondes à tendance moyenne dont la p passait. Une petite vraie tendance sera presque toujours ratée.

# Suivi fictif : l'année cachée remplace les 90 jours — décision du 02/01/2027, demandée par Bob

90 jours en direct prouvent peu : trop peu de trades. Une année entière jamais lue prouve davantage. Pour une stratégie REÇUE et acceptée par le Contrôle, le suivi fictif en direct ne sert plus
à prouver le gain mais à vérifier l'EXÉCUTION : **14 jours et 10 trades au moins**, mêmes décisions que le calcul, coût réel par ordre au plus égal à 0,14 %, aucune panne qui laisse une position ouverte sans surveillance.
Sinon, le suivi continue. L'argent réel reste une décision de Bob, avec 50 € au plus au départ et sans levier. `cassure_v1`, jamais passée en épreuve, garde 90 jours et 30 trades.

# Outil de prévision — écrit le 02/01/2027, prix 2018-2020 seulement

`research/labo/prevision.py` donne la chance que le prix soit plus haut dans 1, 24 ou 72 heures. Il apprend sur le passé et prévoit le trimestre suivant. 6 essais de laboratoire, aucun réglage après lecture.
| Horizon 1 h, arbres | Prévisions | Réussite | Gain net par trade (0,14 % de frais) |
|---|---|---|---|
| toutes | 87 475 | 55,0 % | −0,106 % |
| confiance d'au moins 60 % | 14 504 | 61,3 % | −0,049 % |
| confiance d'au moins 80 % | 0 | | |
À 24 h : 55,0 %, puis 56,9 % (1 301 prévisions). À 72 h : 52,5 %. Une confiance de 80 % ne sort que 14 fois à 24 h (78,6 %) : trop peu pour conclure.
- **80 % de réussite n'est PAS un critère** : viser +1 % en risquant −4 %, achats au hasard, réussit 76,5 % du temps et perd 0,31 % par trade. Critère : gain après frais, et chance annoncée égale à la chance observée.
- **Doute principal** : l'avantage à 1 h peut venir de l'aller-retour entre prix d'achat et de vente, invendable en vrai. Les minutes trancheront : mêmes prévisions, entrée 0, 1 et 5 minutes plus tard.
- **Minutes** : `societe/robot/minutes.py` télécharge sur le PC les archives 1 minute de Binance (5 monnaies 2018-2020 d'abord, puis 20 monnaies depuis 2021, STOCKÉES sans être lues ; 8 Go au plus).
  Six scores prévus d'avance (1 et 24 h, entrée à 0, 1 et 5 minutes, avec et sans les minutes), dans `resultats/prevision_minutes.csv`. Aucun n'est une validation.

---

# Vague 8, version 2 — mêmes règles, sans attendre décembre. Écrit le 02/01/2027, AVANT tout prix

`validate_grande_epreuve_2027_01_v2.py` remplace la version 1, **ABANDONNÉE sans avoir été passée : ne jamais l'inscrire**. Les fichiers de décembre ne sortent que vers le 04/01.
Examen du 01/01/2021 au 30/11/2025 ; année cachée du 01/12/2025 au 30/11/2026, douze mois pleins. Stratégies, frais, critères et essai n° 30 : inchangés.
Elle ne calcule pas les trades de `volume_et_hausse_6_72`, qui garde ses dates et passera à partir du 05/01.

# Vague 9 — l'outil de prévision devient une stratégie. Figé le 02/01/2027 AVANT tout prix des 15 monnaies. Essai n° 31

**Mise au point, 2018-2020, 5 monnaies** (`prevision_tenir.py`, 12 essais, tous publiés dans le .csv ; avec les 6 de `prevision.py` : **18 essais à déclarer**).
Idée : ne payer des frais que quand l'avis change vraiment. Entrée à 60 % de chance, sortie quand la chance repasse 50 %.
| Version, achat et vente | 2019 | 2020 | Pire baisse | p | Frais doublés, 2 ans |
|---|---|---|---|---|---|
| 4 h, seuil 60 % | +53,2 % | +162,5 % | 34,5 points | 0,00002 | +45,2 % |
| 12 h, seuil 60 % | +94,7 % | +145,6 % | 53,1 points | 0,00018 | +112,6 % |
Gains additionnés, sans réinvestir, poches pleines. Les seuils à 55 % et l'horizon de 1 h sont nettement moins bons : la réussite dépend de ces réglages.
**Recherche de triche** : vrais prix dont le sens de chaque heure est tiré au sort, 24 mondes. Moyenne −23,5 % (4 h) et −27,8 % (12 h) ; p < 0,01 dans 1 cas sur 48. Aucune donnée du futur trouvée.

**Épreuve** : `research/validate_prevision_2027_01.py`. Les 15 monnaies de la vague 7, mêmes dates que la vague 8 version 2, 0,07 % par ordre, vrai financement payé ou reçu.
Les deux versions ci-dessus, sans réglage, choisies pour leur p la plus petite. Réapprentissage chaque trimestre : 2018-2020 des 5 monnaies, puis le passé des 15. Le bitcoin sert d'indice, il n'est pas échangé
(ses prix horaires récents ont déjà servi). Critères de la vague 8, avec **p < 0,01 pour les deux ensemble**, puis l'année cachée. Une place de janvier : 6 sur 10 prises.
Prix partagés avec la vague 8 version 2 et l'essai 29 : les trois sont figés avant la première lecture.

**Ce qui joue contre, écrit avant le résultat**
- 2018-2020 est une époque moins surveillée. Ce genre de retard a pu disparaître depuis : c'est l'issue la plus probable.
- Environ 900 à 1 200 ordres par an et par monnaie : le résultat dépend beaucoup de l'écart de prix réel, non vérifié chez Kraken.
- Vente à découvert : permise sur les contrats, avec un risque de perte plus grand que la mise si rien ne l'arrête. Aucun levier ici.
- 15 poches avec 50 € font 3,33 € chacune, sous les 5 € par ordre retenus jusqu'ici : même réussie, il faudra moins de monnaies ou plus d'argent.
- REÇUE = suivi fictif seulement. REJETÉE = pas de repêchage par un autre seuil.

# Tendance lente : les trois conditions du Contrôle sont acceptées, et la piste est CLASSÉE pour 50 € — écrit le 02/01/2027, aucun prix lu

**Objection du 12e passage, acceptée sans réserve.** La liste disait « aucune règle » pour des marchés déjà lus en partie. Correction : `rotation_versements_v1` a lu EFA et EEM
jusqu'à fin 2018 avec une règle de force. EFA contient l'Australie, Hong Kong et la Suisse ; EEM contient le Brésil, l'Inde, la Corée et Taïwan.
Si la piste est rouverte un jour, ces trois conditions s'appliquent, écrites ici avant tout code :
1. ces sept pays ne comptent qu'à partir de 2019 ;
2. la p porte sur la part du gain que l'ancienne tendance des 13 marchés n'explique pas ;
3. gain positif sur 2023-2026 seul, sur les cinq marchés de Kraken seuls, et sans pétrole, platine ni obligations. Jamais « statistiquement prouvée ».

**Mais elle ne passe pas le filtre « jouable avec 50 € »**, devenu la règle le 02/01/2027. Positions sur les cinq marchés de Kraken, agitations supposées du 01/01 :
| Marché | Position voulue avec 50 € | Plus petit ordre | Jouable seulement si |
|---|---|---|---|
| Pétrole | 2,86 € | 0,1 baril | le baril vaut moins de 29 € |
| Gaz | 1,82 € | 1 MMBtu | l'unité vaut moins de 1,82 € |
| Cuivre | 4,55 € | 1 livre | la livre vaut moins de 4,55 € |
| Corée, Brésil | 4,00 et 2,86 € | 0,01 part | oui a priori |
Gain espéré dans notre meilleure période : 18 €/an pour 650 €, soit environ 1,40 €/an pour 50 €. **À rouvrir vers 650 €**, pas avant. Ce n'est pas un rejet : rien n'a été mesuré.

---

# Vague 10 — `financement_negatif_v1` : règle, liste et critères écrits le 02/01/2027 AVANT tout prix

Troisième de la file de janvier (la deuxième, la tendance lente, est classée ci-dessus). **Essai n° 32** (le 31 est l'outil de prévision, déposé pendant l'écriture de ce texte).
Une place : 7 des 10 places de janvier sont prises (vague 8 : 5, vague 9 : 1). p exigée : **< 0,01**.
Code : `research/validate_financement_negatif.py`. Pas avant le 05/01/2027, et seulement après relecture du Contrôle. Aucun prix ni aucun taux lu.

**Raison économique.** Sur un contrat perpétuel, quand les vendeurs à découvert sont trop nombreux, ils paient les acheteurs toutes les quelques heures. Qui paie ? Le vendeur pressé.
Pourquoi ? Il veut garder son pari. L'acheteur est payé pour porter le risque que la monnaie s'effondre, et profite si les vendeurs doivent racheter.

**Règle.** Celle d'une étude publiée, sans réglage de notre part :
1. chaque jour à 0 h UTC, additionner les paiements de la journée finie, celui de minuit compris ;
2. signal si cette somme est négative ET dans les 5 % les plus bas des 180 jours d'avant de la même monnaie ;
3. achat à 1 h UTC, vente à 1 h le lendemain ; si le signal revient, la position est gardée sans nouveaux frais ;
4. 10 poches égales, jamais de levier ; plus de 10 signaux : les 10 sommes les plus négatives. Poche vide = argent qui dort ;
5. seulement si au moins 5 millions de dollars s'échangent par jour (médiane de 30 jours).
**Différences avec l'étude, décidées avant tout prix** : somme des paiements de Binance au lieu du dernier taux moyen de plusieurs plateformes ; achat une heure après minuit ; filtre de volume (repris d'une autre étude) ; 10 poches.

**Monnaies** : `financement_negatif_monnaies.csv`, 600 lignes. Six photos du top 100 de CoinMarketCap, au 31/12 de 2020 à 2025 ; chacune sert pour l'année suivante.
Les monnaies mortes depuis (LUNA, FTT) restent. Retirées : celles déjà lues chez nous ; **toutes celles des vagues 7, 8 et 9**, donc aucun prix partagé ; les sept autres monnaies nommées par l'étude
(DOGE, SOL, AVAX, ETC, FIL, NEAR, AAVE) ; monnaies stables et copies. Restent 172 contrats possibles, 57 à 66 par an. Sans contrat : 0 trade, jamais remplacée, pas de suite sous un autre nom.

**Prix** : contrats USDT de Binance, heure par heure, achats du 01/01/2021 au 30/12/2026, vrai financement. Contrat retiré : vendu au dernier prix connu, perte comptée.
Prix multiplié par plus de 2 d'une heure à l'autre : sans doute un changement d'unité, le gain est ramené à 0 ; une chute, elle, reste comptée.
**Secours** : Bybit, seulement si l'archive de Binance ne répond pas du tout. Jamais un mélange. Moins de 60 contrats trouvés, ou décembre 2026 absent pour plus de 5 % des contrats : épreuve annulée, rien de consommé.
**Coûts** : **0,10 % par ordre** (0,05 % de frais chez Kraken, 0,05 % d'écart supposé, plus sévère que les 0,07 % des vagues 7 à 9 car ces monnaies sont plus petites).
Aucun paiement connu un jour donné : 15 % par an à notre charge.

**Réussite si TOUT est vrai**
1. au moins 300 positions de 24 h, 20 monnaies et 100 semaines avec achat ;
2. gain net positif ;
3. **p < 0,01, la plus sévère de deux** : le gain net lui-même, et le gain au-dessus de la même somme placée le même jour dans toutes les monnaies permises (semaines tirées par blocs de 4) ;
4. positif depuis 2024 ; 5. positif en 2026 seul ; 6. positif avec des frais doublés (0,20 %) ;
7. positif sans la monnaie qui rapporte le plus ; 8. positif sans les 3 meilleures semaines ;
9. positif avec les seules monnaies qui ont un contrat Kraken pour l'Europe (102 sur 172), car ce sont les seules que Bob pourrait acheter ;
10. à une taille où la pire baisse passée fait 20 %, encore 10 % par an au moins ;
11. les trois contrôles de `controles_evenement.py` (signal de prix : jumeau « après » compté).
REJETÉE = pas de repêchage, et pas d'autre variante du financement en janvier. VALIDÉE = suivi fictif seulement, après relecture du Contrôle.

**Jouable avec 50 € ?** 10 poches de 5 €, sans levier. Plus petits ordres de Kraken lus le 01/01/2027 : 0,01 à 1 unité pour la plupart. Valeur en euros non calculée pour ne lire aucun prix.

**Ce qui joue contre, écrit avant tout prix**
- **L'auteur de la règle conclut lui-même qu'elle n'est PAS un signal d'achat prouvé.** 20 monnaies, 2020-2026 : +0,44 point en 24 h contre des jours ordinaires (fourchette +0,02 à +0,86), avant frais et sans compter
  le financement ; plus rien à 3 et 7 jours. Repris sur 30 autres monnaies, sur 720 jours : +0,45, mais la fourchette touche zéro (−0,09). Son faux signal de contrôle donne +0,80 : ce type de mesure est très bruité.
  L'étude vient d'un vendeur de données. Les 30 autres monnaies ne sont pas nommées : certaines sont peut-être dans notre liste.
- Une étude sur 791 contrats, morts compris : un financement HAUT annonce plutôt une hausse depuis 2023, donc l'inverse de notre idée, mais l'effet est minuscule. Tenir les monnaies les plus négatives contre les plus
  hautes rapporte en moyenne, surtout par le financement reçu ; les deux tiers du gain datent de 2020-2021, et 2026 perd 43 %.
- Six grosses monnaies, 2024-2026 : rien de net 72 h après un financement bas.
- Dans l'autre sens : bitcoin 2019-2026, +0,506 % en moyenne 24 h après un financement très bas (résumé seul lu) ; 30 contrats liquides, les plus négatifs ne baissent pas plus que les autres (résumé seul lu).
- **Ces années sont donc déjà connues en gros par d'autres.** Nos prix sont neufs chez nous, pas dans le monde. Une réussite serait moins surprenante qu'une vraie découverte.
- **Le financement de Kraken n'est pas celui de Binance.** Même reçue, la règle ne va pas en argent réel sans avoir vérifié que Kraken paie vraiment les mêmes jours. `info_part_du_prix_pct` montre ce qui reste sans financement.
- Une monnaie dont tout le monde parie la chute s'effondre parfois vraiment. Liquidations et carnets d'ordres vides : non simulés.

**Limites de la liste** : la page de CoinMarketCap n'affiche symboles et rangs que pour les 20 premières ; la suite est l'ordre d'apparition, lu par un outil qui résume. Les noms de contrats sont de mémoire, non vérifiés :
un nom faux donne 0 trade. LIT (Lighter) a pu servir à une autre monnaie avant ; les prix d'avant ne créeraient qu'un passé faux, à regarder par le Contrôle si LIT est achetée. Liste Kraken lue par le même outil, peut-être incomplète.

**Essai sur prix INVENTÉS** (`puissance_financement_negatif.py`, 100 mondes par ligne, 172 contrats, environ 3 260 trades, 33 % de l'argent investi ; sans avantage, le prix baisse d'autant que le financement reçu)
| Monde | L'épreuve dit oui | p du gain seul | p contre les autres monnaies |
|---|---|---|---|
| Hasard, marché plat | 0 | 17 | 0 |
| Hasard, marché +60 % par an | 0 | 78 | 0 |
| Hasard, marché −40 % par an | 0 | 2 | 0 |
| Hasard, hausse par vagues | 0 | 76 | 0 |
| Vrai avantage de 0,25 % en 24 h | 35 | 88 | 46 |
| Vrai avantage de 0,5 % | 95 | 100 | 100 |
- **Le gain seul ne prouve rien** : il paraît sûr 78 fois sur 100 dans un marché qui monte. C'est la comparaison avec les autres monnaies qui protège.
- Mondes plus simples que la réalité : peu de vraies paniques, aucune vraie poussée de rachats forcés. Les vrais signaux seront sans doute plus groupés, donc l'épreuve moins puissante.

Sources : [règle et test, 20 monnaies](https://dev.to/deanding/is-a-negative-funding-rate-bullish-what-6-years-of-data-on-20-coins-shows-1840), [791 contrats](https://github.com/OctopusTakopi/funding-rate-alpha),
[six monnaies](https://markettrace.ai/blog/funding-rate-extremes), [bitcoin, résumé](https://www.aijmr.com/research-paper.php?id=1493), [30 contrats, résumé](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7736138),
[Kraken, contrats EEE](https://support.kraken.com/articles/perpetual-contract-specifications-for-clients-in-the-eea), [Bybit, financement](https://bybit-exchange.github.io/docs/v5/market/history-fund-rate),
[classement au 31/12/2020](https://coinmarketcap.com/historical/20201231/), [2021](https://coinmarketcap.com/historical/20211231/), [2022](https://coinmarketcap.com/historical/20221231/), [2023](https://coinmarketcap.com/historical/20231231/),
[2024](https://coinmarketcap.com/historical/20241231/), [2025](https://coinmarketcap.com/historical/20251231/). Pages lues par un outil qui résume.

---

# Essais 30 et 31 corrigés après les 13e et 14e passages du Contrôle — écrit le 02/01/2027, AVANT tout prix

**Toutes les objections sont acceptées.** Les versions d'avant sont ABANDONNÉES sans avoir été passées, à ne jamais inscrire : `validate_grande_epreuve_2027_01.py`, `..._v2.py`, `validate_prevision_2027_01.py`.
Ce texte remplace les critères des vagues 8 et 9. Moteur commun : `research/labo/epreuve_groupee.py`.

**Changé pour les deux**
- Financement inconnu : l'acheteur paie 15 % par an, **le vendeur ne reçoit rien**. Part des heures au vrai financement affichée par monnaie.
- Plus de secours au comptant : l'archive des contrats ne répond pas, ou novembre 2026 manque pour une monnaie, et l'épreuve s'annule sans rien consommer.
- Jumeaux : gagner plus que la même position 24 h plus tard, et 24 h plus tôt pour les deux règles de calendrier.
- p corrigée pour 32 essais affichée. Les 342 essais de l'usine et les 18 de l'outil sont à déclarer à côté.
- L'année cachée n'est calculée que si tous les autres critères, jumeaux compris, sont réussis.

**Essai 30, version 3** (`validate_grande_epreuve_2027_01_v3.py`) : **7 stratégies au lieu de 60**, une par idée, la plus petite p de 2018-2020, et **p < 0,01 pour les 7 ensemble**. Elle ne prend plus qu'UNE place.
`cassure_168_72` (pour toute la tendance : elan, moyennes, macd), `hausse_brutale_4_24`, `heures_du_jour_12_12`, `jour_de_semaine_4`, `volume_et_baisse_3_24`, `creux_en_hausse_72_14_40`, `meche_basse_2_24`.
Retirées : les six candidates exclues le 01/01 (`bande_haute`, `calme_puis_cassure`) et les cinq familles qui demandent une jumelle propre.
Le changement de règle écrit en vague 8 sur les huit autres candidates est ANNULÉ : elles restent exclues. Les monnaies sont neuves, le marché non : bitcoin et éther ont été lus jusqu'à fin décembre 2026.
**Essai 31, version 2** (`validate_prevision_2027_01_v2.py`) : **la version à 4 heures seulement**, qui a la plus petite p en mise au point. Seuil, réapprentissage et indices inchangés. Version de scikit-learn affichée.
**Places de janvier prises : 4 sur 10** (essais 29 à 32 ; le 29 garde ses critères).

**Essai sur prix inventés** (`puissance_epreuves_groupees.py` : agitation et volumes réels de 2018-2020, sens tiré au sort)
| Monde | Essai 30 reçu | p < 0,01 seule |
|---|---|---|
| Hasard, plat | 0 sur 100 | 0 |
| Hasard, +60 % par an régulier | 0 sur 100 | 0 |
| Hasard, +60 % par an surtout dans les moments agités | 0 sur 100 | 2 |
| Hasard, +120 % par an surtout dans les moments agités | **8 sur 100** | 15 |
| Vraie tendance moyenne / forte | 98 / 100 sur 100 | 100 / 100 |
- Le quatrième monde est excessif (nos 5 monnaies ont fait 20 à 84 % par an), mais il montre la faiblesse : être investi quand ça bouge peut suffire. **Condition fixée d'avance** : une stratégie reçue
  doit aussi battre, sur 2021-2025, une exposition constante calculée séparément dans les heures calmes et dans les heures agitées (agitation de 24 h au-dessus ou au-dessous de sa médiane passée). Sinon, veto.
- Essai 31 : 0 reçu sur les 8 premiers mondes au hasard (4 plats, 4 à +60 % par an), p toujours au-dessus de 0,05. C'est peu : 2,5 minutes par monde.
- Ces vraies tendances inventées sont très nettes. Une vraie tendance faible sera souvent refusée.

**Même réussi, l'essai 31 n'est pas jouable avec 50 € sur 15 monnaies** (3,33 € par poche pour 5 € par ordre). Il faudra choisir moins de monnaies par une règle écrite AVANT le résultat :
**les 8 plus grosses de la liste du 31/12/2020 qui ont un contrat Kraken en Europe**, dans l'ordre de la liste. Leur gain sur 2021-2026 sera calculé une fois, après une réussite, et doit être positif.

---

# Essai 30, version 4, et programme des conditions — écrit le 02/01/2027 à 4h15, AVANT tout prix

**Objection du 15e passage acceptée.** `heures_du_jour_12_12` achète tous les jours aux mêmes heures : son jumeau 24 h plus tard est identique, donc elle ne pouvait jamais être reçue. Elle est RETIRÉE, pas remplacée.
`validate_grande_epreuve_2027_01_v4.py` : **6 stratégies**, p < 0,01 pour les 6 ensemble, rien d'autre ne change. La version 3 est ABANDONNÉE sans avoir été passée. Le moteur `epreuve_groupee.py` et l'essai 31 ne sont pas touchés.
La part du vrai financement par monnaie va aussi dans `resultats/grande_epreuve_2027_01_v4_financement.csv`.

**Conditions fixées d'avance, maintenant programmées** (`research/labo/conditions.py`, lancé seul sur le PC par `societe/robot/conditions_pc.py`, une fois, pour une stratégie reçue seulement)
- **Essais 30 et 31** : gagner plus que la même position moyenne calculée à part dans les heures calmes et dans les heures agitées, sur l'examen 2021-2025.
  Agité = agitation des 24 dernières heures au-dessus de sa médiane des **90 jours** d'avant (30 au moins), connue à l'ouverture de l'heure. Le témoin ne paie pas de frais : c'est plus sévère. Étendu à l'essai 31, qui ne l'exigeait pas.
- **Essai 31** : gain net positif, examen et année cachée réunis, sur DOT, BNB, LINK, XMR, TRX, THETA, XTZ et UNI, en 8 poches.
Une condition manquée = veto. Une panne n'est pas une réussite.

**Suite d'une réussite, avis du Contrôle repris** : le suivi fictif de 14 jours vérifie l'exécution, puis CONTINUE à côté de tout essai réel. La règle d'arrêt est écrite avant le premier euro.
À savoir : sans aucun avantage, l'année cachée est réussie environ une fois sur trois. C'est la p de l'examen qui protège.

---

# Conditions corrigées — écrit le 02/01/2027 à 5h30, AVANT tout prix (15e et 16e passages du Contrôle)

Seuls `research/labo/conditions.py` et ses tests changent. Les épreuves 30 (version 4), 31 (version 2) et leur moteur ne sont pas touchés.
1. **Taux inconnu relu du disque** : les fichiers gardés sont arrondis à 10 chiffres, et le vendeur recevait alors 15 % par an. Le taux est remis à sa valeur exacte avant tout calcul.
2. **Dix classes d'agitation, EN PLUS des deux régimes**, pour les essais 30 et 31 : écart type des variations horaires de clôture sur 24 heures, décalé d'une heure ; par monnaie, 10 classes égales par rang de janvier 2021
   à novembre 2025. Témoin : position moyenne de la stratégie dans chaque classe, sans frais ; taux inconnu, l'acheteur paie 15 % par an, le vendeur ne reçoit rien. Gain net moins témoin, 15 poches, par semaine :
   positif, et **p < 0,01 avec la plus sévère de deux** (calcul simple sur la moyenne des semaines ; semaines tirées par blocs de 4). Sinon, veto.
3. **Réserve du Contrôle reprise** : si `meche_basse_2_24` est la seule reçue, elle est traitée comme non prouvée tant qu'une protection de plus n'est pas écrite.
