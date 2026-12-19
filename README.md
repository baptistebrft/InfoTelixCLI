# Info Télix CLI

**Version de travail : 0.3.1**

Cette version corrige notamment la fuite des attributs ANSI entre cellules, ajoute la répétition des mosaïques en mode HOLD et améliore la conversion des trames WebSocket texte. Les tests locaux ne remplacent pas une validation sur une vraie session MiniPAVI.

Client expérimental Minitel / Vidéotex pour Linux et Windows, entièrement dans le terminal (aucune fenêtre de navigateur).

## Ce qui a été reconstruit

- Grille Vidéotex de **40 × 24 caractères**.
- Conservation du code reçu pour chaque caractère, au lieu de convertir les mosaïques en symboles Braille.
- Mode G0 (alphabétique) et mode G1 (semi-graphique / mosaïque).
- Conversion des motifs mosaïques 2 × 3 vers les caractères Unicode *Sextant Blocks* (U+1FB00 à U+1FB3F). Les motifs sont ainsi dessinés avec leurs six points réels, et non avec un caractère générique.
- Couleurs de premier plan et d'arrière-plan, clignotement, masquage, inversion et soulignement.
- Commandes de déplacement, effacement, retour chariot, positionnement du curseur et répétition.
- Transport WebSocket binaire et transmission des octets clavier.

Le terminal doit faire au moins **40 colonnes × 24 lignes**. Une cellule Vidéotex correspond à une colonne du terminal : la grille conserve exactement ses 40 colonnes et 24 lignes.

### Police de caractères

Le rendu des mosaïques utilise les caractères Unicode *Symbols for Legacy Computing* (Sextant Blocks). Il faut une police de terminal qui contient ces caractères, par exemple une version récente de **Noto Sans Symbols 2**. Si la police ne les contient pas, le terminal peut afficher des carrés de remplacement même si le décodage est correct.

## Limites honnêtes

Cette reconstruction corrige le défaut majeur de l'ancienne version (substitution Braille) et implémente un noyau de commandes Vidéotex. Elle n'est pas encore certifiée conforme à tous les modèles Minitel : le jeu G2 complet, les variantes nationales, le mode mixte, les séquences étendues propres à certains terminaux et toutes les touches de fonction restent à compléter et à valider sur des flux de référence. Les tests unitaires ne remplacent pas un essai en direct sur MiniPAVI.

## Prérequis

- Python 3.9 ou supérieur
- Linux ou Windows avec terminal ANSI
- Connexion réseau
- Terminal d'au moins 40 × 24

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

Le parseur accepte les commandes C1 sous leurs deux formes : octet 8 bits (0x80–0x9F) et séquence 7 bits ESC + 0x40–0x5F. Il conserve les octets graphiques GR au lieu de supprimer systématiquement leur bit de poids fort. L'écran est rendu sur une grille terminal 40 × 24, une colonne par cellule Vidéotex.

Le jeu G2 et les extensions DRCS ne sont pas encore complets. La compatibilité avec chaque passerelle MiniPAVI doit être confirmée par un essai de connexion réel.
