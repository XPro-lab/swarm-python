"""Compila el juego con Nuitka y deja el resultado en dist/SwarmPython (como PyInstaller).

    python tools/build_nuitka.py

Nuitka traduce el código Python a C y lo compila: el ejecutable no lleva el bytecode de Python,
así que es mucho más difícil sacar el código fuente que con PyInstaller (y suele arrancar algo
más rápido). Tarda bastante más en compilar (10-20 min).

Necesita un compilador de C. En GitHub Actions (Windows) usa el de Visual Studio, que ya está
instalado. En un PC sin compilador, Nuitka ofrece descargar uno (--assume-yes-for-downloads).
Para una compilación rápida de prueba sigue sirviendo PyInstaller (build.bat / build.sh).
"""
from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - solo lanza Nuitka con argumentos fijos
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from swarm import __version__  # noqa: E402

SALIDA = os.path.join(ROOT, "build", "nuitka")
DESTINO = os.path.join(ROOT, "dist", "SwarmPython")
NO_INCLUIR = ("numpy", "PIL", "pytest", "tkinter", "nuitka")      # solo herramientas: no van en el juego


def argumentos() -> list[str]:
    windows = sys.platform == "win32"
    nombre = "SwarmPython.exe" if windows else "SwarmPython"
    args = [
        sys.executable, "-m", "nuitka", "main.py",
        "--standalone",
        "--assume-yes-for-downloads",
        f"--output-dir={SALIDA}",
        f"--output-filename={nombre}",
        "--include-data-dir=assets=assets",
        "--include-data-dir=swarm/data=swarm/data",
        "--product-name=Swarm Python",
        "--company-name=Swarm Python",
        "--file-description=Swarm Python",
        f"--file-version={__version__}.0",
        f"--product-version={__version__}.0",
    ]
    args += [f"--nofollow-import-to={m}" for m in NO_INCLUIR]
    # pygame intenta importar numpy de forma opcional: que vea un ImportError normal ("no está") y no
    # el error especial de Nuitka para módulos excluidos, que pygame no espera y lo rompe al iniciar.
    args += ["--no-deployment-flag=excluded-module-usage"]
    if windows:
        # attach: sin ventana de consola al jugar, pero con salida si se lanza desde una terminal
        args += ["--windows-console-mode=attach", "--windows-icon-from-ico=assets/icon.ico"]
    return args


def main() -> int:
    print(f"Compilando Swarm Python {__version__} con Nuitka (tarda varios minutos)...")
    r = subprocess.run(argumentos(), cwd=ROOT)                       # nosec B603 - lista fija
    if r.returncode != 0:
        print("Nuitka ha fallado.", file=sys.stderr)
        return r.returncode
    compilado = os.path.join(SALIDA, "main.dist")
    if not os.path.isdir(compilado):
        print(f"No encuentro {compilado}", file=sys.stderr)
        return 1
    if os.path.isdir(DESTINO):
        shutil.rmtree(DESTINO)
    os.makedirs(os.path.dirname(DESTINO), exist_ok=True)
    shutil.move(compilado, DESTINO)
    print(f"Listo: {DESTINO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
