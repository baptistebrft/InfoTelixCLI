# Changelog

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
