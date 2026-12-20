# Changelog

## 1.0.0 — Application de bureau

Réécriture complète : Info Télix devient une application graphique native
(Qt / PySide6) pour Windows, macOS et Linux. Le client en mode terminal
(versions 0.3.x) est retiré.

- Écran Minitel rendu au point près : police bitmap 8 × 10, mosaïques
  continues et disjointes, DRCS 8 × 10, double hauteur et largeur, format 4:3,
  trame cathodique optionnelle, mode monochrome du Minitel 1B.
- Nouveau décodeur Vidéotex : attributs de zone calculés par rangée à partir
  des délimiteurs, séquences CSI complètes, C1 8 bits, mode rouleau,
  réponses PRO1 ENQROM et position du curseur, écho local piloté par PRO3,
  traits du jeu G0 propres au terminal (0x60, 0x7B-0x7E).
- Clavier AZERTY, touches de direction et pavé de fonctions cliquables ;
  Connexion/Fin raccroche réellement, Maj + Connexion/Fin transmet la touche.
- Touches de fonction au clavier PC : F1-F9 et équivalents (Entrée, Échap,
  Début, Fin, Page préc./suiv., Retour arrière).
- Lettres accentuées transmises en G2, comme un clavier Minitel.
- Ouverture de pages `.vdt`, enregistrement du flux reçu, capture PNG,
  copie du texte de l'écran.
- Exécutables Windows, macOS et Linux compilés par GitHub Actions.
- 46 tests unitaires.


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
