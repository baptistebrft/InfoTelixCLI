# Info Télix CLI

Client expérimental Minitel/Vidéotex pour Windows et Linux, exécuté entièrement dans un terminal.

## État et limites connues

Cette livraison fournit une connexion WebSocket, un modèle d'écran 40×24, un parseur incrémental d'un sous-ensemble des commandes Minitel documentées, un rendu ANSI et une gestion clavier/terminal multiplateforme. Les touches directionnelles et les touches F1 à F4 sont traduites vers quelques codes Minitel usuels.

**Ce n'est pas encore un émulateur certifié fidèle à tous les terminaux Minitel.** Les jeux de caractères nationaux, les attributs globaux avancés, le mode mixte, la gestion complète des mosaïques CEPT2 (formes disjointes/continues), les séquences de terminal M2 et toutes les touches de fonction restent à compléter et à valider avec des captures de référence. Le rendu des mosaïques utilise les six points Braille Unicode pour représenter les six blocs de chaque cellule dans un terminal texte. Cela améliore nettement le rendu, mais reste une approximation : la séparation exacte, les DRCS et les particularités de chaque terminal ne sont pas reproduits à l’identique. Cette version ne doit donc pas être présentée comme remplissant déjà l'objectif de fidélité absolue.

Le protocole MiniPAVI est un flux binaire transporté sur WebSocket. Cette application transmet les touches sous forme de trames binaires et ne journalise pas les octets reçus.

## Prérequis

- Python 3.9 ou supérieur
- Connexion réseau
- Terminal ANSI : Windows Terminal recommandé sous Windows 10/11 ; terminal compatible ANSI sous Linux
- Au moins 80 colonnes × 25 lignes

## Publication sur GitHub

1. Extrayez `InfoTelix.zip`.
2. Créez un dépôt GitHub public vide.
3. Publiez le contenu du dossier `InfoTelix` à la racine de la branche `main`.
4. Dans `install.sh` et `install.bat`, renseignez la variable `GITHUB_REPO_URL` avec l'URL HTTPS réelle du dépôt, par exemple `https://github.com/UTILISATEUR/DEPOT` (remplacez par votre vraie URL).
5. Commitez ces deux modifications.

Aucune URL de dépôt n'est préremplie volontairement.

## Installation Linux

```bash
chmod +x install.sh
./install.sh
```

L'installateur crée un environnement virtuel sous `~/.local/opt/infotelix` et la commande sous `~/.local/bin/infotelix`. Si `~/.local/bin` n'est pas dans le PATH, ajoutez-le à votre profil shell puis ouvrez un nouveau terminal.

## Installation Windows

Ouvrez PowerShell ou CMD dans le dossier contenant `install.bat`, puis exécutez :

```bat
install.bat
```

Python 3 doit être installé et accessible via le lanceur `py`. L'installateur ajoute le dossier de commande au PATH utilisateur avec `setx` ; ouvrez un nouveau terminal ensuite. Windows Terminal est recommandé ; l'ancien CMD peut avoir un rendu ANSI/couleurs moins homogène.

## Utilisation

```bash
infotelix
```

Serveur par défaut : `wss://cli.kozo.ovh:8181/`.

Pour tester une autre adresse sans modifier les fichiers :

```bash
infotelix --server wss://cli.kozo.ovh:8181/
```

Ou définir `INFOTELIX_SERVER` dans l'environnement.

`Ctrl+C` ou `Ctrl+]` quitte l'application. L'état du terminal est restauré à la fermeture.

## Désinstallation

Linux :

```bash
rm -rf ~/.local/opt/infotelix ~/.local/bin/infotelix
rm -f ~/Desktop/InfoTelix.desktop
```

Windows : supprimez `%LOCALAPPDATA%\Programs\InfoTelix`, `%LOCALAPPDATA%\InfoTelix-bin` et le raccourci éventuel. Retirez aussi `%LOCALAPPDATA%\InfoTelix-bin` du PATH utilisateur via les paramètres Windows.

## Dépendances

`websocket-client` uniquement.

## Tests

Les tests unitaires vérifient la taille de grille, le texte, l'effacement, le positionnement du curseur, la répétition et un sous-ensemble des attributs de couleur. La syntaxe des scripts shell est vérifiable localement ; l'installateur Windows n'a pas été exécuté sous Windows. La connexion à `cli.kozo.ovh` et le comportement complet du service distant doivent être testés depuis un poste disposant d'un accès réseau ; ils ne sont pas déclarés validés dans cette archive.

## Références

- MiniPAVI : https://github.com/ludosevilla/minipavi
- Site MiniPAVI : https://www.minipavi.fr/
