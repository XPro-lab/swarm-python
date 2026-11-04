"""Estándares del proyecto (ESTANDARES.md) comprobados automáticamente."""
import ast
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PURE = ("sim.py", "level.py", "config.py", "save.py", "spatial.py", "i18n.py")   # sin pygame: se prueban sin ventana
MAX_LINE = 120


def py_files(*folders):
    for folder in folders:
        for base, dirs, files in os.walk(os.path.join(ROOT, folder)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                if f.endswith(".py"):
                    yield os.path.join(base, f)


def test_logica_sin_pygame():
    """La lógica del juego no depende de la librería gráfica (arquitectura)."""
    for name in PURE:
        tree = ast.parse(open(os.path.join(ROOT, "swarm", name), encoding="utf-8").read())
        for node in ast.walk(tree):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            assert not any(m.split(".")[0] == "pygame" for m in mods), f"{name} importa pygame"


def test_cada_modulo_explica_que_hace():
    for path in py_files("swarm", "tools"):
        tree = ast.parse(open(path, encoding="utf-8").read())
        assert ast.get_docstring(tree), f"{os.path.relpath(path, ROOT)}: falta la descripción del módulo"


def test_longitud_de_linea():
    for path in list(py_files("swarm", "tools", "tests")) + [os.path.join(ROOT, "main.py")]:
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                assert len(line.rstrip("\n")) <= MAX_LINE, f"{os.path.relpath(path, ROOT)}:{n}"
