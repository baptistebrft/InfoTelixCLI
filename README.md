# Info Télix

**Émulateur de terminal Minitel (Vidéotex) pour Windows, macOS et Linux.**

Info Télix reproduit un Minitel dans une application de bureau native, à la
manière des logiciels Minitel des années 2000 : grand écran 40 × 25 au format
4:3, touches de fonction, panneau de services et compteur de durée, dans un
habillage façon Windows 98. Tout se clique à la souris ou s'utilise au
clavier, y compris les touches écrites sur les pages (**ENVOI**, **SUITE**…).
L'application se connecte aux services Vidéotex en activité par WebSocket
(passerelles MiniPavi et compatibles).

<p align="center">
  <img src="docs/capture.png" alt="Fenêtre d'Info Télix" width="720">
</p>

## Sommaire

- [Téléchargement](#téléchargement)
- [Premiers pas](#premiers-pas)
- [La fenêtre](#la-fenêtre)
- [Clavier](#clavier)
- [Menus et options](#menus-et-options)
- [Ligne de commande](#ligne-de-commande)
- [Ce qui est émulé](#ce-qui-est-émulé)
- [Installation depuis les sources](#installation-depuis-les-sources)
- [Développement](#développement)
- [Dépannage](#dépannage)
- [Licence](#licence)

## Téléchargement

Les exécutables sont compilés automatiquement par GitHub Actions. Ils sont
publiés dans l'onglet **Releases** à chaque version, et la dernière
compilation est disponible dans l'onglet **Actions** (rubrique *Artifacts*).

**Installateurs** (recommandé) : un assistant animé en cinq étapes
(bienvenue, licence, options, installation, terminé) installe l'application,
crée les raccourcis et l'inscrit dans le système.

| Système | Fichier | Installation |
|---|---|---|
| Windows 10 et 11 (64 bits) | `InfoTelix-Setup-windows-x64.exe` | Assistant animé, pour l'utilisateur courant, sans droits administrateur |
| Windows 10 et 11 (64 bits) | `InfoTelix-windows-x64.msi` | Paquet Windows Installer standard, pour tous les utilisateurs (déploiement en entreprise) |
| macOS (Apple Silicon) | `InfoTelix-macos-arm64.dmg` | Ouvrir l'image disque, lancer *Installer Info Télix* |
| Linux x86-64 | `InfoTelix-Setup-linux-x64.run` | `chmod +x InfoTelix-Setup-linux-x64.run && ./InfoTelix-Setup-linux-x64.run` |

Désinstallation : *Paramètres › Applications* sous Windows, Info Telix.app à
la corbeille sous macOS, `desinstaller.sh` dans `~/.local/share/infotelix`
sous Linux.

**Versions portables**, sans installation :

| Système | Archive | Lancement |
|---|---|---|
| Windows 10 et 11 (64 bits) | `InfoTelix-windows-x64.zip` | Décompresser, ouvrir `InfoTelix.exe` |
| macOS (Apple Silicon) | `InfoTelix-macos-arm64.zip` | Décompresser, glisser *Info Telix* dans Applications |
| Linux x86-64 | `InfoTelix-linux-x64.tar.gz` | Décompresser, lancer `./install.sh` ou directement `./infotelix` |

Aucune dépendance n'est à installer : Python, Qt et les bibliothèques
nécessaires sont inclus.

Les exécutables ne sont pas signés. Au premier lancement :

- **Windows** : SmartScreen → *Informations complémentaires* → *Exécuter quand même*.
- **macOS** : clic droit sur l'application → *Ouvrir*, puis confirmer.

Sur un Mac Intel, utiliser l'[installation depuis les sources](#installation-depuis-les-sources).

## Premiers pas

1. Lancer Info Télix. L'écran d'accueil s'affiche ; la ligne de service porte
   l'indicateur **F** (fin de communication).
2. Appuyer sur **Cx / Fin** (en bas à gauche), sur **Appeler** dans le
   panneau de droite, ou sur **F9**. Le voyant passe à **En ligne**,
   l'indicateur à **C** et le compteur de durée démarre.
3. Naviguer avec le clavier et les touches de fonction, comme sur un Minitel.
   Les touches écrites sur la page se cliquent aussi.
4. Appuyer de nouveau sur **Cx / Fin** (ou **Raccrocher**) pour couper.

Le service appelé par défaut est `wss://cli.kozo.ovh:8181/`. Pour en changer :
*Fichier → Changer de service* (`Ctrl+L`).

## La fenêtre

| Zone | Contenu |
|---|---|
| **Écran** | Page Minitel au format 4:3, dans son cadre. Les noms de touches écrits en capitales ou en vidéo inverse (ENVOI, SUITE, RETOUR, SOMMAIRE, GUIDE, ANNULATION, CORRECTION, RÉPÉTITION, CONNEXION/FIN) sont cliquables : au survol, ils s'inversent et la souris devient une main. |
| **Touches de fonction** | **Cx / Fin** à gauche, puis Sommaire, Annulation, Retour, Répétition, Guide, Correction, Suite et **Envoi** (en vert), avec leur raccourci PC. |
| **Panneau de droite** | Plaque Info Télix ; boutons **Appeler / Raccrocher**, **Services**, **Ouvrir**, **Copier**, **Capture**, **Couleur** et **Clavier** ; compteur de **Durée** à afficheur 7 segments avec le nom du service ; voyant de ligne. |
| **Clavier Minitel** | Clavier AZERTY cliquable, masqué par défaut : bouton **Clavier** ou `Ctrl+K`. |
| **Fond d'écran** | Paysage flouté derrière les panneaux, remplaçable par une image personnelle (floutée automatiquement) ou un fond uni. |

## Clavier

### Touches de fonction

| Minitel | Clavier PC |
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
| Maj + Connexion/Fin | Maj + F9 |

**Connexion/Fin** raccroche, comme sur le terminal. **Maj + Connexion/Fin**
transmet la touche au service sans couper la communication (retour à
l'accueil de MiniPavi, par exemple).

### Saisie

- Les lettres accentuées (é, è, à, ç, ê, ô…) et les symboles £, §, °, ½ sont
  transmis comme par un clavier Minitel, via le jeu G2.
- Les flèches émettent les séquences de déplacement du curseur du Minitel 1B.
- Sur le clavier à l'écran, **Maj** s'applique à la touche suivante. Les
  lettres suivent le mode majuscules / minuscules demandé par le service.
- Hors connexion, la saisie s'affiche directement à l'écran.

Sur Mac, les touches F1 à F9 s'obtiennent avec **fn**. Les équivalents
(Entrée, Échap, Début, Fin, Page préc./suiv.) et les touches à l'écran
restent disponibles.

## Menus et options

| Menu | Commandes |
|---|---|
| **Fichier** | Connexion / Fin · Changer de service (`Ctrl+L`) · Ouvrir une page `.vdt` (`Ctrl+O`) · Enregistrer le flux reçu (`Ctrl+Maj+S`) · Capture d'écran PNG (`Ctrl+S`) · Copier le texte de l'écran (`Ctrl+Maj+C`) · Quitter (`Ctrl+Q`) |
| **Affichage** | Écran couleur ou monochrome (niveaux de gris du Minitel 1B) · Trame du tube cathodique · Clavier à l'écran (`Ctrl+K`) · Fond d'écran : paysage, image personnelle ou uni · Plein écran (`F11`) |
| **Options** | Connexion automatique au démarrage · Réinitialiser le terminal |
| **Aide** | Touches du clavier · À propos |

Les préférences (service, affichage, taille de la fenêtre) sont conservées
d'une session à l'autre.

## Ligne de commande

```text
infotelix [--server URL] [--connect] [--mono] [FICHIER.vdt]
```

| Option | Effet |
|---|---|
| `--server URL` | Service à appeler (`ws://` ou `wss://`) |
| `--connect` | Appeler le service dès le démarrage |
| `--mono` | Écran monochrome |
| `FICHIER.vdt` | Afficher une page Vidéotex enregistrée |
| `--version` | Afficher la version |

La variable d'environnement `INFOTELIX_SERVER` fixe aussi le service.

```bash
infotelix --server wss://go.minipavi.fr:8181/ --connect
```

## Ce qui est émulé

**Affichage**

- 25 rangées de 40 colonnes, rangée 0 réservée à la ligne de service.
- Cellules de 8 × 10 points, police bitmap dessinée pour l'application.
- Huit couleurs, ou les niveaux de gris du Minitel 1B.
- Clignotement, inversion vidéo, double hauteur, double largeur, double taille.
- Curseur clignotant, masquage et démasquage.

**Jeux de caractères**

- G0 alphanumérique, y compris les traits propres au Minitel (codes 0x5E, 0x60, 0x7B à 0x7E).
- G1 semi-graphique, continu et disjoint.
- G2 : accents et symboles.
- DRCS G0 et G1 : caractères 8 × 10 téléchargés par le service.

**Protocole**

- Commandes C0, séquences ESC et équivalents C1 sur 8 bits.
- Attributs de zone (fond, lignage, masquage) validés par délimiteur et
  propagés le long de la rangée, comme sur le terminal.
- Séquences CSI : déplacements, positionnement, effacements, insertion et
  suppression de caractères et de rangées, mode insertion.
- Répétition, modes page et rouleau.
- PRO1 : identification du terminal (ENQROM) et réinitialisation.
- PRO2 : mode rouleau et mode minuscules.
- PRO3 : aiguillage clavier → écran (écho local).
- Réponse à la demande de position du curseur.

## Installation depuis les sources

Prérequis : Python 3.9 ou plus récent.

**Linux et macOS**

```bash
./install.sh
```

Sous Linux, le script ajoute Info Télix au menu des applications et la
commande `infotelix` dans `~/.local/bin`.

**Windows**

Double-cliquer sur `install.bat`. Un raccourci *Info Telix* est créé dans le
menu Démarrer.

**Sans installation**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m infotelix
```

## Développement

### Organisation

| Fichier | Rôle |
|---|---|
| `src/infotelix/videotex.py` | Mémoire d'écran et décodeur Vidéotex, sans dépendance graphique |
| `src/infotelix/font.py` | Police bitmap 8 × 10 |
| `src/infotelix/screen.py` | Rendu de l'écran (Qt) |
| `src/infotelix/window.py` | Fenêtre, disposition, menus, connexion des touches |
| `src/infotelix/skin.py` | Habillage dessiné au pixel : panneaux, touches, plaque, afficheur 7 segments |
| `src/infotelix/data/fond.jpg` | Fond d'écran (généré par `packaging/make_wallpaper.py`) |
| `src/infotelix/keyboard.py` | Correspondance clavier PC → Minitel |
| `src/infotelix/connection.py` | Liaison WebSocket |
| `src/infotelix/pages.py` | Pages Vidéotex produites localement (accueil, messages) |
| `tests/` | Tests unitaires |
| `packaging/` | Icône, entrée de bureau Linux, point d'entrée PyInstaller |

### Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

### Compilation et publication

Le workflow `.github/workflows/build.yml` lance les tests, puis compile les
exécutables avec PyInstaller sur Windows, macOS et Linux, à chaque push sur
`main` et à chaque pull request. Pour chaque système, il produit aussi le
programme d'installation : l'application est compilée en dossier, emballée
par `packaging/make_payload.py` (archive xz et `manifest.json`), puis
embarquée dans l'assistant (`src/infotelix_setup`, compilé par
`packaging/setup.spec`). Le paquet MSI est construit avec WiX 5 à partir de
`packaging/msi/infotelix.wxs`, et l'image disque macOS avec `hdiutil`.
Pousser une étiquette publie une version avec les installateurs et les
archives portables :

```bash
git tag v1.1.0
git push --tags
```

## Dépannage

**Linux : « la bibliothèque système libxcb-cursor est absente »**
Concerne uniquement l'installation depuis les sources ; les exécutables la
contiennent déjà.

| Distribution | Commande |
|---|---|
| Debian, Ubuntu | `sudo apt install libxcb-cursor0` |
| Fedora | `sudo dnf install xcb-util-cursor` |
| Arch | `sudo pacman -S xcb-util-cursor` |

**« Connexion impossible » sur la ligne de service**
Vérifier l'adresse du service (*Fichier → Changer de service*), la connexion
réseau, et qu'un pare-feu n'empêche pas l'accès au port du service (8181 pour
les adresses par défaut).

**Une page s'affiche mal**
Enregistrer le flux (*Fichier → Enregistrer le flux reçu*) et joindre le
fichier `.vdt` à un ticket : il se rejoue à l'identique avec
`infotelix fichier.vdt`.

## Licence

Distribué sous licence MIT. Voir [LICENSE](LICENSE).
