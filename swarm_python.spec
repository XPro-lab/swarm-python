# -*- mode: python ; coding: utf-8 -*-
# Receta de PyInstaller para crear el ejecutable de Swarm Python.
#
#   pyinstaller --noconfirm swarm_python.spec
#
# Resultado: dist/SwarmPython/  (carpeta con el ejecutable, Python, pygame y los recursos)
#            dist/SwarmPython.app (además, en macOS)
import os
import sys

datas = [("assets", "assets"), ("swarm/data", "swarm/data")]

a = Analysis(
    ["main.py"],
    pathex=[os.path.abspath(".")],
    datas=datas,
    excludes=["tkinter", "numpy", "PIL", "pytest"],   # no los usa el juego: ejecutable más pequeño
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="SwarmPython",
    console=False,                                    # sin ventana de terminal
    icon="assets/icon.icns" if sys.platform == "darwin" else "assets/icon.ico",
)
coll = COLLECT(exe, a.binaries, a.datas, name="SwarmPython")

if sys.platform == "darwin":
    app = BUNDLE(coll, name="SwarmPython.app", icon="assets/icon.icns",
                 bundle_identifier="es.clase.swarmpython")
