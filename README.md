# Info Télix CLI

**Version : 0.3.10**

Client Minitel / Vidéotex expérimental pour Linux et Windows, entièrement dans le terminal (aucune fenêtre de navigateur).

## Cette version

Le moteur de décodage a été repris autour d'une machine à états issue du protocole de référence MiniPavi/Miedit, au lieu d'interpréter les commandes de contrôle avec une série de règles approximatives.

- Grille logique **40 × 25**, ligne d'état comprise.
- Jeux G0 (alphanumérique), G1 (mosaïques) et G2 (accents/symboles français).
- Commandes C0, attributs ESC et équivalents C1 8 bits.
- Attributs série différés : fond, soulignement et masquage appliqués au délimiteur prévu.
- Couleurs, clignotement, inversion, soulignement, séparation des mosaïques et tailles doubles (rendu terminal approché).
- Positionnement US, déplacement, effacement, répétition et séquences PRO1/PRO2/PRO3 reconnues par la table de référence.
- Sélection et définition DRCS G0/G1. Les glyphes DRCS sont réduits à six sous-pixels pour rester affichables dans un terminal texte ; le rendu n'est donc pas pixel-identique à un Minitel.
- Transport WebSocket binaire et transmission des octets clavier.
- Page centrée, avec une cellule Minitel rendue sur deux colonnes de terminal.

Le terminal doit faire au moins **80 colonnes × 25 lignes** (40 avec `--compact`), plus 2 lignes pour la barre des touches si possible. Une police contenant les caractères Unicode *Sextant Blocks* (U+1FB00 à U+1FB3F) est recommandée pour les mosaïques.

## Limites connues

Info Télix reste un client expérimental : il n'a pas encore été certifié sur tous les modèles Minitel ni sur toutes les passerelles MiniPAVI. Les modes mixtes, certains contrôles avancés et les glyphes DRCS haute résolution sont approximés ou non rendus à l'identique. Les tests unitaires valident le décodeur local, pas une session réseau réelle. Un essai réel MiniPAVI reste nécessaire avant de déclarer l'émulation complète.

## Touches Minitel

| Touche PC | Touche Minitel |
|---|---|
| F1 / Entrée | Envoi |
| F2 / Page haut | Retour |
| F3 | Répétition |
| F4 / Fin | Guide |
| F5 | Annulation |
| F6 / Début | Sommaire |
| F7 / Retour arrière / Suppr | Correction |
| F8 / Page bas | Suite |
| F9 | Connexion / Fin |

Les flèches déplacent le curseur. `Ctrl+]` ou `Ctrl+C` quitte.

## Options

`--compact` (page de 40 colonnes), `--spaced` (lettres espacées), `--no-splash` (sans animation), `--no-center`, `--dump FICHIER`, `--server URL`.

## Prérequis

- Python 3.9 ou supérieur
- Linux ou Windows avec terminal ANSI
- Connexion réseau
- Terminal d’au moins 80 colonnes × 25 lignes

## Installation Linux

Depuis le dossier extrait du ZIP :

```bash
chmod +x install.sh
./install.sh
```

Installation manuelle :

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
infotelix
```

## Installation Windows

Depuis le dossier extrait du ZIP, lancer `install.bat`. Installation manuelle :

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

Serveur par défaut : `wss://cli.kozo.ovh:8181/`.

Pour choisir un autre serveur :

```bash
infotelix --server wss://go.minipavi.fr:8181/
```

Le serveur peut également être défini avec `INFOTELIX_SERVER`. `Ctrl+C` ou `Ctrl+]` quitte le programme.

Pour enregistrer les octets bruts reçus (diagnostic d'un affichage incorrect) :

```bash
infotelix --dump capture.bin
```

Pour désactiver le centrage :

```bash
infotelix --no-center
```

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Les tests couvrent les jeux G0/G1/G2, les motifs mosaïques, les attributs série, les commandes C1, les séquences PRO et DRCS, le curseur, la grille 40 × 25 et le rendu centré.

## Référence technique

Le comportement du décodeur a été vérifié en comparant les transitions du protocole avec l'émulateur MiniPavi/Miedit fourni comme référence. Info Télix utilise une implémentation Python indépendante et un rendu terminal propre.
