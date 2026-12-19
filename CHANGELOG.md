# Journal des modifications

## 0.3.1 — Correctifs d’affichage et de décodage

- Réinitialisation des attributs ANSI avant chaque cellule pour éviter que le clignotement et le soulignement contaminent les cellules suivantes.
- Ajout du maintien de la dernière mosaïque avec HOLD MOSAIC et de sa désactivation avec RELEASE MOSAIC.
- Conversion plus prudente des trames WebSocket texte : les valeurs Latin-1/C1 sont préservées et le texte Unicode hors Latin-1 reste encodable.
- Ajout de tests de régression pour les attributs, les flux fragmentés et le maintien des mosaïques.

## Limites connues

- Le jeu G2, les DRCS, les variantes de terminaux et certaines séquences étendues ne sont pas intégralement émulés.
- Aucun essai de connexion MiniPAVI en direct n’a été effectué pendant la génération de cette archive.
- Les caractères Sextant dépendent de la police et du comportement du terminal utilisé.
