"""Seguridad: archivos manipulados o dañados no deben colgar el juego ni salir de su carpeta."""
import json
import os
import re

import pytest

from conftest import ASSETS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_guardado_manipulado_se_sanea(tmp_path):
    from swarm.save import SaveData
    p = tmp_path / "save.json"
    p.write_text(json.dumps({
        "settings": {"music_volume": 50, "fps_limit": "rapido", "effects": True, "language": "xx",
                     "ship": "../../etc", "monitor": -3, "window": {"x": "a"}, "keys": {"fire": [5], "left": ["a"]},
                     "nueva_opcion": 1},
        "progress": {"max_level": 10 ** 12},
        "stats": {"kills": float("inf"), "games": 3},
        "highscores": [{"name": "Ana\x1b[31m" * 5, "score": 900, "level": 3, "date": "2026-10-30"},
                       {"name": 7, "score": 100}, {"name": "X", "score": -5, "level": 1}],
    }, allow_nan=True), encoding="utf-8")
    d = SaveData(str(p))
    st = d.settings
    assert st["music_volume"] == 0.5 and st["fps_limit"] == 60 and st["effects"] == 2
    assert st["language"] == "es" and st["ship"] == "t77" and st["monitor"] == 0 and st["window"] == {}
    assert st["keys"]["fire"] == ["SPACE", "RCTRL"] and st["keys"]["left"] == ["a"]
    assert "nueva_opcion" not in st
    assert d.max_level == 1 and d.stats["kills"] == 0 and d.stats["games"] == 3
    assert len(d.highscores) == 1
    assert len(d.highscores[0]["name"]) <= 12 and "\x1b" not in d.highscores[0]["name"]


def test_guardado_ilegible_se_aparta(tmp_path):
    from swarm.save import SaveData
    p = tmp_path / "save.json"
    p.write_text("{esto no es json", encoding="utf-8")
    d = SaveData(str(p))
    assert d.max_level == 1
    assert (tmp_path / "save.json.bad").exists()        # no se pierde: se aparta para revisarlo


def test_guardado_enorme_no_se_carga(tmp_path):
    from swarm.save import MAX_FILE_BYTES, SaveData
    p = tmp_path / "save.json"
    p.write_text('{"highscores": [' + ",".join(['{"name":"a","score":1,"level":1}'] * (MAX_FILE_BYTES // 30)) + "]}")
    assert SaveData(str(p)).highscores == []


def test_nivel_manipulado_tiene_limites(tmp_path):
    from swarm.level import LIMITS, parse_level
    p = tmp_path / "Level 01.ini"
    p.write_text("[START RULES]\nNUM EZT=99999999\nMAX NUM DEBRIS=inf\nMIN NUM DEBRIS=nan\nMACE LENGTH=1e300\n"
                 "[WAVE 1]\nMAX BAD GUYS=1000000\nGUYS PER MINUTE=1e99\n", encoding="latin1")
    lv = parse_level(str(p))
    assert lv.num_ezt == LIMITS["num_ezt"] and lv.debris_range == (0, 0)
    assert lv.mace_length == LIMITS["mace_length"] and lv.waves[0].max_bad_guys == LIMITS["max_bad_guys"]


@pytest.mark.parametrize("name", ["../../save", "/etc/passwd", "C:\\Windows\\win", "Player/../../x", "", "a\x00b"])
def test_recursos_no_salen_de_assets(name):
    from swarm.config import safe_name
    assert not safe_name(name)
    assert safe_name("Player/Ship") and safe_name("Death Worm Head")


def test_configuracion_invalida_da_error_claro():
    from swarm.config import ConfigError, load, validate
    cfg = load()
    cfg["player"]["max_speed"] = float("nan")
    with pytest.raises(ConfigError, match="max_speed"):
        validate(cfg)


def test_sin_codigo_peligroso():
    """El juego no ejecuta código ni comandos externos: ni eval/exec, ni pickle, ni os.system."""
    bad = re.compile(r"\b(eval|exec)\(|\bpickle\b|os\.system|subprocess|shell=True|__import__\(")
    # Única excepción: el actualizador lanza el instalador ya verificado (lista de argumentos, sin shell)
    bad_updater = re.compile(r"\b(eval|exec)\(|\bpickle\b|os\.system|shell=True|__import__\(")
    for folder in ("swarm",):
        for base, _, files in os.walk(os.path.join(ROOT, folder)):
            for f in files:
                if f.endswith(".py"):
                    rx = bad_updater if f == "updater.py" else bad
                    with open(os.path.join(base, f), encoding="utf-8") as fh:
                        for n, line in enumerate(fh, 1):
                            assert not rx.search(line), f"{f}:{n}: {line.strip()}"


def test_subprocess_solo_en_el_actualizador():
    """`subprocess` aparece únicamente en swarm/updater.py y solo con Popen de lista de argumentos."""
    users = []
    for base, _, files in os.walk(os.path.join(ROOT, "swarm")):
        for f in files:
            if f.endswith(".py"):
                with open(os.path.join(base, f), encoding="utf-8") as fh:
                    if "subprocess" in fh.read():
                        users.append(f)
    assert users == ["updater.py"]
    with open(os.path.join(ROOT, "swarm", "updater.py"), encoding="utf-8") as fh:
        src = fh.read()
    assert src.count("subprocess.Popen(") == 1 and "subprocess.run" not in src and "subprocess.call" not in src
