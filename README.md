# Info Télix CLI

**Version de travail : 0.3.4**

Cette version corrige le décalage provoqué par les attributs série, adopte la grille Minitel 40 × 25 (ligne d’état comprise) et ajoute les accents/symboles G2 français les plus courants. Les tests locaux ne remplacent pas une validation sur une vraie session MiniPAVI.

Client expérimental Minitel / Vidéotex pour Linux et Windows, entièrement dans le terminal (aucune fenêtre de navigateur).

## Ce qui a été reconstruit

- Grille Vidéotex de **40 × 25 caractères**, ligne d’état comprise (conforme aux dimensions du projet de référence).
- Conservation du code reçu pour chaque caractère, au lieu de convertir les mosaïques en symboles Braille.
- Mode G0 (alphabétique) et mode G1 (semi-graphique / mosaïque).
- Conversion des motifs mosaïques 2 × 3 vers les caractères Unicode *Sextant Blocks* (U+1FB00 à U+1FB3F). Les motifs sont ainsi dessinés avec leurs six points réels, et non avec un caractère générique.
- Couleurs de premier plan et d'arrière-plan, clignotement, masquage, inversion et soulignement.
- Commandes de déplacement, effacement, retour chariot, positionnement du curseur et répétition.
- Transport WebSocket binaire et transmission des octets clavier.

Le terminal doit faire au moins **80 colonnes × 25 lignes**. Chaque colonne Vidéotex est affichée sur deux colonnes de terminal pour compenser la hauteur des caractères monospace : la grille source reste exactement à 40 × 25.

### Police de caractères

Le rendu des mosaïques utilise les caractères Unicode *Symbols for Legacy Computing* (Sextant Blocks). Il faut une police de terminal qui contient ces caractères, par exemple une version récente de **Noto Sans Symbols 2**. Si la police ne les contient pas, le terminal peut afficher des carrés de remplacement même si le décodage est correct.

## Limites honnêtes

Cette version corrige notamment le décalage causé par les attributs série, qui ne doivent pas consommer de cellule, et passe à la grille de référence 40×25. Elle implémente un noyau de commandes Vidéotex. Elle n'est pas encore certifiée conforme à tous les modèles Minitel : le jeu G2 complet, les variantes nationales, le mode mixte, les extensions DRCS et toutes les touches de fonction restent à compléter et à valider sur des flux de référence. Les séquences PRO, de sélection DRCS et de définition DRCS sont consommées afin de ne pas afficher leurs octets comme du texte. Les tests unitaires ne remplacent pas un essai en direct sur MiniPAVI.

## Prérequis

- Python 3.9 ou supérieur
- Linux ou Windows avec terminal ANSI
- Connexion réseau
- Terminal d'au moins 40 × 25

## Installation Linux

Depuis le dossier extrait du ZIP :

```bash
chmod +x install.sh
./install.sh
```

Installation manuelle possible :

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
infotelix
```

## Installation Windows

Depuis le dossier extrait du ZIP, lancer `install.bat`. Installation manuelle possible :

```powershell
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install .
infotelix
```

## Utilisation

```bash
infotelix
```

Serveur par défaut configuré : `wss://cli.kozo.ovh:8181/`.

Pour choisir un autre serveur :

```bash
infotelix --server wss://go.minipavi.fr:8181/
```

Ou définir `INFOTELIX_SERVER` dans l'environnement.

`Ctrl+C` ou `Ctrl+]` quitte le programme. L'état du terminal est restauré à la fermeture.

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Les tests couvrent la grille, le curseur, les commandes C1 7/8 bits, les changements G0/G1, l'effacement, la répétition et les motifs mosaïques. Ils ne valident pas encore une session réseau réelle.

## Références techniques

- [Code source MiniPAVI](https://github.com/ludosevilla/minipavi)
- [Site MiniPAVI](https://www.minipavi.fr/)
- [Description du format Vidéotex](https://anto80.com/fr-fr/format-minitel-videotex)


## Décodage Vidéotex

Le parseur traite les commandes série sans déplacer le curseur, prend en charge les déplacements, les mosaïques G1, les accents/symboles G2 usuels et les séquences de positionnement. La grille rendue est de 40 × 25 cellules, statut compris.

Le jeu G2 courant (symboles et accents français usuels) est pris en charge ; les extensions DRCS et certains modes avancés ne sont pas encore complets. La compatibilité avec chaque passerelle MiniPAVI doit être confirmée par un essai de connexion réel.


### Affichage et centrage

Par défaut, la page Videotex 40×25 est centrée dans la fenêtre du terminal. Pour désactiver le centrage :

```bash
infotelix --no-center
```

La taille physique des caractères dépend de la police et du zoom configurés dans votre émulateur de terminal. Pour agrandir la page à l'écran, augmentez le zoom/la taille de police du terminal (par exemple `Ctrl` + `+`). Le client conserve la géométrie Minitel de 40×25 cellules.
