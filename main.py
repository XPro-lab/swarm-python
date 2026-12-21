"""Swarm Python: punto de entrada.

    python main.py                 -> juego completo (presentación y menú)
    python main.py --level 5       -> desbloquea y selecciona el nivel 5
    python main.py --level -1      -> zona de pruebas
    python main.py --fullscreen    -> pantalla completa (F11 la activa/desactiva en el juego)
    python main.py --version       -> muestra la versión y sale

También se puede arrancar con `python -m swarm`.
"""
import argparse
import os
import sys
import traceback


def base_dir() -> str:
    # Dentro del ejecutable (PyInstaller, un solo archivo) los recursos se extraen en sys._MEIPASS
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

FROZEN = bool(getattr(sys, "frozen", False))
# El registro de errores va junto al ejecutable (la carpeta de _MEIPASS se borra al cerrar)
ERROR_LOG = os.path.join(os.path.dirname(sys.executable) if FROZEN else HERE, "swarm_error.log")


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


def self_test(report_path: str) -> int:
    """Comprueba que el ejecutable compilado tiene todo lo necesario (lo usa GitHub Actions).

    Escribe el resultado en `report_path` (el .exe no tiene consola) y devuelve 0 si todo va bien.
    """
    from swarm import __version__
    lines, ok = [], True

    def need(cond, msg):
        if not cond:
            raise AssertionError(msg)
        return True

    def pygame_ok():
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        import pygame
        pygame.init()
        pygame.display.set_mode((64, 64))
        pygame.font.Font(None, 12)
        pygame.quit()
        return pygame.version.ver

    checks = [
        ("versión", lambda: __version__),
        ("recursos", lambda: need(os.path.isdir(os.path.join(HERE, "assets", "sprites"))
                                  and os.path.isfile(os.path.join(HERE, "swarm", "core", "data", "gameplay.json")),
                                  f"faltan assets/ o swarm/core/data/ en {HERE}")),
        ("datos de juego", lambda: need(bool(__import__("swarm.core.config", fromlist=["CFG"]).CFG.get("ships")),
                                        "gameplay.json sin naves")),
        ("ejecutable", lambda: need(FROZEN, "no se reconoce como ejecutable")),
        ("pygame", pygame_ok),
    ]
    for name, fn in checks:
        try:
            lines.append(f"OK   {name}: {fn()}")
        except Exception as e:  # noqa: BLE001
            ok = False
            lines.append(f"FAIL {name}: {type(e).__name__}: {e}")
    lines.append("RESULTADO: " + ("OK" if ok else "FALLO"))
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="Swarm Python: remake de Swarm Gold en Python")
    ap.add_argument("--level", type=int, default=None, help="nivel inicial (1-101, o -1 para la zona de pruebas)")
    ap.add_argument("--fullscreen", action="store_true", default=None)
    ap.add_argument("--assets", default=os.path.join(HERE, "assets"))
    ap.add_argument("--version", action="store_true", help="muestra la versión y sale")
    ap.add_argument("--self-test", metavar="INFORME", help="comprueba el ejecutable y escribe el informe")
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test(args.self_test))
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
    from swarm.ui.game import Game
    Game(args.assets, start_level=args.level, fullscreen=args.fullscreen).run()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        show_error("Swarm Python se ha cerrado por un error:\n\n" + traceback.format_exc())
        sys.exit(1)
