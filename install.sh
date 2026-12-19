#!/usr/bin/env bash
set -euo pipefail

# À modifier après publication du dépôt.
GITHUB_REPO_URL="https://github.com/baptistebrft/InfoTelixCLI"

APP_DIR="${HOME}/.local/opt/infotelix"
BIN_DIR="${HOME}/.local/bin"
DESKTOP_DIR="${XDG_DESKTOP_DIR:-$HOME/Desktop}"

echo "=== Installation Info Télix CLI ==="
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERREUR : Python 3 est requis. Installez Python 3.9 ou supérieur."
  exit 1
fi
if [[ -z "$GITHUB_REPO_URL" ]]; then
  echo "ERREUR : renseignez GITHUB_REPO_URL dans install.sh avant publication."
  exit 1
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "ERREUR : curl est requis."
  exit 1
fi
mkdir -p "$APP_DIR" "$BIN_DIR"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

repo="${GITHUB_REPO_URL%.git}"
archive="${repo}/archive/refs/heads/main.zip"
echo "Téléchargement de la branche main…"
curl -fL --retry 3 "$archive" -o "$tmp/project.zip"
python3 - "$tmp/project.zip" "$tmp/unpacked" <<'PY'
import sys, zipfile, pathlib
archive, target = sys.argv[1:]
with zipfile.ZipFile(archive) as z:
    z.extractall(target)
roots = list(pathlib.Path(target).iterdir())
dirs = [p for p in roots if p.is_dir()]
if len(dirs) != 1:
    raise SystemExit("Archive GitHub inattendue.")
src = dirs[0]
if not (src / "pyproject.toml").exists():
    raise SystemExit("pyproject.toml absent de l'archive.")
import shutil
shutil.copytree(src, pathlib.Path.home()/".local/opt/infotelix", dirs_exist_ok=True)
PY

python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install "$APP_DIR"
cat > "$BIN_DIR/infotelix" <<EOF
#!/usr/bin/env bash
exec "$APP_DIR/venv/bin/infotelix" "\$@"
EOF
chmod +x "$BIN_DIR/infotelix"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Ajoutez $BIN_DIR à votre PATH (ex. ~/.profile)." ;;
esac

read -r -p "Voulez-vous créer un raccourci Info Télix sur le bureau ? (Oui/Non) " answer
if [[ "$answer" =~ ^([oO][uU][iI]|[yY])$ ]]; then
  mkdir -p "$DESKTOP_DIR"
  cat > "$DESKTOP_DIR/InfoTelix.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Info Télix
Comment=Émulateur Minitel dans le terminal
Exec=$BIN_DIR/infotelix
Terminal=true
Categories=Network;Utility;
EOF
  chmod +x "$DESKTOP_DIR/InfoTelix.desktop"
  echo "Raccourci créé : $DESKTOP_DIR/InfoTelix.desktop"
fi

echo "Installation terminée. Lancez : infotelix"
echo "Désinstallation : rm -rf '$APP_DIR' '$BIN_DIR/infotelix' '$DESKTOP_DIR/InfoTelix.desktop'"
