# Info Télix

Émulateur de terminal Minitel (Vidéotex) pour **Windows, macOS et Linux**.

Info Télix est une application de bureau native (Qt) : un écran Minitel 40 × 25,
un clavier AZERTY et le pavé des touches de fonction, tous cliquables. Elle se
connecte aux services Vidéotex actuels par WebSocket (passerelles MiniPavi et
compatibles).

![Info Télix](packaging/icon.png)

## Téléchargement

Les exécutables sont produits automatiquement à chaque version (onglet
**Releases** du dépôt, ou **Actions** pour la dernière compilation) :

| Système | Fichier | Lancement |
|---|---|---|
| Windows 10 / 11 | `InfoTelix-windows-x64.zip` | décompresser, ouvrir `InfoTelix.exe` |
| macOS (Apple Silicon) | `InfoTelix-macos-arm64.zip` | décompresser, glisser *Info Telix* dans Applications |
| Linux x86-64 | `InfoTelix-linux-x64.tar.gz` | décompresser, lancer `./install.sh` ou directement `./infotelix` |

Les binaires ne sont pas signés. Au premier lancement :

- **Windows** : SmartScreen → *Informations complémentaires* → *Exécuter quand même*.
- **macOS** : clic droit sur l'application → *Ouvrir* → *Ouvrir*.

## Utilisation

Au démarrage, l'écran d'accueil s'affiche, voyant **F** (fin) en haut à droite.
Appuyez sur **Connexion/Fin** (touche à l'écran ou **F9**) pour appeler le
service ; le voyant passe à **C**. Appuyez de nouveau sur Connexion/Fin pour
raccrocher.

### Touches

| Touche Minitel | Clavier PC |
|---|---|
| Envoi | Entrée · F1 |
| Retour | Page préc. · F2 |
| Répétition | F3 |
| Guide | Fin · F4 |
| Annulation | Échap · F5 |
| Sommaire | Début · F6 |
| Correction | Retour arrière · Suppr · F7 |
| Suite | Page suiv. · F8 |
| Connexion/Fin | F9 |
| Maj + Connexion/Fin | Maj + F9 (touche transmise au service sans raccrocher) |

Les flèches émettent les séquences de curseur du Minitel 1B. Les lettres
accentuées sont transmises comme sur un vrai terminal (jeu G2). Sur Mac, les
touches F1 à F9 s'obtiennent avec la touche **fn** ; les équivalents (Entrée,
Échap, Début, Fin…) et les touches à l'écran restent disponibles.

### Menus

- **Fichier** : connexion, choix du service (`Ctrl+L`), ouverture d'une page
  `.vdt` (`Ctrl+O`), enregistrement du flux reçu, capture d'écran PNG
  (`Ctrl+S`), copie du texte affiché.
- **Affichage** : écran couleur ou monochrome (niveaux de gris du Minitel 1B),
  trame du tube, clavier à l'écran (`Ctrl+K`), plein écran (`F11`).
- **Options** : connexion automatique au démarrage, réinitialisation.

### Service

Service par défaut : `wss://cli.kozo.ovh:8181/`. Autres choix depuis
*Fichier → Changer de service*, l'option `--server`, ou la variable
d'environnement `INFOTELIX_SERVER`.

```bash
infotelix --server wss://go.minipavi.fr:8181/ --connect
infotelix page.vdt          # affiche une page Vidéotex locale
infotelix --mono            # écran monochrome
```

## Émulation

- Écran 40 × 25 avec ligne de service, cellules de 8 × 10 points, police
  bitmap dessinée pour l'application, format 4:3.
- Jeux G0 (dont les traits propres au Minitel), G1 semi-graphique continu et
  disjoint, G2 (accents, £, §, °, ½…).
- Attributs de caractère (couleur, clignotement, inversion, double hauteur,
  largeur et taille) et attributs de zone (fond, lignage, masquage) appliqués
  par délimiteur et propagés le long de la rangée, comme sur le terminal.
- Commandes C0, séquences ESC, équivalents C1 8 bits, séquences CSI
  (déplacements, effacements, insertion et suppression de caractères ou de
  rangées), répétition, modes page et rouleau.
- Jeux DRCS G0 et G1 téléchargés (8 × 10 points).
- Protocole : réponse à l'identification (PRO1 ENQROM), à la demande de
  position du curseur, aiguillage de l'écho local (PRO3), mode minuscules
  (PRO2).

## Installation depuis les sources

Python 3.9 ou plus récent.

Linux / macOS :

```bash
./install.sh
```

Windows : double-cliquer sur `install.bat` (crée un raccourci dans le menu
Démarrer).

Sous Linux, Qt 6 a besoin de la bibliothèque système `libxcb-cursor`
(`sudo apt install libxcb-cursor0` sur Debian / Ubuntu). Les exécutables
précompilés l'embarquent déjà.

Lancement sans installation :

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m infotelix
```

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Compilation des exécutables

Le workflow `.github/workflows/build.yml` lance les tests puis compile avec
PyInstaller sur Windows, macOS et Linux. Pousser une étiquette `v*`
(par exemple `git tag v1.0.0 && git push --tags`) publie une version avec les
trois archives.

## Licence

MIT.
