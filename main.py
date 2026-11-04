"""Swarm Python: punto de entrada.

    python main.py                 -> juego completo (presentación y menú)
    python main.py --level 5       -> desbloquea y selecciona el nivel 5
    python main.py --level -1      -> zona de pruebas
    python main.py --fullscreen    -> pantalla completa (F11 la activa/desactiva en el juego)
"""
import argparse
import os
import sys
import traceback


def base_dir() -> str:
    # Dentro del ejecutable de PyInstaller los archivos se extraen en sys._MEIPASS
    try:
        here = os.path.dirname(os.path.abspath(str(__file__)))
    except NameError:
        here = os.getcwd()
    return getattr(sys, "_MEIPASS", here)


HERE = base_dir()
sys.path.insert(0, HERE)
# pygame instalado dentro de la carpeta del juego por jugar.bat (Python sin venv, p. ej. Laragon)
LOCAL_LIBS = os.path.join(HERE, ".pylib")
if os.path.isdir(LOCAL_LIBS):
    sys.path.insert(0, LOCAL_LIBS)

ERROR_LOG = os.path.join(HERE, "swarm_error.log")


def show_error(msg: str):
    """Con pythonw.exe no hay consola: el error se guarda en un archivo y se muestra en una ventana."""
    try:
        with open(ERROR_LOG, "w", encoding="utf-8") as f:
            f.write(msg)
    except OSError:
        pass
    print(msg, file=sys.stderr)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None, msg[-1500:] + f"\n\n(Guardado en {ERROR_LOG})", "Swarm Python - error", 0x10)
        except Exception:  # noqa: BLE001
            pass


def main():
    ap = argparse.ArgumentParser(description="Swarm Python: remake de Swarm Gold en Python")
    ap.add_argument("--level", type=int, default=None, help="nivel inicial (1-101, o -1 para la zona de pruebas)")
    ap.add_argument("--fullscreen", action="store_true", default=None)
    ap.add_argument("--assets", default=os.path.join(HERE, "assets"))
    ap.add_argument("--version", action="store_true", help="muestra la versión y sale")
    args = ap.parse_args()
    if args.version:
        from swarm import __version__
        print(__version__)
        return
    if not os.path.isdir(os.path.join(args.assets, "sprites")):
        show_error(f"No encuentro los recursos en {args.assets}.\nCopia ahí la carpeta assets "
                   "(con sprites/, Levels/, Music/, Sounds/, VO/ y fonts/).")
        sys.exit(1)
    try:
        import pygame  # noqa: F401
    except ImportError:
        show_error("Falta pygame.\n\nEn Windows abre jugar.bat; o instálalo con:\n    pip install pygame-ce\n"
                   "(ver INSTALACION.md)")
        sys.exit(1)
    from swarm.game import Game
    Game(args.assets, start_level=args.level, fullscreen=args.fullscreen).run()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        show_error("Swarm Python se ha cerrado por un error:\n\n" + traceback.format_exc())
        sys.exit(1)
