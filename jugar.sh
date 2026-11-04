#!/usr/bin/env bash
# Lanzador de Swarm Python (Linux / macOS).
# La primera vez crea un entorno virtual en .venv e instala pygame; después solo abre el juego.
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    echo "Preparando Swarm Python por primera vez..."
    if python3 -m venv .venv 2>/dev/null; then
        .venv/bin/python -m pip install --quiet --upgrade pip
        .venv/bin/python -m pip install --quiet -r requirements.txt
    else
        # sin el módulo venv (p. ej. ordenadores del aula): instalar solo para el usuario
        rm -rf .venv
        python3 -m pip install --user --quiet --break-system-packages -r requirements.txt \
            || python3 -m pip install --user --quiet -r requirements.txt
        exec python3 main.py "$@"
    fi
fi
exec .venv/bin/python main.py "$@"
