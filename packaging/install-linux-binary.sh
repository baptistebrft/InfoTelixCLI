#!/usr/bin/env bash
# Installe Info Télix (binaire précompilé) pour l'utilisateur courant.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
bin="$HOME/.local/bin"
apps="$HOME/.local/share/applications"
icons="$HOME/.local/share/icons/hicolor/256x256/apps"
mkdir -p "$bin" "$apps" "$icons"
install -m 755 "$here/infotelix" "$bin/infotelix"
install -m 644 "$here/icon.png" "$icons/infotelix.png"
sed "s|^Exec=.*|Exec=$bin/infotelix %f|" "$here/infotelix.desktop" > "$apps/infotelix.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$apps" >/dev/null 2>&1 || true
echo "Info Télix est installé : menu des applications, ou commande « infotelix »."
