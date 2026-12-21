"""Lector de los niveles originales de Swarm Gold (Levels/Level NN.ini).

Formato original:
    [START RULES]                 -> reglas generales del nivel
    [WAVE 1 RULES]                -> primera oleada
    [ADDITIONAL WAVE n RULES]     -> modifica la oleada anterior a partir de START TIME

Los valores de una oleada "ADDITIONAL" se suman a los de la anterior
(solo cambian las claves que aparecen). START TIME y LEVEL TIME OUT TIME
están en segundos (el comentario del archivo dice minutos, pero los
valores reales —60, 300, 900— solo tienen sentido como segundos).
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

ENEMY_KEYS = {
    "SCOUT": "scout",
    "HARVESTER": "harvester",
    "SEED LAYER": "seed_layer",
    "CLAG BOT": "clag_bot",
    "DEFENSE DRONE": "defense_drone",
    "ELECTRO DRONE": "electro_drone",
    "EZT GUARD": "ezt_guard",
    "DEATH WORM": "death_worm",
}

GOODY_KEYS = {
    "EXTRA LIFE": "extra_life",
    "MINE": "mine",
    "ELECTRO MINE": "electro_mine",
    "COMPANION DRONE": "companion_drone",
    "RED LASER": "red_laser",
    "QUAD LASER": "quad_laser",
    "SPREAD GUN": "spread_gun",
    "RED MISSILE": "red_missile",
    "BLUE MISSILE": "blue_missile",
    "SWARMER MISSILES": "swarmer_missiles",
    "SHIELD": "shield",
}


def _norm(key: str) -> str:
    return re.sub(r"\s+", " ", key.strip().upper())


def _num(v: str, default=0):
    """Número de un .ini. Rechaza textos raros, "inf" y "nan" (un .ini manipulado no debe colgar el juego)."""
    v = str(v).strip()[:32]
    try:
        return int(v)
    except ValueError:
        try:
            f = float(v)
        except ValueError:
            return default
        return f if math.isfinite(f) else default


# Límites de seguridad: un nivel no puede pedir cantidades que congelen el juego
LIMITS = {"num_ezt": 200, "num_start_bad_guys": 200, "max_bad_guys": 200, "debris": 300, "goodies": 100,
          "mace_length": 60, "guys_per_minute": 600, "time": 36000, "bonus_points_per_second": 100000}


def _lim(x, hi, lo=0):
    return max(lo, min(hi, x))


@dataclass
class Wave:
    start_time: float = 0.0
    max_bad_guys: int = 0
    guys_per_minute: float = 0.0
    factors: dict = field(default_factory=dict)  # tipo enemigo -> peso


@dataclass
class Level:
    number: int
    name: str
    start_vo: str = ""
    win_vo: str = ""
    last_ezt_vo: str = ""
    num_ezt: int = 0
    kill_them_all: bool = False
    time_out: float = 0.0
    bonus_seconds: int = 0
    bonus_points_per_second: int = 0
    num_start_bad_guys: int = 0
    debris_range: tuple = (0, 0)
    debris_factors: dict = field(default_factory=dict)
    goody_range: tuple = (0, 0)
    goody_factors: dict = field(default_factory=dict)
    has_mace: bool = False
    mace_length: int = 0
    waves: list = field(default_factory=list)

    sandbox: bool = False
    endless: bool = False

    @property
    def kind(self) -> str:
        if self.sandbox:
            return "sandbox"
        if self.endless:
            return "endless"
        if self.kill_them_all:
            return "kill"
        if self.num_ezt > 0:
            return "ezt"
        return "bonus"

    def wave_at(self, t: float) -> Wave:
        cur = self.waves[0] if self.waves else Wave()
        for w in self.waves:
            if t >= w.start_time:
                cur = w
        return cur

    @property
    def last_wave_start(self) -> float:
        return max((w.start_time for w in self.waves), default=0.0)


def parse_sections(text: str) -> list[tuple[str, dict]]:
    sections: list[tuple[str, dict]] = []
    cur = None
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = (_norm(line[1:-1]), {})
            sections.append(cur)
        elif "=" in line and cur is not None:
            k, v = line.split("=", 1)
            cur[1][_norm(k)] = v.strip()
    return sections


def _strip_wav(v: str) -> str:
    v = v.strip()
    return os.path.splitext(v)[0] if v else ""


def parse_level(path: str) -> Level:
    with open(path, encoding="latin1") as f:
        sections = parse_sections(f.read())
    m = re.search(r"(\d+)", os.path.basename(path))
    number = int(m.group(1)) if m else 0

    start = next((s for n, s in sections if n == "START RULES"), {})
    lv = Level(number=number, name=re.sub(r"\s+", " ", start.get("LEVEL NAME", f"Level {number}")).strip())
    lv.start_vo = _strip_wav(start.get("START LEVEL VOICE OVER", ""))
    lv.win_vo = _strip_wav(start.get("TALLY WIN VOICE OVER", ""))
    lv.last_ezt_vo = _strip_wav(start.get("LAST EZT VOICE OVER", ""))
    lv.num_ezt = int(_lim(_num(start.get("NUM EZT", "0")), LIMITS["num_ezt"]))
    lv.kill_them_all = _num(start.get("LEVEL KILL THEM ALL", "0")) == 1
    lv.time_out = float(_lim(_num(start.get("LEVEL TIME OUT TIME", "0")), LIMITS["time"]))
    lv.bonus_seconds = int(_lim(_num(start.get("NUM BONUS SECONDS", "0")), LIMITS["time"]))
    lv.bonus_points_per_second = int(_lim(_num(start.get("BONUS POINTS PER SECOND", "0")),
                                          LIMITS["bonus_points_per_second"]))
    lv.num_start_bad_guys = int(_lim(_num(start.get("NUM START BAD GUYS", "0")), LIMITS["num_start_bad_guys"]))
    lv.has_mace = _num(start.get("HAS MACE", "0")) == 1
    lv.mace_length = int(_lim(_num(start.get("MACE LENGTH", "0")), LIMITS["mace_length"]))
    dmin, dmax = (int(_lim(_num(start.get(k, "0")), LIMITS["debris"])) for k in ("MIN NUM DEBRIS", "MAX NUM DEBRIS"))
    gmin, gmax = (int(_lim(_num(start.get(k, "0")), LIMITS["goodies"])) for k in ("MIN NUM GOODIES", "MAX NUM GOODIES"))
    lv.debris_range = (min(dmin, dmax), max(dmin, dmax))
    lv.goody_range = (min(gmin, gmax), max(gmin, gmax))
    for k, v in start.items():
        if k.startswith("DEBRIS ") and k.endswith(" FACTOR"):
            name = k[len("DEBRIS "):-len(" FACTOR")].title()   # "ROCK JUNK 1" -> "Rock Junk 1"
            w = _num(v)
            if w > 0:
                lv.debris_factors[name] = w
        elif k.startswith("GOODY ") and k.endswith(" FACTOR"):
            name = k[len("GOODY "):-len(" FACTOR")]
            if name in GOODY_KEYS and _num(v) > 0:
                lv.goody_factors[GOODY_KEYS[name]] = _num(v)

    prev = None
    for n, s in sections:
        if "WAVE" not in n:
            continue
        w = Wave() if prev is None else Wave(prev.start_time, prev.max_bad_guys,
                                             prev.guys_per_minute, dict(prev.factors))
        if "START TIME" in s:
            w.start_time = float(_lim(_num(s["START TIME"]), LIMITS["time"]))
        if "MAX BAD GUYS" in s:
            w.max_bad_guys = int(_lim(_num(s["MAX BAD GUYS"]), LIMITS["max_bad_guys"]))
        if "GUYS PER MINUTE" in s:
            w.guys_per_minute = float(_lim(_num(s["GUYS PER MINUTE"]), LIMITS["guys_per_minute"]))
        for k, v in s.items():
            if k.endswith(" FACTOR"):
                name = k[:-len(" FACTOR")]
                if name in ENEMY_KEYS:
                    w.factors[ENEMY_KEYS[name]] = _num(v)
        lv.waves.append(w)
        prev = w
    if not lv.waves:
        lv.waves.append(Wave())
    return lv


def load_all(levels_dir: str) -> list[Level]:
    out = []
    for fn in os.listdir(levels_dir):
        # Solo "Level NN.ini"; se omite la plantilla de referencia del editor.
        if re.fullmatch(r"(?i)level \d+\.ini", fn):
            out.append(parse_level(os.path.join(levels_dir, fn)))
    out.sort(key=lambda l: l.number)
    return out


def sandbox_level() -> Level:
    """Nivel -1: zona de pruebas para probar libremente todas las armas y mejoras."""
    return Level(number=-1, name="Zona de pruebas", sandbox=True, waves=[Wave()])


def endless_level() -> Level:
    """Modo oleadas infinitas (solo o multijugador LAN): asteroides y mejoras, sin EZT ni portal.

    Las oleadas no vienen del .ini: las genera la simulación (World._update_waves) y cada una es
    más dura que la anterior.
    """
    return Level(number=0, name="Oleadas infinitas", endless=True, waves=[Wave()],
                 debris_range=(10, 16), debris_factors={"Rock 1": 3, "Rock 2": 3, "Rock Junk 1": 1, "Rock 3": 1},
                 goody_range=(3, 5),
                 goody_factors={"shield": 4, "red_laser": 2, "quad_laser": 1.5, "spread_gun": 1.5, "red_missile": 1.5,
                                "blue_missile": 1.5, "swarmer_missiles": 1, "mine": 1, "electro_mine": 1,
                                "companion_drone": 1, "extra_life": 0.6})
