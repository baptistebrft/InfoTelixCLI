# Changelog

## 0.3.4 - Correctifs de décodage

- Consommation des commandes PRO1/PRO2/PRO3 pour éviter les octets parasites visibles.
- Prise en charge de la sélection G0/G1 DRCS et absorption des séquences de définition DRCS.
- Correction de l'ordre des six bits des mosaïques Unicode Sextant.
- Affichage horizontal doublé pour compenser les proportions des cellules de terminal.
- Ajout de tests de régression pour les commandes qui fuyaient dans l'écran.
- La compatibilité MiniPAVI en direct reste à confirmer.


## 0.3.3 — Correction du décodage et géométrie Minitel

- Grille portée à 40 × 25 cellules, ligne d'état comprise.
- Curseur initial placé sur la première ligne de contenu (ligne 1, index 0).
- Correction majeure : les attributs série (couleurs, clignotement, masquage, soulignement, inversion) ne consomment plus de cellule.
- Ajout des accents français et symboles G2 les plus courants via SS2.
- Prise en charge des séquences CSI de positionnement et d'effacement.
- Amélioration du rendu des mosaïques G1 et de leur attribut de séparation.
- Nettoyage de l'archive : suppression des anciens artefacts de build.
- Tests unitaires recentrés sur le comportement de référence MiniPavi.

La validation sur une session réelle MiniPAVI reste nécessaire ; cette version ne prétend pas émuler toutes les extensions DRCS ou tous les modèles Minitel.
