"""Prueba real del actualizador contra la última release publicada (la ejecuta GitHub Actions).

    SWARM_UPDATE_TOKEN=... python tools/probar_actualizacion.py 1.2.0

Hace exactamente lo que hará el juego de un jugador con una versión antigua instalada: pide la
última release del repositorio de releases (REPO), comprueba la firma del manifiesto con
PUBLIC_KEY, comprueba que la versión es la esperada, descarga el instalador y verifica su tamaño y
su SHA-256. No instala nada. Termina con código 0 si todo cuadra.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from swarm import update_config, updater  # noqa: E402

ANTIGUA = "0.0.1"                 # versión que finge tener instalada el "jugador"
INTENTOS = 4                      # GitHub a veces devuelve errores 500 sueltos: se reintenta


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    codigo = 1
    for intento in range(1, INTENTOS + 1):
        codigo = probar(argv)
        if codigo != 1 or intento == INTENTOS:
            return codigo
        espera = 30 * intento
        print(f"Intento {intento} fallido; se reintenta en {espera} s")
        time.sleep(espera)
    return codigo


def probar(argv) -> int:
    if len(argv) != 1 or updater.parse_version(argv[0]) is None:
        print("Uso: python tools/probar_actualizacion.py X.Y.Z", file=sys.stderr)
        return 2
    esperada = argv[0]
    print(f"Repositorio: {update_config.REPO} · versión esperada: {esperada} · instalada (simulada): {ANTIGUA}")
    with tempfile.TemporaryDirectory() as datos:
        up = updater.Updater(datos, current=ANTIGUA, enabled=True)
        if not up.enabled:
            print("ERROR: actualizador desactivado (REPO o PUBLIC_KEY vacíos en update_config.py)")
            return 1
        up._check()
        if up.state != "available" or up.manifest is None:
            print(f"ERROR al comprobar: estado={up.state} · {up.error}")
            return 1
        print(f"Firma correcta. Manifiesto: versión {up.manifest.version}, {up.manifest.installer}, "
              f"{up.manifest.size} bytes")
        if up.manifest.version != esperada:
            print(f"ERROR: la última release es {up.manifest.version}, no {esperada}")
            return 1
        up.download()
        if up.thread:
            up.thread.join(900)
        if up.state != "ready":
            print(f"ERROR al descargar: estado={up.state} · {up.error}")
            return 1
        print(f"Instalador descargado y verificado (SHA-256 {up.manifest.sha256[:16]}…). "
              "El juego instalado podría actualizarse.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
