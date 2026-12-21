#!/usr/bin/env bash
# Crea un acceso directo con icono en el menú de aplicaciones (Linux), sin permisos de administrador.
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
cat > "$APPS/swarm-python.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Swarm Python
Comment=Remake de Swarm Gold en Python
Exec="$DIR/jugar.sh"
Path=$DIR
Icon=$DIR/assets/icon.png
Terminal=false
Categories=Game;ArcadeGame;
EOF
chmod +x "$APPS/swarm-python.desktop" "$DIR/jugar.sh"
# copia también al escritorio si existe
for d in "$HOME/Escritorio" "$HOME/Desktop"; do
    if [ -d "$d" ]; then
        cp "$APPS/swarm-python.desktop" "$d/"
        chmod +x "$d/swarm-python.desktop"
        gio set "$d/swarm-python.desktop" metadata::trusted true 2>/dev/null || true
    fi
done
echo "Acceso directo creado: búscalo como 'Swarm Python' en el menú de aplicaciones."
