#!/usr/bin/env bash
# Crea el ejecutable en dist/SwarmPython (Linux/macOS)
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
python3 -m PyInstaller --noconfirm swarm_python.spec
python3 tools/checksums.py dist/SwarmPython          # huellas SHA-256 para comprobar la descarga
echo "Listo: dist/SwarmPython/SwarmPython"
