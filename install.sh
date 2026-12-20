#!/usr/bin/env bash
# Installation d'Info Télix depuis les sources (Linux et macOS).
set -euo pipefail
cd "$(dirname "$0")"
root="$(pwd)"

python=""
for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
        python="$candidate"; break
    fi
done
if [ -z "$python" ]; then
    echo "Python 3.9 ou plus récent est requis." >&2
    exit 1
fi

echo "Création de l'environnement Python…"
"$python" -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
echo "Installation des dépendances (Qt)…"
.venv/bin/python -m pip install --quiet .

if [ "$(uname -s)" = "Linux" ]; then
    if ! ldconfig -p 2>/dev/null | grep -q libxcb-cursor.so.0; then
        echo
        echo "Qt a besoin de la bibliothèque système libxcb-cursor :"
        if command -v apt-get >/dev/null; then
            echo "  sudo apt install libxcb-cursor0"
        elif command -v dnf >/dev/null; then
            echo "  sudo dnf install xcb-util-cursor"
        elif command -v pacman >/dev/null; then
            echo "  sudo pacman -S xcb-util-cursor"
        fi
        echo
    fi
    mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" \
             "$HOME/.local/share/icons/hicolor/256x256/apps"
    ln -sf "$root/.venv/bin/infotelix" "$HOME/.local/bin/infotelix"
    cp packaging/icon.png "$HOME/.local/share/icons/hicolor/256x256/apps/infotelix.png"
    sed "s|^Exec=.*|Exec=$root/.venv/bin/infotelix %f|" packaging/infotelix.desktop \
        > "$HOME/.local/share/applications/infotelix.desktop"
    echo "Info Télix est installé : menu des applications, ou commande « infotelix »."
else
    echo "Info Télix est installé. Lancement : $root/.venv/bin/infotelix"
fi
