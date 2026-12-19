#!/usr/bin/env bash
# Installateur Info Télix CLI — avec animations
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${HOME}/.local/opt/infotelix"
BIN_DIR="${HOME}/.local/bin"
DESKTOP_DIR="${XDG_DESKTOP_DIR:-$HOME/Desktop}"
LOG="$(mktemp -t infotelix-install.XXXXXX)"

# ---------- Présentation ----------
if [[ -t 1 ]]; then
  Y=$'\e[38;2;255;215;0m'; C=$'\e[38;2;0;210;255m'; G=$'\e[38;2;0;255;120m'
  R=$'\e[38;2;255;70;70m'; D=$'\e[38;2;150;150;150m'; B=$'\e[1m'; Z=$'\e[0m'
  ANIM=1
else
  Y=""; C=""; G=""; R=""; D=""; B=""; Z=""; ANIM=0
fi
TOTAL=7; CURRENT=0
FRAMES=('⠋' '⠙' '⠹' '⠸' '⠼' '⠴' '⠦' '⠧' '⠇' '⠏')

cleanup() { [[ $ANIM -eq 1 ]] && printf '\e[?25h'; }
trap cleanup EXIT
trap 'printf "\n%s\n" "${R}Installation interrompue.${Z}"; exit 130' INT

banner() {
  local lines=(
    " ___ _   _ _____ ___    _____ _____ _     _____  __"
    "|_ _| \\ | |  ___/ _ \\  |_   _| ____| |   |_ _\\ \\/ /"
    " | ||  \\| | |_ | | | |   | | |  _| | |    | | \\  / "
    " | || |\\  |  _|| |_| |   | | | |___| |___ | | /  \\ "
    "|___|_| \\_|_|   \\___/    |_| |_____|_____|___/_/\\_\\"
  )
  local colors=("$Y" "$Y" "$G" "$C" "$C")
  [[ $ANIM -eq 1 ]] && printf '\e[2J\e[H\e[?25l'
  printf '\n'
  printf '%s%s%s\n' "$D" "                                ´" "$Z"
  local i
  for i in "${!lines[@]}"; do
    printf '%s%s%s\n' "${colors[$i]}" "${lines[$i]}" "$Z"
    [[ $ANIM -eq 1 ]] && sleep 0.07
  done
  printf '\n  %sInstallation du client Minitel / Vidéotex%s\n\n' "$B" "$Z"
}

progress() {  # barre globale
  local filled=$(( CURRENT * 28 / TOTAL )) bar="" i
  for ((i = 0; i < 28; i++)); do
    if (( i < filled )); then bar+="█"; else bar+="░"; fi
  done
  printf '  %s[%s]%s %d/%d\n' "$C" "$bar" "$Z" "$CURRENT" "$TOTAL"
}

# step "libellé" commande args…  — exécute en arrière-plan avec un spinner
step() {
  local label="$1"; shift
  CURRENT=$((CURRENT + 1))
  "$@" >>"$LOG" 2>&1 &
  local pid=$! i=0
  if [[ $ANIM -eq 1 ]]; then
    while kill -0 "$pid" 2>/dev/null; do
      printf '\r  %s%s%s %s' "$Y" "${FRAMES[i % 10]}" "$Z" "$label"
      sleep 0.08; i=$((i + 1))
    done
  fi
  if wait "$pid"; then
    printf '\r  %s✔%s %s\e[K\n' "$G" "$Z" "$label"
  else
    printf '\r  %s✘%s %s\e[K\n' "$R" "$Z" "$label"
    printf '\n%sÉchec. Dernières lignes du journal (%s) :%s\n' "$R" "$LOG" "$Z"
    tail -n 15 "$LOG"
    [[ "$label" == *venv* ]] && printf '\n%sSous Debian/Ubuntu/Mint : sudo apt install python3-venv%s\n' "$Y" "$Z"
    exit 1
  fi
  progress
}

banner

# ---------- Vérifications ----------
if ! command -v python3 >/dev/null 2>&1; then
  echo "${R}ERREUR : Python 3.9 ou supérieur est requis.${Z}"; exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
  echo "${R}ERREUR : Python 3.9 ou supérieur est requis (trouvé : $(python3 -V)).${Z}"; exit 1
fi
if [[ ! -f "$SCRIPT_DIR/pyproject.toml" ]]; then
  echo "${R}ERREUR : pyproject.toml introuvable. Extrayez tout le ZIP avant de lancer install.sh.${Z}"; exit 1
fi

# ---------- Installation ----------
write_launcher() {
  mkdir -p "$BIN_DIR"
  cat > "$BIN_DIR/infotelix" <<EOF
#!/usr/bin/env bash
exec "$APP_DIR/venv/bin/infotelix" "\$@"
EOF
  chmod +x "$BIN_DIR/infotelix"
}

step "Vérification de Python ($(python3 -V 2>&1))" python3 --version
step "Copie des fichiers"                          bash -c "mkdir -p '$APP_DIR' && cp -a '$SCRIPT_DIR/.' '$APP_DIR/'"
step "Création de l'environnement virtuel (venv)"  python3 -m venv "$APP_DIR/venv"
step "Mise à jour de pip"                          "$APP_DIR/venv/bin/python" -m pip install --upgrade pip
step "Installation d'Info Télix et des dépendances" "$APP_DIR/venv/bin/python" -m pip install "$APP_DIR"
step "Création de la commande « infotelix »"       write_launcher
step "Vérification de l'installation"              "$APP_DIR/venv/bin/infotelix" --version

# ---------- Raccourci bureau ----------
printf '\n'
read -r -p "  Créer un raccourci Info Télix sur le bureau ? (Oui/Non) " answer
if [[ "$answer" =~ ^([oO][uU][iI]|[oO]|[yY]([eE][sS])?)$ ]]; then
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
  printf '  %s✔%s Raccourci créé sur le bureau\n' "$G" "$Z"
fi

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) printf '\n  %sAjoutez %s à votre PATH (par exemple dans ~/.profile).%s\n' "$Y" "$BIN_DIR" "$Z" ;;
esac

# ---------- Fin ----------
printf '\n'
printf '%s' "$C"
cat <<'ART'
      ┌─────────────────────┐
      │ ┌─────────────────┐ │
      │ │  3615  INFOTELIX│ │
      │ │  _              │ │
      │ └─────────────────┘ │
      │  ▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪▪  │
      └─────────────────────┘
ART
printf '%s' "$Z"
printf '\n  %sInstallation terminée !%s Ouvrez un nouveau terminal puis lancez : %sinfotelix%s\n' "$G$B" "$Z" "$Y" "$Z"
printf '  %sDésinstallation : rm -rf "%s" "%s/infotelix" "%s/InfoTelix.desktop"%s\n\n' "$D" "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$Z"
rm -f "$LOG"
