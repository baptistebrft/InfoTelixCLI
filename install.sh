#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${HOME}/.local/opt/infotelix"
BIN_DIR="${HOME}/.local/bin"
DESKTOP_DIR="${XDG_DESKTOP_DIR:-$HOME/Desktop}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERREUR : Python 3.9 ou supérieur est requis."
  exit 1
fi
if [[ ! -f "$SCRIPT_DIR/pyproject.toml" ]]; then
  echo "ERREUR : pyproject.toml introuvable. Extrayez tout le ZIP avant de lancer install.sh."
  exit 1
fi

mkdir -p "$APP_DIR" "$BIN_DIR"
cp -a "$SCRIPT_DIR/." "$APP_DIR/"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/python" -m pip install --upgrade pip
"$APP_DIR/venv/bin/python" -m pip install "$APP_DIR"

cat > "$BIN_DIR/infotelix" <<EOF
#!/usr/bin/env bash
exec "$APP_DIR/venv/bin/infotelix" "\$@"
EOF
chmod +x "$BIN_DIR/infotelix"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Ajoutez $BIN_DIR à votre PATH (par exemple dans ~/.profile)." ;;
esac

read -r -p "Créer un raccourci Info Télix sur le bureau ? (Oui/Non) " answer
if [[ "$answer" =~ ^([oO][uU][iI]|[yY])$ ]]; then
  mkdir -p "$DESKTOP_DIR"
  cat > "$DESKTOP_DIR/InfoTelix.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Info Télix
Comment=Client Minitel dans le terminal
Exec=$BIN_DIR/infotelix
Terminal=true
Categories=Network;Utility;
EOF
  chmod +x "$DESKTOP_DIR/InfoTelix.desktop"
fi

echo "Installation terminée. Ouvrez un nouveau terminal puis lancez : infotelix"
echo "Désinstallation : rm -rf '$APP_DIR' '$BIN_DIR/infotelix' '$DESKTOP_DIR/InfoTelix.desktop'"
