"""Crea el ejecutable del juego: un único archivo que no necesita Python.

    python tools/build_exe.py

Usa PyInstaller con el sistema en el que se ejecuta, así que cada ejecutable se crea en su sistema:

    Windows -> dist/SwarmPython-X.Y.Z-windows.exe
    Linux   -> dist/SwarmPython-X.Y.Z-linux

Dentro van el intérprete de Python, pygame, el código y los recursos (assets/ y swarm/core/data/).
Al abrirlo se descomprime en una carpeta temporal y arranca (tarda unos segundos la primera vez).
Junto a cada ejecutable deja un .sha256 con su huella, para comprobar que no se ha modificado.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from swarm import __version__  # noqa: E402

DIST = os.path.join(ROOT, "dist")
WORK = os.path.join(ROOT, "build")


def sistema() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    return "macos"


def argumentos() -> list[str]:
    sep = os.pathsep                                       # ";" en Windows, ":" en Linux
    args = [
        os.path.join(ROOT, "main.py"),
        "--name", "SwarmPython",
        "--onefile",
        "--windowed",                                      # sin ventana de consola
        "--noconfirm",
        "--clean",
        "--distpath", DIST,
        "--workpath", WORK,
        "--specpath", WORK,
        "--add-data", f"{os.path.join(ROOT, 'assets')}{sep}assets",
        "--add-data", f"{os.path.join(ROOT, 'swarm', 'core', 'data')}{sep}swarm/core/data",
        # librerías que solo usan las herramientas o las pruebas: fuera, para que pese menos
        "--exclude-module", "numpy",
        "--exclude-module", "PIL",
        "--exclude-module", "pytest",
        "--exclude-module", "tkinter",
    ]
    icon = os.path.join(ROOT, "assets", "icon.ico")
    if sys.platform == "win32" and os.path.isfile(icon):
        args += ["--icon", icon]
    return args


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    try:
        import PyInstaller.__main__ as pyinstaller
    except ImportError:
        print("Falta PyInstaller: pip install -r requirements-dev.txt", file=sys.stderr)
        return 1
    print(f"Swarm Python {__version__} · ejecutable para {sistema()}")
    pyinstaller.run(argumentos())
    origen = os.path.join(DIST, "SwarmPython.exe" if sys.platform == "win32" else "SwarmPython")
    if not os.path.isfile(origen):
        print(f"PyInstaller no ha generado {origen}", file=sys.stderr)
        return 1
    final = os.path.join(DIST, f"SwarmPython-{__version__}-{sistema()}" + (".exe" if sys.platform == "win32" else ""))
    shutil.move(origen, final)
    if sys.platform != "win32":
        os.chmod(final, 0o755)
    huella = sha256(final)
    with open(final + ".sha256", "w", encoding="utf-8") as f:
        f.write(f"{huella}  {os.path.basename(final)}\n")
    print(f"Listo: {final}\nSHA-256: {huella}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
