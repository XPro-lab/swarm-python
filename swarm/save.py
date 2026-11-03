"""Guardado de opciones, progreso y tabla de récords (JSON en la carpeta del usuario).

Linux/macOS: ~/.swarm_remake/save.json
Windows:     %APPDATA%\\SwarmRemake\\save.json
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
import time

# Por defecto, como el original: Mayúsculas izquierda propulsa y Z suelta minas
DEFAULT_KEYS = {
    "left": ["LEFT", "a"],
    "right": ["RIGHT", "d"],
    "thrust": ["UP", "w", "LSHIFT"],
    "fire": ["SPACE", "RCTRL"],
    "missile": ["x", "LCTRL"],
    "mine": ["z", "c"],
    "next_weapon": ["e", "PAGEDOWN"],
    "prev_weapon": ["q", "PAGEUP"],
    "next_mine": ["TAB"],
}

DEFAULTS = {
    "settings": {
        "music_volume": 0.5,
        "sfx_volume": 0.7,
        "fullscreen": False,
        "language": "es",              # es / en
        "ship": "t77",                 # nave elegida (ver "ships" en gameplay.json)
        "player_name": "Piloto",       # nombre en el multijugador LAN
        "last_ip": "",                 # última IP a la que se conectó
        "voice_volume": 0.9,
        "low_shield_beep": True,
        "hud_size": "normal",          # normal / large
        "difficulty": "normal",    # kids / normal / hard / insane (como el original)
        "control_scheme": "keyboard",   # keyboard / mouse
        "always_thrust": False,    # opción "Always Thrust" del original
        "show_markers": True,
        # pantalla y gráficos
        "display_format": "classic",   # classic (800x600, como el original) / wide (16:9)
        "monitor": 0,
        "vsync": True,
        "fps_limit": 60,               # 60 / 120 / 144 / 0 (sin límite)
        "show_fps": False,
        "effects": 2,                  # 2 altos, 1 bajos, 0 desactivados
        "screen_shake": True,
        "camera_lookahead": True,
        "window": {},                  # posición y tamaño de la ventana
        "keys": DEFAULT_KEYS,
    },
    "progress": {"max_level": 1},
    "stats": {"games": 0, "levels_won": 0, "kills": 0, "ezt": 0, "ships_lost": 0, "play_time": 0.0,
              "best_level": 0},
    "highscores": [],              # [{"name", "score", "level", "date"}]
}

MAX_SCORES = 10
MAX_FILE_BYTES = 1_000_000          # un guardado normal ocupa ~3 KB: más grande = dañado o manipulado

# Valores permitidos de cada opción (seguridad: el archivo lo puede editar cualquiera)
CHOICES = {
    "language": {"es", "en"}, "hud_size": {"normal", "large"},
    "difficulty": {"kids", "normal", "hard", "insane"}, "control_scheme": {"keyboard", "mouse"},
    "display_format": {"classic", "wide"}, "fps_limit": {0, 60, 120, 144}, "effects": {0, 1, 2},
}
RANGES = {"music_volume": (0.0, 1.0), "sfx_volume": (0.0, 1.0), "voice_volume": (0.0, 1.0), "monitor": (0, 15)}
_NAME_RE = re.compile(r"^[a-z0-9_]{1,24}$")
_KEY_RE = re.compile(r"^[A-Za-z0-9_]{1,20}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _num_ok(v, lo, hi, integer=False) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if integer and not isinstance(v, int):
        return False
    return math.isfinite(v) and lo <= v <= hi


def sanitize(raw) -> dict:
    """Devuelve un guardado válido a partir de lo leído del disco.

    Todo lo que no tenga el tipo o el rango esperado se sustituye por el valor por defecto,
    las claves desconocidas se descartan y los textos se recortan. Así un save.json dañado o
    editado a mano nunca puede colgar el juego ni meter valores absurdos.
    """
    data = copy.deepcopy(DEFAULTS)
    if not isinstance(raw, dict):
        return data
    st_in = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}
    st = data["settings"]
    if st_in.get("indestructible") is True:                     # guardado de una versión anterior
        st["difficulty"] = "kids"
    for k, default in DEFAULTS["settings"].items():
        if k not in st_in or k in ("keys", "window"):
            continue
        v = st_in[k]
        if k in CHOICES:
            ok = v in CHOICES[k] and not isinstance(v, bool)
        elif k in RANGES:
            lo, hi = RANGES[k]
            ok = _num_ok(v, lo, hi, integer=isinstance(default, int))
        elif k == "ship":
            if v == "raptor":                    # la R-9 Raptor pasó a llamarse T66-X
                v = "t66x"
            ok = isinstance(v, str) and bool(_NAME_RE.match(v))
        elif k == "player_name":
            ok = isinstance(v, str) and 0 < len(v) <= 16 and v.isprintable()
        elif k == "last_ip":
            ok = isinstance(v, str) and bool(re.fullmatch(r"[0-9.]{0,15}", v))
        else:
            ok = type(v) is type(default)
        if ok:
            st[k] = v
    win = st_in.get("window")
    if isinstance(win, dict) and all(_num_ok(win.get(c), -100_000, 100_000, True) for c in ("x", "y", "w", "h")):
        st["window"] = {c: win[c] for c in ("x", "y", "w", "h")}
    keys = st_in.get("keys")
    if isinstance(keys, dict):
        for action in DEFAULT_KEYS:
            ks = keys.get(action)
            if isinstance(ks, list) and ks and all(isinstance(x, str) and _KEY_RE.match(x) for x in ks[:4]):
                st["keys"][action] = list(ks[:4])
    prog = raw.get("progress")
    if isinstance(prog, dict) and _num_ok(prog.get("max_level"), 1, 999, True):
        data["progress"]["max_level"] = prog["max_level"]
    stats = raw.get("stats")
    if isinstance(stats, dict):
        for k in DEFAULTS["stats"]:
            if _num_ok(stats.get(k), 0, 1e12):
                data["stats"][k] = stats[k]
    hs_out = []
    for e in raw.get("highscores", []) if isinstance(raw.get("highscores"), list) else []:
        if not isinstance(e, dict) or not isinstance(e.get("name"), str):
            continue
        if not (_num_ok(e.get("score"), 0, 10**10, True) and _num_ok(e.get("level"), -1, 999, True)):
            continue
        name = "".join(c for c in e["name"] if c.isprintable())[:12] or "???"
        date = e.get("date") if isinstance(e.get("date"), str) and _DATE_RE.match(e["date"]) else ""
        hs_out.append({"name": name, "score": e["score"], "level": e["level"], "date": date})
    hs_out.sort(key=lambda e: -e["score"])
    data["highscores"] = hs_out[:MAX_SCORES]
    return data


def default_path() -> str:
    if os.name == "nt":
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "SwarmRemake")
    else:
        base = os.path.join(os.path.expanduser("~"), ".swarm_remake")
    return os.path.join(base, "save.json")


class SaveData:
    def __init__(self, path: str | None = None):
        self.path = path or default_path()
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    # ------------------------------------------------------------ disco
    def load(self):
        self.data = copy.deepcopy(DEFAULTS)
        if not os.path.exists(self.path):
            return
        try:
            if os.path.getsize(self.path) > MAX_FILE_BYTES:
                raise ValueError("archivo demasiado grande")
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError, UnicodeDecodeError, RecursionError):
            self._keep_broken()
            return
        self.data = sanitize(raw)

    def _keep_broken(self):
        """Guardado ilegible: se aparta como save.json.bad (no se pierde ni se sobrescribe sin avisar)."""
        try:
            os.replace(self.path, self.path + ".bad")
        except OSError:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass          # sin permisos de escritura: el juego sigue funcionando

    # ------------------------------------------------------------ acceso
    @property
    def settings(self) -> dict:
        return self.data["settings"]

    @property
    def max_level(self) -> int:
        return self.data["progress"]["max_level"]

    def unlock(self, level: int):
        if level > self.max_level:
            self.data["progress"]["max_level"] = level
            self.save()

    @property
    def highscores(self) -> list:
        return self.data["highscores"]

    def qualifies(self, score: int) -> bool:
        if score <= 0:
            return False
        hs = self.highscores
        return len(hs) < MAX_SCORES or score > hs[-1]["score"]

    def add_score(self, name: str, score: int, level: int) -> int:
        """Añade una puntuación y devuelve su posición (1 = la mejor)."""
        entry = {"name": (name.strip() or "???")[:12], "score": int(score), "level": int(level),
                 "date": time.strftime("%Y-%m-%d")}
        hs = self.highscores
        hs.append(entry)
        hs.sort(key=lambda e: -e["score"])
        del hs[MAX_SCORES:]
        self.save()
        return hs.index(entry) + 1 if entry in hs else 0

    @property
    def stats(self) -> dict:
        return self.data["stats"]

    def add_stats(self, **values):
        st = self.stats
        for k, v in values.items():
            if k == "best_level":
                st[k] = max(st.get(k, 0), v)
            else:
                st[k] = st.get(k, 0) + v
        self.save()

    @property
    def screenshot_dir(self) -> str:
        return os.path.join(os.path.dirname(self.path), "capturas")

    def reset_keys(self):
        self.settings["keys"] = copy.deepcopy(DEFAULT_KEYS)
        self.save()
