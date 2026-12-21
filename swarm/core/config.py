"""Carga y validación de los parámetros de juego (swarm/data/gameplay.json).

El archivo se puede editar a mano, así que al arrancar se comprueba que tenga todas las
secciones y que los números sean números finitos dentro de un rango razonable. Si algo está
mal, el juego no arranca con valores absurdos: muestra un error que dice exactamente qué
clave hay que arreglar.
"""
import json
import math
import os

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "gameplay.json")
SECTIONS = ("world", "player", "ships", "enemies", "weapons", "missiles", "mines", "goodies", "debris", "mace",
            "endless", "powerups", "new_goodies", "score", "difficulty")
PLAYER_KEYS = ("lives", "turn_speed", "mouse_turn_speed", "thrust", "max_speed", "drag", "radius", "shield_max",
               "shield_start", "shield_pickup", "respawn_time", "invulnerable_after_respawn",
               "damage_debris_per_hit", "debris_bounce")
MAX_NUMBER = 1e7


def safe_name(path: str) -> bool:
    """Nombre de recurso seguro: relativo, sin ".." ni rutas absolutas ni caracteres de control."""
    if not isinstance(path, str) or not path or len(path) > 120:
        return False
    parts = path.replace("\\", "/").split("/")
    return (not os.path.isabs(path) and ":" not in path and all(p not in ("", ".", "..") for p in parts)
            and all(c.isprintable() for c in path))


class ConfigError(ValueError):
    pass


def _check_numbers(obj, path, problems):
    """Todos los números del archivo: finitos, no negativos (salvo desplazamientos) y no enormes."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            _check_numbers(v, f"{path}.{k}" if path else k, problems)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check_numbers(v, f"{path}[{i}]", problems)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if not math.isfinite(obj) or abs(obj) > MAX_NUMBER:
            problems.append(f"{path}: número no válido ({obj})")
        elif obj < 0 and "pattern" not in path and "engines" not in path:     # posiciones relativas a la nave
            problems.append(f"{path}: no puede ser negativo ({obj})")


def validate(cfg: dict) -> dict:
    problems = []
    for s in SECTIONS:
        if not isinstance(cfg.get(s), dict):
            problems.append(f"falta la sección '{s}'")
    if problems:
        raise ConfigError("gameplay.json: " + "; ".join(problems))
    for k in PLAYER_KEYS:
        if k not in cfg["player"]:
            problems.append(f"player.{k}: falta")
    for k in ("width", "height"):
        if not 400 <= cfg["world"].get(k, 0) <= 20000:
            problems.append(f"world.{k}: debe estar entre 400 y 20000")
    if "t77" not in cfg["ships"]:
        problems.append("ships.t77: falta la nave original")
    for sid, sh in cfg["ships"].items():
        for k in ("name", "sprite", "thrust", "life_icon"):
            if not isinstance(sh.get(k), str):
                problems.append(f"ships.{sid}.{k}: falta o no es texto")
        for k in sh.get("player", {}):
            if k not in PLAYER_KEYS:
                problems.append(f"ships.{sid}.player.{k}: clave desconocida")
        if not 0.1 <= sh.get("fire_rate", 1.0) <= 10:
            problems.append(f"ships.{sid}.fire_rate: debe estar entre 0.1 y 10")
    _check_numbers(cfg, "", problems)
    if problems:
        raise ConfigError("gameplay.json: " + "; ".join(problems[:8]))
    return cfg


def load(path: str = DEFAULT_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    for k in [k for k in cfg if k.startswith("_")]:
        cfg.pop(k)
    return validate(cfg)


CFG = load()
