# Journal des modifications

Les changements notables d'Info Télix sont consignés ici. Le format suit
[Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le projet adopte
le [versionnage sémantique](https://semver.org/lang/fr/).

## [Non publié]

## [1.2.0] — 2026-12-20

Installateurs animés pour les trois systèmes.

### Ajouté

- Programmes d'installation pour les trois systèmes : `.exe` et `.msi` pour
  Windows, `.dmg` pour macOS, `.run` pour Linux.
- Assistant d'installation animé, dans le style du site : Minitel qui
  s'allume et tape son texte, pages qui glissent, anneau de progression,
  mosaïque Vidéotex qui se remplit pendant la copie, étapes cochées une à
  une, coche finale. L'installation prend une quinzaine de secondes pour
  qu'on la voie se dérouler.
- Raccourcis (menu Démarrer, Bureau, menu des applications, Dock), commande
  `infotelix` sous Linux, inscription dans « Applications » de Windows et
  script de désinstallation. Une installation interrompue est défaite.

## [1.1.0] — 2026-12-20

Nouvelle interface, inspirée des logiciels Minitel pour PC des années 2000,
dessinée au pixel dans un style Windows 98.

### Ajouté

- Touches cliquables dans la page : les noms de touches écrits en capitales
  ou en vidéo inverse (ENVOI, SUITE, RETOUR, SOMMAIRE, GUIDE, ANNULATION,
  CORRECTION, RÉPÉTITION, CONNEXION/FIN) s'inversent au survol et envoient la
  touche au clic. Accents et caractères en double taille sont reconnus.
- Panneau de services : Appeler / Raccrocher, Services, Ouvrir, Copier,
  Capture, Couleur, Clavier.
- Compteur de durée de connexion sur afficheur à 7 segments, avec le nom du
  service.
- Fond d'écran : paysage flouté en 4K, image personnelle floutée
  automatiquement, ou fond uni (*Affichage → Fond d'écran*).
- Plaque Info Télix encadrée et vissée, symbole marche/arrêt sur Cx / Fin.

### Modifié

- Nouvelle disposition : grand écran, panneau à droite, deux rangées de
  touches de fonction en bas ; le clavier Minitel à l'écran est masqué par
  défaut (`Ctrl+K` ou bouton Clavier).
- Habillage entièrement dessiné (biseaux, police nette sans lissage, gris
  #c0c0c0) ; menus, boîtes de dialogue et barre d'état assortis.
- Écran encastré dans un cadre en creux, image toujours nette.
- Lancement silencieux sous Linux (plus de messages GTK, gvfs ou atspi dans
  le terminal).

### Corrigé

- Zone noire qui débordait du cadre et écran flou dans les petites fenêtres.

## [1.0.0] — 2026-12-20

Info Télix devient une application de bureau native pour Windows, macOS et
Linux. Le client en mode terminal des versions 0.3.x est remplacé.

### Ajouté

- Fenêtre graphique Qt (PySide6) : boîtier, écran au format 4:3, voyant de
  ligne, barre d'état.
- Clavier à l'écran entièrement cliquable : AZERTY, Maj, flèches, pavé des
  touches de fonction et touche Connexion/Fin.
- Rendu au point près : police bitmap 8 × 10 dessinée pour l'application,
  mosaïques continues et disjointes, DRCS 8 × 10, double hauteur, largeur et
  taille, clignotement, curseur.
- Écran monochrome reproduisant les niveaux de gris du Minitel 1B, trame
  cathodique optionnelle, plein écran.
- Indicateur F / C de la ligne de service et messages de connexion sur la
  rangée 0.
- Connexion/Fin raccroche réellement ; Maj + Connexion/Fin transmet la touche
  au service.
- Réponses du terminal : identification PRO1 ENQROM, position du curseur.
- Écho local piloté par l'aiguillage PRO3 ; saisie affichée hors connexion.
- Mode minuscules (PRO2) appliqué au clavier à l'écran.
- Séquences CSI : insertion et suppression de caractères et de rangées,
  mode insertion, effacements partiels.
- Traits du jeu G0 propres au Minitel (codes 0x5E, 0x60, 0x7B à 0x7E).
- Ouverture de pages `.vdt`, enregistrement du flux reçu, capture PNG,
  copie du texte de l'écran.
- Choix du service avec historique, connexion automatique au démarrage,
  préférences conservées.
- Options `--server`, `--connect`, `--mono` et fichier `.vdt` en argument.
- Exécutables Windows, macOS et Linux compilés par GitHub Actions, publication
  automatique sur étiquette `v*`.
- Entrée de menu des applications sous Linux, raccourci du menu Démarrer sous
  Windows.
- 46 tests unitaires.
- README complet avec capture de l'application, journal au format
  Keep a Changelog.

### Modifié

- Décodeur Vidéotex réécrit : les attributs de zone (fond, lignage, masquage)
  sont calculés par rangée à partir des délimiteurs, comme sur le terminal ;
  réécrire un délimiteur met à jour toute la zone qui le suit.
- Les lettres accentuées tapées au clavier sont transmises en G2.
- Les flèches émettent les séquences CSI du Minitel 1B.
- Liaison WebSocket dans un fil dédié, vérification TLS avec les certificats
  de `certifi`.

### Corrigé

- Le code 0x16 n'est plus interprété comme un accès au jeu G2.
- Les codes G1 0x40 à 0x5F affichent les mêmes motifs que 0x60 à 0x7F.

### Supprimé

- Client en mode terminal, rendu Unicode par sextants, animations d'accueil
  et options `--compact`, `--spaced`, `--no-splash`, `--no-center`,
  `--dump` (remplacée par *Fichier → Enregistrer le flux reçu*).

## 0.3.10 — Grandes tailles et tracés

- Double hauteur et double largeur : le caractère n’est plus dupliqué sur deux lignes ; il est affiché une seule fois, en gras, sur la ligne du bas (double hauteur) ou sur la première des deux cellules (double largeur).
- Les caractères de tracé (`_ - = ~ | + / * #`) sont répétés sur deux colonnes : les traits sont pleins, sans trous.

## 0.3.9 — Taille standard, touches Minitel, animations

- Retour aux proportions standard Minitel (80 colonnes × 25 lignes) par défaut. Les lettres sont affichées en « pleine chasse » (caractères Unicode de largeur double) : texte collé, sans écho ni espaces, aligné sur les mosaïques.
- Nouveaux modes : `--compact` (page de 40 colonnes) et `--spaced` (lettres espacées).
- Barre des touches de fonction Minitel sous l'écran (Envoi, Retour, Répétition, Guide, Annulation, Sommaire, Correction, Suite, Cnx/Fin), avec surbrillance à l'appui. Touches : F1 à F9 ; Entrée = Envoi ; Retour arrière / Suppr = Correction ; Page haut = Retour ; Page bas = Suite ; Début = Sommaire ; Fin = Guide.
- Écran d'accueil animé (logo ASCII, séquence de démarrage, connexion avec indicateur), message de sortie. Désactivable avec `--no-splash`.
- Réaffichage automatique lors du redimensionnement du terminal.
- Scripts d'installation Linux et Windows avec logo ASCII, indicateur de progression et animations (journal conservé en cas d'échec).
- `infotelix --version`.

## 0.3.8 — Rendu compact

- Une cellule = une colonne de terminal par défaut : texte collé, plus d’espaces entre les lettres. L’ancien rendu 80 colonnes reste disponible avec `--wide`.

## 0.3.7 — Écho des lettres

- Les lettres ne sont plus doublées à l’affichage (BBoonnjjoouurr) ; seules les mosaïques occupent deux colonnes.

## 0.3.6 — Correction des caractères

- Mosaïques : la table Unicode des sextants était décalée (le bloc U+1FB00 saute les motifs 0, 21, 42 et 63). Les demi-blocs et le bloc plein utilisent maintenant ▌ ▐ █, ce qui corrigeait les glyphes erronés dans les traits et logos.
- G2 : table complète (§ ß ↑ et toutes les lettres accentuées, dont Ô Û Î Ü Ï), construite par composition Unicode au lieu d'une table partielle.
- Répétition (REP) d'un caractère accentué G2 correcte.
- Les octets 0xA0–0xFF (bit de parité) sont ramenés sur 7 bits au lieu d'être ignorés.
- Nouvelle option `--dump FICHIER` : enregistre les octets bruts reçus pour diagnostiquer un affichage incorrect.
- 31 tests unitaires.

## 0.3.5 — Refonte du décodeur Videotex

- Remplacement du parseur approximatif par une machine à états transposée de la table de protocole MiniPavi/Miedit.
- Traitement séquentiel des commandes C0, ESC, CSI, G2, PRO1/2/3 et séquences DRCS, y compris lorsque les trames WebSocket coupent une séquence en plusieurs morceaux.
- Correction du motif mosaïque G1 : les six bits sont extraits du code G1 normalisé, dans l'ordre des six sous-cellules.
- Gestion des attributs différés de fond, soulignement et masquage via le délimiteur.
- Effacement de page sans détruire la ligne d’état.
- Gestion de la sélection G0/G1 DRCS et décodage des définitions de glyphes 8×10, avec approximation terminale en sextants Unicode.
- Prise en charge des équivalents C1 8 bits courants.
- Conservation de la grille, des proportions et du centrage de la version 0.3.4.
- 26 tests unitaires de régression.
- La validation sur une session MiniPAVI réelle reste à effectuer.

## 0.3.4 — Correctifs de décodage et géométrie

- Consommation des commandes PRO1/PRO2/PRO3.
- Sélection DRCS G0/G1.
- Affichage horizontal doublé pour respecter les proportions de la page.
- Grille 40 × 25 et centrage conservés.

[Non publié]: https://github.com/baptistebrft/InfoTelixEmulate/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/baptistebrft/InfoTelixEmulate/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/baptistebrft/InfoTelixEmulate/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/baptistebrft/InfoTelixEmulate/releases/tag/v1.0.0
