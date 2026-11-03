"""Simulación del juego en Python puro (sin pygame).

Todo lo que ocurre en la partida vive aquí: física con inercia y mundo
toroidal, armas, enemigos, oleadas, objetivos y puntuación. La capa de
pygame (game.py / render.py) solo dibuja el estado y traduce el teclado o el
mando a `Input`. Gracias a eso la simulación se prueba sin ventana (tests/).

Ángulos: grados en coordenadas de pantalla (y hacia abajo), 0 = derecha,
creciendo en sentido horario. Coincide con los sprites originales de 32
direcciones: el frame k apunta a k * 11.25 grados.

Los parámetros (velocidades, vida, daño...) están en swarm/data/gameplay.json.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .config import CFG
from .level import Level
from .spatial import SpatialHash

WORLD_W = CFG["world"]["width"]
WORLD_H = CFG["world"]["height"]
P = CFG["player"]
SHIPS = CFG["ships"]
SHIP_ORDER = list(SHIPS)


def ship_params(ship: str) -> dict:
    """Valores del jugador para una nave: los generales más los propios de esa nave."""
    return {**P, **SHIPS.get(ship, SHIPS["t77"])["player"]}
ENEMIES = CFG["enemies"]
WEAPONS = CFG["weapons"]
MISSILES = CFG["missiles"]
MINES = CFG["mines"]
DEBRIS = CFG["debris"]
SCORE = CFG["score"]
MAX_TARGET_RADIUS = max([e["radius"] for e in ENEMIES.values()] + [d["radius"] for d in DEBRIS.values()])

# ---------------------------------------------------------------- utilidades


def wrap_delta(d: float, size: float) -> float:
    """Diferencia más corta en un eje que da la vuelta."""
    return (d + size / 2) % size - size / 2


def delta(ax, ay, bx, by):
    return wrap_delta(bx - ax, WORLD_W), wrap_delta(by - ay, WORLD_H)


def dist(a, b):
    dx, dy = delta(a.x, a.y, b.x, b.y)
    return math.hypot(dx, dy)


def dist_xy(ax, ay, bx, by):
    dx, dy = delta(ax, ay, bx, by)
    return math.hypot(dx, dy)


def angle_to(a, b):
    dx, dy = delta(a.x, a.y, b.x, b.y)
    return math.degrees(math.atan2(dy, dx))


def ang_diff(a, b):
    return (b - a + 180) % 360 - 180


def vec(angle, speed):
    r = math.radians(angle)
    return math.cos(r) * speed, math.sin(r) * speed


def steer(current, target, max_step):
    return current + max(-max_step, min(max_step, ang_diff(current, target)))


@dataclass
class Input:
    left: bool = False
    right: bool = False
    thrust: bool = False
    fire: bool = False
    missile: bool = False
    mine: bool = False
    aim: float | None = None        # control con ratón: ángulo hacia el que debe mirar la nave
    select: str | None = None       # elegir un arma concreta ("red_laser", "mine"...)
    cycle_gun: int = 0              # +1 / -1: siguiente / anterior arma (rueda del ratón)
    cycle_mine: int = 0             # cambiar de tipo de mina


GUN_ORDER = ["default", "red_laser", "quad_laser", "spread_gun", "railgun"]
# objetos nuevos del remake que no son armas: bomba nova (instantánea) y mejoras con tiempo
POWERUPS = CFG["powerups"]
TIMED_POWERS = ("afterburner", "reflector", "magnet")
NEW_GOODIES = CFG["new_goodies"]
MISSILE_ORDER = ["red_missile", "blue_missile", "swarmer_missiles"]
MINE_ORDER = ["mine", "electro_mine"]
DIFFICULTY = CFG["difficulty"]


# ---------------------------------------------------------------- entidades

_ids = iter(range(1, 10 ** 9))


@dataclass
class Entity:
    kind: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    radius: float = 10.0
    hp: float = 1.0
    age: float = 0.0
    life: float = 0.0          # 0 = infinita
    dead: bool = False
    team: str = "neutral"      # player / enemy / neutral
    damage: float = 1.0
    data: dict = field(default_factory=dict)
    id: int = field(default_factory=lambda: next(_ids))

    def step(self, dt):
        self.x = (self.x + self.vx * dt) % WORLD_W
        self.y = (self.y + self.vy * dt) % WORLD_H
        self.age += dt
        if self.life and self.age >= self.life:
            self.dead = True


def weighted(rng: random.Random, factors: dict):
    items = [(k, v) for k, v in factors.items() if v > 0]
    if not items:
        return None
    total = sum(v for _, v in items)
    r = rng.uniform(0, total)
    for k, v in items:
        r -= v
        if r <= 0:
            return k
    return items[-1][0]


# ---------------------------------------------------------------- la maza


class Mace:
    """Bola con cadena enganchada a la nave (niveles con HAS MACE = 1).

    Física de cuerda por integración de Verlet: cada eslabón guarda su posición
    actual y la anterior, y después se corrigen las distancias entre eslabones
    varias veces. Las coordenadas no dan la vuelta al mundo: se mantienen
    "desenrolladas" cerca de la nave y se desplazan cuando la nave cruza el borde.
    """

    def __init__(self, ship: Entity, length_units: int):
        cfg = CFG["mace"]
        self.n = max(6, cfg["links"] if not length_units else length_units // 3)
        self.seg = max(6.0, (length_units or 40) * 3.6 / self.n)
        self.ball_r = cfg["ball_radius"]
        self.mass = cfg["ball_mass"]
        bx, by = vec(ship.angle + 180, 1)
        self.pts = [(ship.x + bx * self.seg * i, ship.y + by * self.seg * i) for i in range(self.n + 1)]
        self.prev = list(self.pts)
        self.taut = 0.0
        self.dt = 1 / 60

    def shift(self, dx, dy):
        self.pts = [(x + dx, y + dy) for x, y in self.pts]
        self.prev = [(x + dx, y + dy) for x, y in self.prev]

    def update(self, dt, ship: Entity):
        damp = 0.985
        new = []
        for (x, y), (px, py) in zip(self.pts, self.prev):
            new.append((x + (x - px) * damp, y + (y - py) * damp))
        self.prev = self.pts
        pts = new
        hx, hy = vec(ship.angle + 180, 14)
        anchor = (ship.x + hx, ship.y + hy)
        stretch = 0.0
        for _ in range(8):
            pts[0] = anchor
            for i in range(self.n):
                (x1, y1), (x2, y2) = pts[i], pts[i + 1]
                dx, dy = x2 - x1, y2 - y1
                d = math.hypot(dx, dy) or 1e-6
                diff = (d - self.seg) / d
                stretch = max(stretch, d - self.seg)
                if i == 0:
                    w1, w2 = 0.0, 1.0
                elif i + 1 == self.n:
                    w1, w2 = self.mass / (self.mass + 1), 1 / (self.mass + 1)
                else:
                    w1, w2 = 0.5, 0.5
                pts[i] = (x1 + dx * diff * w1, y1 + dy * diff * w1)
                pts[i + 1] = (x2 - dx * diff * w2, y2 - dy * diff * w2)
        pts[0] = anchor
        self.pts = pts
        self.taut = stretch
        self.dt = dt

    @property
    def ball(self):
        return self.pts[-1]

    @property
    def ball_speed(self):
        """Velocidad de la bola en píxeles por segundo."""
        (x, y), (px, py) = self.pts[-1], self.prev[-1]
        return math.hypot(x - px, y - py) / max(1e-6, self.dt)


# ---------------------------------------------------------------- el mundo


# Lo que es propio de cada jugador. World los expone como atributos (self.shield, self.ship...)
# del piloto "actual" (self.cur): así el mismo código sirve para uno o varios jugadores.
PILOT_FIELDS = ("ship", "ship_type", "ship_spec", "P", "shield", "invuln", "hit_flash", "respawn", "cool",
                "thrusting", "guns", "weapon", "missile_stock", "missile_kind", "mine_stock", "mine_kind", "mace",
                "lives", "power")
MAX_PLAYERS = 4


class Pilot:
    """Un jugador: su nave, escudo, vidas, armas y puntuación."""

    def __init__(self, pid: int, ship_type: str = "t77", name: str = "", x: float = 0.0, y: float = 0.0):
        self.pid = pid
        self.name = name
        self.ship_type = ship_type if ship_type in SHIPS else "t77"
        self.ship_spec = SHIPS[self.ship_type]
        self.P = ship_params(self.ship_type)
        self.ship = Entity("ship", x, y, angle=-90, radius=self.P["radius"], team="player", data={"pid": pid})
        self.shield = float(self.P["shield_start"])
        self.invuln = 2.0
        self.hit_flash = 0.0
        self.respawn = 0.0
        self.cool = {"fire": 0.0, "missile": 0.0, "mine": 0.0}
        self.thrusting = False
        self.guns = {"default"}
        self.weapon = "default"
        self.missile_stock = dict.fromkeys(MISSILE_ORDER, 0)
        self.missile_kind = None
        self.mine_stock = dict.fromkeys(MINE_ORDER, 0)
        self.mine_kind = "mine"
        self.mace: Mace | None = None
        self.lives = self.P["lives"]
        self.power = dict.fromkeys(TIMED_POWERS, 0.0)     # segundos que le quedan a cada mejora
        self.score = 0
        self.kills = 0
        self.out = False                     # sin vidas: espera a la siguiente oleada (multijugador)

    @property
    def alive(self) -> bool:
        return self.respawn <= 0 and not self.out


class World:
    def __init__(self, level: Level, seed: int | None = None, carry: dict | None = None,
                 options: dict | None = None):
        self.level = level
        options = options or {}
        # jugadores: [{"pid", "name", "ship"}]; por defecto uno solo con la nave de las opciones
        players = options.get("players") or [{"pid": 0, "name": "", "ship": options.get("ship", "t77")}]
        self.pilots: list[Pilot] = []
        for i, pl in enumerate(players[:MAX_PLAYERS]):
            ox, oy = vec(-90 + i * 90, 70 if len(players) > 1 else 0)
            self.pilots.append(Pilot(pl.get("pid", i), pl.get("ship", "t77"), pl.get("name", ""),
                                     WORLD_W / 2 + ox, WORLD_H / 2 + oy))
        self.cur = self.pilots[0]
        self.me = self.pilots[0]             # el jugador de esta pantalla (para el HUD y la cámara)
        self.rng = random.Random(seed)
        self.options = options or {}
        self.t = 0.0
        self.events: list[str] = []          # sonidos a reproducir este frame
        # efectos visuales "decorativos" para el renderizador (partículas, sacudidas, textos):
        # tuplas (tipo, x, y, extra). No afectan a la partida.
        self.vfx: list[tuple] = []
        self.sounds: list[tuple] = []        # (nombre, x, y) para el sonido posicional
        self.fx: list[Entity] = []           # efectos visuales
        self.shots: list[Entity] = []
        self.enemies: list[Entity] = []
        self.debris: list[Entity] = []
        self.goodies: list[Entity] = []
        self.ezts: list[Entity] = []
        self.helpers: list[Entity] = []      # dron compañero, minas del jugador
        self.gate: Entity | None = None
        self.state = "playing"               # playing / won / lost
        self.spawn_accum = 0.0
        self.kills = 0
        self.ships_lost = 0
        self.ezt_collected = 0
        carry = carry or {}
        self.score = carry.get("score", 0)
        self.lives = carry.get("lives", self.P["lives"])
        self.diff = DIFFICULTY.get(self.options.get("difficulty", "normal"), DIFFICULTY["normal"])
        self.sandbox = level.kind == "sandbox"
        self.sandbox_enemy = 0
        self.harmless = False
        self.end_timer = 0.0
        self.tally: dict = {}
        self.grid = SpatialHash(WORLD_W, WORLD_H, 128)
        self.mace = Mace(self.ship, level.mace_length) if level.has_mace else None
        self._trail_t = 0.0
        # modo oleadas infinitas
        self.endless = level.kind == "endless"
        self.wave = 0
        self.wave_state = "pause"            # pause (entre oleadas) / fight
        self.wave_timer = CFG["endless"]["first_delay"]
        self.wave_to_spawn = 0
        self.wave_spawn_cd = 0.0
        self._populate()
        if self.mace:
            self.snd("Pickup Mace")
        self.snd("New Level Shield")

    # ------------------------------------------------------------ sonido
    def snd(self, name: str, x: float | None = None, y: float | None = None, glob: bool = False):
        """Pide un sonido. Con posición, el juego lo coloca en estéreo y lo atenúa con la distancia.

        Sin posición suena donde está el jugador actual (así, en multijugador, los disparos de
        los demás se oyen desde su nave). glob=True: suena igual para todos (avisos de oleada).
        """
        if x is None and not glob and self.pilots:
            x, y = self.cur.ship.x, self.cur.ship.y
        self.events.append(name)
        self.sounds.append((name, x, y))

    # ------------------------------------------------------------ inventario
    @property
    def missile_ammo(self) -> int:
        return self.missile_stock.get(self.missile_kind, 0) if self.missile_kind else 0

    @property
    def mines(self) -> int:
        return self.mine_stock.get(self.mine_kind, 0)

    def select(self, name: str):
        """Elige un arma o misil (casillas cuadradas del selector) o un tipo de mina (casillas redondas)."""
        if name in self.guns or (name in self.missile_stock and self.missile_stock[name] > 0):
            if name != self.weapon:
                self.weapon = name
                self.snd("Switch Guns")
            if name in self.missile_stock:
                self.missile_kind = name
        elif name in self.mine_stock and self.mine_stock[name] > 0 and name != self.mine_kind:
            self.mine_kind = name
            self.snd("Switch Mine")

    def owned_weapons(self):
        return [g for g in GUN_ORDER if g in self.guns] + [m for m in MISSILE_ORDER if self.missile_stock[m] > 0]

    def cycle_gun(self, step: int):
        owned = self.owned_weapons()
        i = owned.index(self.weapon) if self.weapon in owned else 0
        self.select(owned[(i + step) % len(owned)])

    def cycle_mine(self):
        owned = [m for m in MINE_ORDER if self.mine_stock[m] > 0]
        if owned:
            i = (owned.index(self.mine_kind) + 1) % len(owned) if self.mine_kind in owned else 0
            self.select(owned[i])

    @property
    def current_gun(self) -> str:
        """Cañón montado en la nave (aunque esté seleccionado un misil)."""
        if self.weapon in self.guns:
            return self.weapon
        return next(g for g in reversed(GUN_ORDER) if g in self.guns)

    def _best_missile(self):
        if self.missile_kind and self.missile_stock[self.missile_kind] > 0:
            return self.missile_kind
        return next((m for m in MISSILE_ORDER if self.missile_stock[m] > 0), None)

    # ------------------------------------------------------------ montaje
    def _min_pilot_dist(self, x, y):
        return min(dist_xy(p.ship.x, p.ship.y, x, y) for p in self.pilots)

    def _far_point(self, min_d=450):
        """Punto al azar lejos de todos los jugadores (para que nada aparezca encima)."""
        for _ in range(60):
            x, y = self.rng.uniform(0, WORLD_W), self.rng.uniform(0, WORLD_H)
            if self._min_pilot_dist(x, y) >= min_d:
                return x, y
        return (self.ship.x + WORLD_W / 2) % WORLD_W, (self.ship.y + WORLD_H / 2) % WORLD_H

    def _pilot(self, pid):
        return next((p for p in self.pilots if p.pid == pid), self.pilots[0])

    def _credit(self, points):
        """Puntos para el equipo y para el jugador que los ha conseguido."""
        self.score += points
        self.cur.score += points

    def _near(self, x, y, r):
        a = self.rng.uniform(0, 360)
        ox, oy = vec(a, self.rng.uniform(r * 0.5, r))
        return (x + ox) % WORLD_W, (y + oy) % WORLD_H

    def _add_debris(self, name, x, y, vx=None, vy=None):
        d = DEBRIS.get(name, DEBRIS["Rock 1"])
        a = self.rng.uniform(0, 360)
        if vx is None:
            vx, vy = vec(a, self.rng.uniform(5, 30))
        e = Entity("debris", x, y, vx, vy, angle=a, radius=d["radius"], hp=d["hp"],
                   data={"name": name, "sprite": d["sprite"], "spin": self.rng.uniform(-25, 25)})
        self.debris.append(e)
        return e

    def _populate(self):
        lv, rng = self.level, self.rng
        if self.sandbox:
            self._populate_sandbox()
            return
        n = rng.randint(*sorted(lv.debris_range)) if lv.debris_range[1] else 0
        for _ in range(n):
            self._add_debris(weighted(rng, lv.debris_factors) or "Rock 1", *self._far_point(250))
        n = rng.randint(*sorted(lv.goody_range)) if lv.goody_range[1] else 0
        for _ in range(n):
            g = self._roll_goody()
            if g:
                self._add_goody(g, *self._far_point(200))
        for _ in range(lv.num_ezt):
            x, y = self._far_point(350)
            self.ezts.append(Entity("ezt", x, y, radius=14))
        for _ in range(lv.num_start_bad_guys):
            self._spawn_enemy(instant=True)
        if lv.kind == "bonus":
            self._open_gate()

    def _roll_goody(self):
        """Mejora al azar: la del nivel o, a veces (new_goodies.share), uno de los objetos nuevos."""
        if self.level.goody_factors and self.rng.random() < NEW_GOODIES["share"]:
            return weighted(self.rng, NEW_GOODIES["weights"])
        return weighted(self.rng, self.level.goody_factors) if self.level.goody_factors else None

    def _add_goody(self, g, x, y):
        self.goodies.append(Entity("goody", x, y, radius=16, data={"type": g}))

    def _open_gate(self):
        x, y = self._far_point(500)
        self.gate = Entity("gate", x, y, radius=60)
        self.snd("GateLightsOn", x, y)
        self.vfx.append(("gate", x, y, None))

    def _fx(self, sprite, x, y, folder="Explosions", life=1.0, **extra):
        self.fx.append(Entity("fx", x, y, life=life, data={"sprite": sprite, "seq": folder, **extra}))

    # ------------------------------------------------------------ enemigos
    def _spawn_enemy(self, kind=None, instant=False):
        wave = self.level.wave_at(self.t)
        kind = kind or weighted(self.rng, wave.factors)
        if kind is None or kind not in ENEMIES:
            return
        spec = ENEMIES[kind]
        if kind in ("seed_layer", "ezt_guard") and self.ezts:
            z = self.rng.choice(self.ezts)
            x, y = self._near(z.x, z.y, 160)
            if self._min_pilot_dist(x, y) < 300:
                x, y = self._far_point(500)
        else:
            x, y = self._far_point(550)
        hp = spec["hp"] * self.diff["hp"] * self._wave_hp()
        e = Entity("enemy", x, y, angle=self.rng.uniform(0, 360), radius=spec["radius"],
                   hp=hp,
                   team="enemy", damage=spec["contact_damage"],
                   data={"type": kind, "sprite": spec["sprite"], "shot_cd": self.rng.uniform(1, 3),
                         "warp": 0.0 if instant else 1.0, "wander": self.rng.uniform(0, 360),
                         "stun": 0.0, "home": None, "maxhp": hp})
        if kind == "death_worm":
            e.data["trail"] = [(x, y)] * (spec["segments"] * spec["segment_spacing"] + 2)
        if "launch_every" in spec:
            e.data["launch_cd"] = spec["launch_every"]
        if kind in ("ezt_guard", "seed_layer") and self.ezts:
            e.data["home"] = min(self.ezts, key=lambda z: dist(e, z)).id
        self.enemies.append(e)
        if not instant:
            self._fx("Jump Gate Vortex", x, y, "Sequences", 1.2)
            self.vfx.append(("warp", x, y, None))
            self.snd("Spawn", x, y)

    def _ezt_by_id(self, zid):
        for z in self.ezts:
            if z.id == zid:
                return z
        return None

    def _enemy_ai(self, e: Entity, dt):
        d = e.data
        kind = d["type"]
        spec = ENEMIES[kind]
        if d["warp"] > 0:                      # apareciendo por el portal
            d["warp"] -= dt
            return
        if d["stun"] > 0:                      # aturdido por una mina eléctrica
            d["stun"] -= dt
            e.vx *= 1 - 2 * dt
            e.vy *= 1 - 2 * dt
            e.angle += 400 * dt
            return
        ship_ok = self.respawn <= 0 and self.state == "playing"
        s = self.ship
        speed = spec["speed"] * self.diff["speed"] * self._wave_speed()
        target_angle = None

        if kind == "harvester":
            # "Su misión es la misma que la tuya: conseguir EZT. No les importas
            #  salvo que te cruces en su camino."
            if d.get("carrying"):
                d["wander"] += self.rng.uniform(-50, 50) * dt
                target_angle = d["wander"]
            elif self.ezts:
                z = min(self.ezts, key=lambda q: dist(e, q))
                target_angle = angle_to(e, z)
                if dist(e, z) < e.radius + z.radius:
                    z.dead = True
                    self.ezts.remove(z)
                    d["carrying"] = True
                    self.snd("GetEztOrig", e.x, e.y)
            else:
                d["wander"] += self.rng.uniform(-50, 50) * dt
                target_angle = d["wander"]
        elif kind == "seed_layer":
            # "No se mueven, pero escupen semillas a las naves despistadas."
            e.vx *= 1 - 3 * dt
            e.vy *= 1 - 3 * dt
            if ship_ok:
                e.angle = steer(e.angle, angle_to(e, s), 120 * dt)
        elif kind == "ezt_guard":
            # "No les gusta que nadie se acerque a su EZT, ni alejarse de él."
            home = self._ezt_by_id(d["home"]) if d["home"] else None
            if home is None and self.ezts:
                home = min(self.ezts, key=lambda q: dist(e, q))
                d["home"] = home.id
            if home and ship_ok and dist(home, s) < spec["leash"]:
                target_angle = angle_to(e, s)
            elif home:
                d["wander"] += 80 * dt
                ox, oy = vec(d["wander"], spec["guard_radius"])
                dx, dy = delta(e.x, e.y, (home.x + ox) % WORLD_W, (home.y + oy) % WORLD_H)
                target_angle = math.degrees(math.atan2(dy, dx))
            elif ship_ok:
                target_angle = angle_to(e, s)
        elif kind == "defense_drone" and ship_ok:
            # "Cazan a los jugadores desprevenidos y, cuando los encuentran, los matan."
            d["wander"] += 45 * dt
            ox, oy = vec(d["wander"], spec["orbit"])
            dx, dy = delta(e.x, e.y, (s.x + ox) % WORLD_W, (s.y + oy) % WORLD_H)
            target_angle = math.degrees(math.atan2(dy, dx))
        elif kind == "electro_drone" and ship_ok:
            target_angle = angle_to(e, s) + math.sin(e.age * 3) * 30
        elif kind == "scout" and ship_ok:
            # se acerca, pero mantiene algo de distancia y ametralla de lado
            dd = dist(e, s)
            base = angle_to(e, s)
            target_angle = base if dd > 260 else base + 90 * (1 if d["wander"] % 2 < 1 else -1)
        elif kind == "death_worm" and ship_ok:
            # "Inteligente, rápido y mortal": apunta a donde estará la nave
            dd = dist(e, s)
            lead = dd / max(1, speed) * 0.6
            dx, dy = delta(e.x, e.y, (s.x + s.vx * lead) % WORLD_W, (s.y + s.vy * lead) % WORLD_H)
            target_angle = math.degrees(math.atan2(dy, dx))
        elif kind == "clag_bot" and ship_ok:
            # "Suicidas y muy peligrosos": van directos a por ti
            target_angle = angle_to(e, s)
        elif kind == "rogue" and ship_ok:
            # nave enemiga pilotada: se acerca, gira a tu alrededor ametrallando y se aparta si estás cerca
            dd = dist(e, s)
            base = angle_to(e, s)
            if dd > 340:
                target_angle = base
            elif dd < 190:
                target_angle = base + 150 * (1 if e.id % 2 else -1)
            else:
                target_angle = base + 65 * (1 if e.id % 2 else -1)
            if dd < 420 and abs(ang_diff(e.angle, base)) > 30:
                target_angle = base                          # se encara para disparar
        elif kind == "mothership":
            # nave nodriza: avanza despacio hacia el jugador más cercano y suelta naves
            target_angle = angle_to(e, s) if ship_ok else d["wander"]
            d["launch_cd"] -= dt
            children = sum(1 for o in self.enemies if o.data.get("parent") == e.id and not o.dead)
            if d["launch_cd"] <= 0 and children < spec["max_children"]:
                d["launch_cd"] = spec["launch_every"] * self.rng.uniform(0.8, 1.2)
                self._launch_from(e, self.rng.choice(spec["launch"]))
        if target_angle is None and kind != "seed_layer":
            d["wander"] += self.rng.uniform(-40, 40) * dt
            target_angle = d["wander"]

        d["thrust"] = speed > 0 and target_angle is not None
        if speed > 0 and target_angle is not None:
            e.angle = steer(e.angle, target_angle, spec["turn"] * dt)
            # separación entre enemigos (efecto enjambre, sin amontonarse)
            sx = sy = 0.0
            for o in self.grid.query(e.x, e.y, 70):
                if o is e or o.kind != "enemy":
                    continue
                dx, dy = delta(o.x, o.y, e.x, e.y)
                dd = math.hypot(dx, dy)
                if 0 < dd < 70:
                    sx += dx / dd * (70 - dd)
                    sy += dy / dd * (70 - dd)
            ax, ay = vec(e.angle, speed)
            k = min(1.0, 2.5 * dt)
            e.vx += ((ax + sx * 3) - e.vx) * k
            e.vy += ((ay + sy * 3) - e.vy) * k

        if kind == "death_worm":
            tr = d["trail"]
            tr.insert(0, (e.x, e.y))
            del tr[spec["segments"] * spec["segment_spacing"] + 2:]

        if kind == "electro_drone" and ship_ok and not self.harmless and dist(e, s) < spec["aura_radius"]:
            self.damage_player(spec["aura_dps"] * dt, quiet=True)

        # disparo
        if "shot" in spec and ship_ok and not self.harmless:
            d["shot_cd"] -= dt * self.diff["fire"]
            facing = not spec.get("twin") or abs(ang_diff(e.angle, angle_to(e, s))) < 18
            if d["shot_cd"] <= 0 and dist(e, s) < spec["range"] and facing:
                d["shot_cd"] = spec["fire_rate"] * self.rng.uniform(0.7, 1.3)
                life = 6.0 if kind == "seed_layer" else 2.5
                if spec.get("ring"):
                    # ráfaga en anillo (nave nodriza)
                    rot = self.rng.uniform(0, 360)
                    shots = [(rot + i * 360 / spec["ring"], 0.0) for i in range(spec["ring"])]
                elif spec.get("twin"):
                    shots = [(e.angle, -12.0), (e.angle, 12.0)]          # dos cañones, como la T-77
                else:
                    shots = [(angle_to(e, s) + self.rng.uniform(-6, 6), 0.0)]
                for a, side in shots:
                    vx, vy = vec(a, spec["shot_speed"])
                    lx, ly = vec(e.angle + 90, side)
                    self.shots.append(Entity("eshot", (e.x + lx) % WORLD_W, (e.y + ly) % WORLD_H, vx, vy, angle=a,
                                             life=life, radius=8, team="enemy", damage=spec["shot_damage"],
                                             data={"sprite": spec["shot"]}))
                self.snd("LaySeed" if kind == "seed_layer" else "EnemyFire", e.x, e.y)

    def _launch_from(self, mother: Entity, kind: str):
        """La nave nodriza suelta una nave por su hangar (delante de ella)."""
        if kind not in ENEMIES:
            return
        before = len(self.enemies)
        self._spawn_enemy(kind, instant=True)
        if len(self.enemies) == before:
            return
        c = self.enemies[-1]
        ox, oy = vec(mother.angle + self.rng.uniform(-40, 40), mother.radius + 20)
        c.x, c.y = (mother.x + ox) % WORLD_W, (mother.y + oy) % WORLD_H
        c.angle = mother.angle
        c.vx, c.vy = vec(c.angle, 200)
        c.data["parent"] = mother.id
        if kind == "death_worm":
            c.data["trail"] = [(c.x, c.y)] * len(c.data["trail"])
        self.vfx.append(("warp", c.x, c.y, None))
        self.snd("Spawn", c.x, c.y)

    def worm_segments(self, e: Entity):
        """Posiciones (x, y, ángulo, sprite) de los segmentos del gusano."""
        if "segs" in e.data:                 # en un cliente de red, llegan ya calculados
            return e.data["segs"]
        spec = ENEMIES["death_worm"]
        tr = e.data.get("trail", [])
        out = []
        n, sp = spec["segments"], spec["segment_spacing"]
        for i in range(1, n + 1):
            idx = min(len(tr) - 1, i * sp)
            if idx <= 0:
                break
            x, y = tr[idx]
            px, py = tr[idx - 1]
            dx, dy = delta(x, y, px, py)
            out.append((x, y, math.degrees(math.atan2(dy, dx)), "Death Worm Tail" if i == n else "Death Worm Segment"))
        return out

    # ------------------------------------------------------------ jugador
    def damage_player(self, amount, quiet=False):
        if self.respawn > 0 or self.invuln > 0 or self.state != "playing":
            return
        if self.harmless or self.power["reflector"] > 0:     # el reflector para todo el daño
            amount = 0
        amount *= self.ship_spec.get("damage_taken", 1.0)
        self.shield -= amount * self.diff["damage"]
        self.hit_flash = 0.4
        if not quiet:
            self.snd("PlayerDamaged")
            self.vfx.append(("hurt", self.ship.x, self.ship.y, amount * self.diff["damage"]))
        if self.shield <= 0:
            if self.options.get("indestructible") or self.diff.get("indestructible") or self.sandbox:
                # "Kids Mode: tu nave nunca explotará al perder todos los escudos"
                self.shield = 0.0
                return
            self._kill_ship()

    def _fire(self):
        if self.weapon in MISSILES:          # con un misil seleccionado, el disparo lanza misiles
            if self.cool["missile"] <= 0:
                self._fire_missile(self.weapon)
            return
        s = self.ship
        w = WEAPONS[self.weapon]
        px, py = vec(s.angle + 90, 1)          # lateral (derecha de la nave)
        fx, fy = vec(s.angle, 1)                # hacia delante
        # pattern: [desvío del ángulo, desplazamiento lateral, adelanto]; los dos cañones de la T-77
        # están a ±21 px del centro y 12 px por delante (medido en los destellos originales)
        for da, off, fwd in w["pattern"]:
            a = s.angle + da
            vx, vy = vec(a, w["speed"])
            sx = s.x + fx * fwd + px * off
            sy = s.y + fy * fwd + py * off
            self.shots.append(Entity("pshot", sx % WORLD_W, sy % WORLD_H,
                                     vx + s.vx * 0.5, vy + s.vy * 0.5, angle=a, life=w["life"], radius=6,
                                     team="player", damage=w["damage"],
                                     data={"sprite": w["sprite"], "impact": w["impact"], "pid": self.cur.pid,
                                           **({"pierce": []} if w.get("pierce") else {})}))
        self.cool["fire"] = w["rate"] * self.ship_spec.get("fire_rate", 1.0)
        self.fx.append(Entity("flash", s.x, s.y, angle=s.angle, life=0.13,
                              data={"sprite": w["flash"], "pid": self.cur.pid}))
        self.snd(w["sound"])

    def _fire_missile(self, kind=None):
        kind = kind or self._best_missile()
        if not kind or self.missile_stock[kind] <= 0:
            return
        self.missile_kind = kind
        m = MISSILES[kind]
        n = min(m["per_shot"], self.missile_stock[kind])
        for i in range(n):
            a = self.ship.angle + (i - (n - 1) / 2) * 25
            vx, vy = vec(a, m["speed"] * 0.6)
            self.shots.append(Entity("missile", self.ship.x, self.ship.y, vx + self.ship.vx, vy + self.ship.vy,
                                     angle=a, life=3.5, radius=8, team="player", damage=m["damage"],
                                     data={"sprite": m["sprite"], "thrust": m["thrust"], "speed": m["speed"],
                                           "turn": m["turn"], "blast": m["blast"], "explode": m["explode"],
                                           "pid": self.cur.pid}))
        if not self.sandbox:
            self.missile_stock[kind] -= n
        if self.missile_stock[kind] <= 0:
            self.missile_kind = self._best_missile()
            if self.weapon == kind:          # sin munición: volver al mejor cañón
                self.weapon = self.current_gun
        self.cool["missile"] = 0.35
        self.snd(m["sound"])

    def _drop_mine(self):
        if self.mines <= 0:
            owned = [k for k in MINE_ORDER if self.mine_stock[k] > 0]
            if not owned:
                return
            self.mine_kind = owned[0]
        if not self.sandbox:
            self.mine_stock[self.mine_kind] -= 1
        m = MINES[self.mine_kind]
        self.helpers.append(Entity("mine", self.ship.x, self.ship.y, life=m["life"], radius=14, team="player",
                                   damage=m["damage"], data={"sprite": m["sprite"], "kind": self.mine_kind,
                                                             "pid": self.cur.pid}))
        self.cool["mine"] = 0.4
        self.snd("DropMine")

    def _pickup(self, g: Entity):
        t = g.data["type"]
        self.vfx.append(("pickup", g.x, g.y, t))
        if g.data.get("respawn"):
            self._sb_pending.append((self.t + 4, t, g.x, g.y))
        self.snd("Pickup Goody")
        self._fx("Goodie PickUp Puff", g.x, g.y, "Explosions", 0.8)
        self._credit(SCORE["goody"])
        if t == "shield":
            self.shield = min(self.P["shield_max"], self.shield + self.P["shield_pickup"])
            self._fx("Shield Obtained", self.ship.x, self.ship.y, "Goodies", 0.9, follow=True, pid=self.cur.pid)
        elif t == "extra_life":
            self.lives += 1
            self.snd("ExtraLife")
        elif t in WEAPONS:
            self.guns.add(t)
            self.weapon = t
            self.snd("GetGuns")
        elif t in MISSILES:
            self.missile_stock[t] += MISSILES[t]["ammo"]
            self.missile_kind = t
            self.snd("Switch Guns")
        elif t in MINES:
            self.mine_stock[t] += MINES[t]["per_pickup"]
            self.mine_kind = t
            self.snd("Switch Mine")
        elif t == "nova_bomb":
            self._nova(self.ship.x, self.ship.y)
        elif t in TIMED_POWERS:
            self.power[t] = float(POWERUPS[t]["time"])
            self.vfx.append(("power", self.ship.x, self.ship.y, t))
            self.snd("New Level Shield")
        elif t == "companion_drone":
            self.helpers.append(Entity("drone", self.ship.x, self.ship.y, life=CFG["goodies"]["companion_life"],
                                       radius=10, team="player",
                                       data={"sprite": "Companion Drone", "orbit": 0.0, "cd": 0.0,
                                             "pid": self.cur.pid}))
            self.snd("Launch Companion Drone")

    def _nova(self, x, y):
        """Bomba nova: onda expansiva que daña a todos los enemigos cercanos y borra sus disparos."""
        nv = POWERUPS["nova_bomb"]
        r = nv["radius"]
        self.snd("Big Missile Explode", x, y)
        self.snd("ElectroMineShock", x, y)
        self.vfx.append(("nova", x, y, r))
        for sh in self.shots:
            if sh.team == "enemy" and dist_xy(x, y, sh.x, sh.y) < r:
                sh.dead = True
        for e in list(self.enemies):
            if not e.dead and e.data["warp"] <= 0 and dist_xy(x, y, e.x, e.y) < r + e.radius:
                boss = ENEMIES[e.data["type"]].get("boss")
                self._damage_enemy(e, nv["boss_damage"] if boss else nv["damage"])

    def _kill_ship(self):
        if self.respawn > 0:
            return
        s = self.ship
        self._fx("Shield Shutdown", s.x, s.y, "Player", 0.5)
        self._fx("Large Fire", s.x, s.y, "Explosions", 1.5)
        self.snd("Shield Shutdown")
        self.snd("Player Killed")
        self.vfx.append(("explode", s.x, s.y, 3.0))
        self.lives -= 1
        self.ships_lost += 1
        self.power = dict.fromkeys(TIMED_POWERS, 0.0)
        # al perder la nave se pierden las armas recogidas (los misiles y minas se conservan)
        self.guns = {"default"}
        if self.weapon not in self.missile_stock or self.missile_stock[self.weapon] <= 0:
            self.weapon = "default"
        if self.lives < 0:
            self.lives = 0
            self.cur.out = True
            self.respawn = 999
            if all(p.out for p in self.pilots):     # todos sin vidas: fin de la partida
                self.state = "lost"
        else:
            self.respawn = self.P["respawn_time"]

    # ------------------------------------------------------------ bucle
    def update(self, dt: float, inp: Input):
        """Un paso de simulación con un solo jugador."""
        self.update_multi(dt, {self.pilots[0].pid: inp})

    def update_multi(self, dt: float, inputs: dict):
        """Un paso de simulación. inputs: {pid: Input} de cada jugador (los que falten no pulsan nada)."""
        self.events = []
        self.vfx = []
        self.sounds = []
        if self.state != "playing":
            self.end_timer += dt
            for o in self.fx:
                o.step(dt)
            self.fx = [o for o in self.fx if not o.dead]
            return
        self.t += dt
        # posición anterior de cada objeto: el renderizador interpola entre pasos (movimiento fluido)
        for lst in (self.enemies, self.shots, self.debris, self.goodies, self.ezts, self.helpers):
            for o in lst:
                o.px, o.py = o.x, o.y
        for p in self.pilots:
            s = p.ship
            s.px, s.py = s.x, s.y
            s.pangle = s.angle

        # --- jugadores
        for p in self.pilots:
            self.cur = p
            self._update_pilot(dt, inputs.get(p.pid) or Input())

        # --- oleadas
        if self.endless:
            self._update_waves(dt)
        else:
            wave = self.level.wave_at(self.t)
            live = len(self.enemies)
            if wave.guys_per_minute > 0 and live < wave.max_bad_guys:
                self.spawn_accum += wave.guys_per_minute / 60 * dt
                while self.spawn_accum >= 1 and live < wave.max_bad_guys:
                    self.spawn_accum -= 1
                    self._spawn_enemy()
                    live += 1
            else:
                self.spawn_accum = min(self.spawn_accum, 1)

        # --- mover todo
        self.grid.build(self.enemies)
        for e in self.enemies:
            self.cur = self._target_for(e)         # cada enemigo persigue al jugador más cercano
            self._enemy_ai(e, dt)
            e.step(dt)
        for o in self.debris:
            o.step(dt)
            o.angle += o.data["spin"] * dt
        for o in self.goodies + self.ezts:
            o.step(dt)
        for f in self.fx:
            if f.kind == "flash" or f.data.get("follow"):
                owner = self._pilot(f.data.get("pid", self.pilots[0].pid)).ship
                f.x, f.y, f.angle = owner.x, owner.y, owner.angle
            f.step(dt)
        if self.gate:
            self.gate.step(dt)
        self._trail_t += dt
        drop_trail = self._trail_t > 0.035
        if drop_trail:
            self._trail_t = 0.0
        for sh in self.shots:
            if sh.kind == "missile":
                tgt = min(self.enemies, key=lambda e: dist(sh, e), default=None)
                if tgt:
                    sh.angle = steer(sh.angle, angle_to(sh, tgt), sh.data["turn"] * dt)
                vx, vy = vec(sh.angle, sh.data["speed"])
                sh.vx += (vx - sh.vx) * min(1, 4 * dt)
                sh.vy += (vy - sh.vy) * min(1, 4 * dt)
                if drop_trail:
                    self._fx("Missile Trails", sh.x, sh.y, "Player", 0.5)
            sh.step(dt)
            if sh.dead and sh.kind == "missile":
                self.cur = self._pilot(sh.data.get("pid"))
                self._explode_missile(sh)
        self._update_helpers(dt)
        self.cur = self.pilots[0]
        if self.sandbox:
            self._update_sandbox(dt)
        for p in self.pilots:
            if p.mace and p.alive:
                self.cur = p
                p.mace.update(dt, p.ship)
                if p.mace.taut > p.mace.seg * 0.6 and self.rng.random() < 0.05:
                    self.snd("ChainTaut", *p.mace.ball)

        # --- colisiones
        self._collisions(dt)

        # --- limpieza
        self.shots = [o for o in self.shots if not o.dead]
        self.enemies = [o for o in self.enemies if not o.dead]
        self.debris = [o for o in self.debris if not o.dead]
        self.goodies = [o for o in self.goodies if not o.dead]
        self.ezts = [o for o in self.ezts if not o.dead]
        self.helpers = [o for o in self.helpers if not o.dead]
        self.fx = [o for o in self.fx if not o.dead]

        self.cur = self.pilots[0]
        self._check_goals()
        self.cur = self.me

    def _target_for(self, e: Entity) -> "Pilot":
        """Jugador al que persigue un enemigo: el vivo más cercano."""
        live = [p for p in self.pilots if p.alive]
        if not live:
            return self.pilots[0]
        return min(live, key=lambda p: dist(e, p.ship))

    def _update_pilot(self, dt: float, inp: Input):
        s = self.ship
        self.invuln = max(0.0, self.invuln - dt)
        self.hit_flash = max(0.0, self.hit_flash - dt)
        for k, v in self.power.items():
            if v > 0:
                self.power[k] = max(0.0, v - dt)
        if self.cur.out:
            self.thrusting = False
            return
        if self.respawn > 0:
            self.respawn -= dt
            if self.respawn <= 0:
                s.vx = s.vy = 0
                self.shield = float(self.P["shield_max"])
                self.invuln = self.P["invulnerable_after_respawn"]
                self.snd("New Level Shield")
            return
        ab = POWERUPS["afterburner"] if self.power["afterburner"] > 0 else None
        turn_k = ab["turn"] if ab else 1.0
        if inp.aim is not None:
            # control con ratón: la nave gira hacia donde apunta el ratón
            s.angle = steer(s.angle, inp.aim, self.P["mouse_turn_speed"] * turn_k * dt)
        if inp.left:
            s.angle -= self.P["turn_speed"] * turn_k * dt
        if inp.right:
            s.angle += self.P["turn_speed"] * turn_k * dt
        if inp.select:
            self.select(inp.select)
        if inp.cycle_gun:
            self.cycle_gun(inp.cycle_gun)
        if inp.cycle_mine:
            self.cycle_mine()
        self.thrusting = inp.thrust
        if inp.thrust:
            ax, ay = vec(s.angle, self.P["thrust"] * (ab["thrust"] if ab else 1.0))
            s.vx += ax * dt
            s.vy += ay * dt
        top = self.P["max_speed"] * (ab["max_speed"] if ab else 1.0)
        sp = math.hypot(s.vx, s.vy)
        if sp > top:
            s.vx, s.vy = s.vx / sp * top, s.vy / sp * top
        if self.power["magnet"] > 0:
            self._magnet(dt)
        drag = 1 - self.P["drag"] * dt
        s.vx *= drag
        s.vy *= drag
        ox, oy = s.x, s.y
        s.step(dt)
        if self.mace:     # la nave cruzó el borde del mundo: mover la cadena con ella
            jx = (s.x - ox) - s.vx * dt
            jy = (s.y - oy) - s.vy * dt
            if abs(jx) > 1 or abs(jy) > 1:
                self.mace.shift(jx, jy)
        for k in self.cool:
            self.cool[k] -= dt
        if inp.fire and self.cool["fire"] <= 0:
            self._fire()
        if inp.missile and self.cool["missile"] <= 0:
            self._fire_missile()
        if inp.mine and self.cool["mine"] <= 0:
            self._drop_mine()

    def _magnet(self, dt):
        """Imán: atrae hacia la nave las mejoras y los EZT cercanos."""
        mg = POWERUPS["magnet"]
        s = self.ship
        for o in self.goodies + self.ezts:
            if o.dead:
                continue
            dx, dy = delta(o.x, o.y, s.x, s.y)
            d = math.hypot(dx, dy)
            if 1 < d < mg["radius"]:
                step = min(d, mg["pull"] * dt * (1.5 - d / mg["radius"]))
                o.x = (o.x + dx / d * step) % WORLD_W
                o.y = (o.y + dy / d * step) % WORLD_H

    # ------------------------------------------------------------ oleadas infinitas
    def _wave_hp(self) -> float:
        return 1 + CFG["endless"]["hp_growth"] * max(0, self.wave - 1) if self.endless else 1.0

    def _wave_speed(self) -> float:
        E = CFG["endless"]
        return min(E["max_speed_mult"], 1 + E["speed_growth"] * max(0, self.wave - 1)) if self.endless else 1.0

    def _wave_kind(self) -> str | None:
        pool: dict = {}
        for since, kinds in CFG["endless"]["pool"]:
            if self.wave >= since:
                for k, w in kinds.items():
                    pool[k] = pool.get(k, 0) + w
        return weighted(self.rng, pool)

    def _update_waves(self, dt):
        E = CFG["endless"]
        if self.wave_state == "pause":
            self.wave_timer -= dt
            if self.wave_timer <= 0:
                self._start_wave()
        elif self.wave_to_spawn > 0:
            self.wave_spawn_cd -= dt
            if self.wave_spawn_cd <= 0 and len(self.enemies) < E["max_alive"]:
                self._spawn_enemy(self._wave_kind())
                self.wave_to_spawn -= 1
                self.wave_spawn_cd = E["spawn_interval"] * self.rng.uniform(0.5, 1.2) / (1 + self.wave * 0.04)
        elif not self.enemies:
            self._end_wave()

    @property
    def wave_size(self) -> int:
        E = CFG["endless"]
        n = E["base"] + E["per_wave"] * (self.wave - 1)
        return int(n * (1 + E["players_factor"] * (len(self.pilots) - 1)))

    def _start_wave(self):
        E = CFG["endless"]
        self.wave += 1
        self.wave_state = "fight"
        self.wave_to_spawn = self.wave_size
        self.wave_spawn_cd = 0.5
        if self.wave % E["boss_every"] == 0:
            for _ in range(1 + (self.wave // E["boss_every"] - 1) // 2):
                self._spawn_enemy("mothership")
            self.vfx.append(("boss", 0, 0, self.wave))
            self.snd("GateLightsOn", glob=True)
        self.vfx.append(("wave", 0, 0, self.wave))
        self.snd("New Level Shield", glob=True)

    def _end_wave(self):
        E = CFG["endless"]
        self.wave_state = "pause"
        self.wave_timer = E["pause"]
        bonus = E["wave_bonus"] * self.wave
        self.score += bonus
        for p in self.pilots:
            if p.out:                        # los caídos vuelven en la siguiente oleada
                p.out = False
                p.lives = 0
                p.respawn = 1.0
            elif p.respawn <= 0:
                p.shield = float(p.P["shield_max"])
            p.score += bonus // len(self.pilots)
        for _ in range(E["goodies_per_wave"]):
            g = self._roll_goody()
            if g:
                self._add_goody(g, *self._far_point(250))
        self.vfx.append(("wave_clear", 0, 0, bonus))
        self.snd("TallyTimeBonus", glob=True)

    def _update_helpers(self, dt):
        for h in self.helpers:
            if h.kind == "drone":
                self.cur = self._pilot(h.data.get("pid"))
                s = self.ship
                h.data["orbit"] += 120 * dt
                ox, oy = vec(h.data["orbit"], 60)
                h.x, h.y = (s.x + ox) % WORLD_W, (s.y + oy) % WORLD_H
                h.data["cd"] -= dt
                tgt = min(self.enemies, key=lambda e: dist(h, e), default=None)
                if tgt and dist(h, tgt) < 500:
                    h.angle = angle_to(h, tgt)
                    if h.data["cd"] <= 0:
                        h.data["cd"] = CFG["goodies"]["companion_fire_rate"]
                        vx, vy = vec(h.angle, 700)
                        self.shots.append(Entity("pshot", h.x, h.y, vx, vy, angle=h.angle, life=0.8, radius=5,
                                                 team="player", data={"sprite": "Default Shot",
                                                                      "impact": "Default Shot Explode",
                                                                      "pid": self.cur.pid}))
                        self.snd("Companion Drone Shot", h.x, h.y)
                h.age += dt
                if h.age > h.life:
                    h.dead = True
            else:
                h.step(dt)

    def _explode_missile(self, sh):
        sh.dead = True
        if sh.data.get("exploded"):
            return
        sh.data["exploded"] = True
        self.snd(sh.data["explode"], sh.x, sh.y)
        self._fx("SmallFire", sh.x, sh.y, "Explosions", 1.2)
        self.vfx.append(("explode", sh.x, sh.y, sh.data["blast"] / 60))
        for e in list(self.grid.query(sh.x, sh.y, sh.data["blast"] + MAX_TARGET_RADIUS)):
            if e.kind == "enemy" and dist(sh, e) < sh.data["blast"] + e.radius:
                self._damage_enemy(e, sh.damage * (0.5 if dist(sh, e) > e.radius else 1.0))

    def _hits_enemy(self, x, y, r, e):
        if dist_xy(x, y, e.x, e.y) < r + e.radius:
            return True
        if e.data["type"] == "death_worm":
            return any(dist_xy(x, y, sx, sy) < r + 16 for sx, sy, _, _ in self.worm_segments(e))
        return False

    def _collisions(self, dt):
        grid = self.grid.build(self.enemies + self.debris)
        reach = MAX_TARGET_RADIUS
        # el cuerpo del gusano es largo: sus segmentos se comprueban aparte
        worms = [e for e in self.enemies if e.data["type"] == "death_worm" and e.data["warp"] <= 0]

        for sh in self.shots:
            if sh.dead:
                continue
            if sh.team == "player":
                best = None
                pierced = sh.data.get("pierce")          # el cañón de riel atraviesa: guarda a quién dio
                for o in grid.query(sh.x, sh.y, sh.radius + reach):
                    if o.dead or (pierced is not None and o.id in pierced):
                        continue
                    if o.kind == "enemy":
                        if o.data["warp"] <= 0 and self._hits_enemy(sh.x, sh.y, sh.radius, o):
                            best = o
                            break
                    elif dist(sh, o) < sh.radius + o.radius:
                        best = o
                        break
                if best is None:
                    best = next((w for w in worms if not w.dead and (pierced is None or w.id not in pierced)
                                 and self._hits_enemy(sh.x, sh.y, sh.radius, w)), None)
                if best is None:
                    continue
                if pierced is not None:
                    pierced.append(best.id)
                else:
                    sh.dead = True
                self.cur = self._pilot(sh.data.get("pid"))         # los puntos son para quien disparó
                if sh.kind == "missile":
                    self._explode_missile(sh)
                    continue
                if sh.data.get("impact"):
                    self._fx(sh.data["impact"], sh.x, sh.y, "Player", 0.6)
                self.vfx.append(("spark", sh.x, sh.y, sh.data.get("sprite", "")))
                if best.kind == "enemy":
                    self._damage_enemy(best, sh.damage)
                else:
                    self._damage_debris(best, sh.damage)
            else:
                for p in self.pilots:
                    if p.alive and p.power["reflector"] > 0 and dist(sh, p.ship) < sh.radius + p.ship.radius + 14:
                        self._reflect(sh, p)
                        break
                    if p.alive and dist(sh, p.ship) < sh.radius + p.ship.radius:
                        sh.dead = True
                        self.cur = p
                        self._fx("SmallFire", sh.x, sh.y, "Explosions", 0.8)
                        self.vfx.append(("spark", sh.x, sh.y, "enemy"))
                        self.damage_player(sh.damage)
                        break

        # minas del jugador
        for h in self.helpers:
            if h.kind != "mine" or h.dead or h.age < 0.6:
                continue
            for e in grid.query(h.x, h.y, h.radius + MAX_TARGET_RADIUS):
                if e.kind == "enemy" and not e.dead and e.data["warp"] <= 0 and dist(h, e) < h.radius + e.radius:
                    self.cur = self._pilot(h.data.get("pid"))
                    self._explode_mine(h)
                    break

        for p in self.pilots:
            self.cur = p
            if p.alive:
                self._pilot_collisions(grid, worms, dt)

    def _reflect(self, sh: Entity, p: Pilot):
        """El reflector devuelve el disparo enemigo: pasa a ser un disparo del jugador."""
        dx, dy = delta(p.ship.x, p.ship.y, sh.x, sh.y)
        d = math.hypot(dx, dy) or 1
        speed = max(300.0, math.hypot(sh.vx, sh.vy))
        sh.vx, sh.vy = dx / d * speed, dy / d * speed
        sh.angle = math.degrees(math.atan2(dy, dx))
        sh.team = "player"
        sh.kind = "pshot"
        sh.age = 0.0
        sh.life = 1.5
        sh.damage = 2.0
        sh.data["pid"] = p.pid
        self.vfx.append(("spark", sh.x, sh.y, "reflect"))
        self.snd("AsteroidHit", sh.x, sh.y)

    def _pilot_collisions(self, grid, worms, dt):
        """Choques del jugador actual (self.cur): maza, enemigos, asteroides, mejoras, EZT y portal."""
        s = self.ship
        reach = MAX_TARGET_RADIUS
        # la maza golpea enemigos y asteroides
        if self.mace:
            bx, by = self.mace.ball
            bx, by = bx % WORLD_W, by % WORLD_H
            speed = self.mace.ball_speed
            mc = CFG["mace"]
            if speed > mc["min_damage_speed"]:
                for o in grid.query(bx, by, self.mace.ball_r + MAX_TARGET_RADIUS):
                    if o.dead:
                        continue
                    if o.kind == "enemy" and o.data["warp"] <= 0 and self._hits_enemy(bx, by, self.mace.ball_r, o):
                        self._damage_enemy(o, speed * mc["damage_per_speed"])
                    elif o.kind == "debris" and dist_xy(bx, by, o.x, o.y) < self.mace.ball_r + o.radius:
                        self._damage_debris(o, speed * mc["damage_per_speed"])

        near = list(grid.query(s.x, s.y, s.radius + reach))
        for w in worms:
            if w not in near:
                near.append(w)
        for o in near:
            if o.dead:
                continue
            if o.kind == "enemy":
                if o.data["warp"] > 0 or not self._hits_enemy(s.x, s.y, s.radius, o):
                    continue
                if ENEMIES[o.data["type"]].get("kamikaze"):
                    self._fx("Large Fire", o.x, o.y, "Explosions", 1.5)
                    self.snd("Big Missile Explode", o.x, o.y)
                    self.vfx.append(("explode", o.x, o.y, 2.5))
                    o.hp = 0
                    self._damage_enemy(o, 0, award=False)
                    self.damage_player(o.damage)
                    continue
                self.damage_player(o.damage * 2.5 * dt, quiet=True)     # contacto continuo
                dx, dy = delta(s.x, s.y, o.x, o.y)
                dd = math.hypot(dx, dy) or 1
                o.vx += dx / dd * 260
                o.vy += dy / dd * 260
            elif o.kind == "debris" and dist(o, s) < o.radius + s.radius and not o.dead:
                dx, dy = delta(o.x, o.y, s.x, s.y)
                dd = math.hypot(dx, dy) or 1
                s.vx, s.vy = dx / dd * self.P["debris_bounce"], dy / dd * self.P["debris_bounce"]
                s.x = (o.x + dx / dd * (o.radius + s.radius + 1)) % WORLD_W
                s.y = (o.y + dy / dd * (o.radius + s.radius + 1)) % WORLD_H
                self.snd("AsteroidHitBig")
                self.vfx.append(("rocks", s.x, s.y, 12))
                self.damage_player(self.P["damage_debris_per_hit"])
        for g in self.goodies:
            if not g.dead and dist(g, s) < g.radius + s.radius:
                g.dead = True
                self._pickup(g)
        for z in self.ezts:
            if not z.dead and dist(z, s) < z.radius + s.radius:
                z.dead = True
                if self.sandbox:
                    self._sb_pending.append((self.t + 4, "ezt", z.x, z.y))
                self.ezt_collected += 1
                self._credit(SCORE["ezt"])
                self.snd("TallyEZT")
                self._fx("EZT Obtained", z.x, z.y, "Goodies", 1.0)
                self.vfx.append(("ezt", z.x, z.y, SCORE["ezt"]))
        if self.gate and dist(self.gate, s) < self.gate.radius + s.radius:
            self._win()

    def _explode_mine(self, h):
        h.dead = True
        m = MINES[h.data["kind"]]
        self.snd(m["sound"], h.x, h.y)
        self._fx("HugeMine", h.x, h.y, "Explosions", 1.5)
        self.vfx.append(("shock" if m.get("stun") else "explode", h.x, h.y, m["blast"] / 50))
        for o in list(self.grid.query(h.x, h.y, m["blast"] + MAX_TARGET_RADIUS)):
            if o.kind == "enemy" and dist(h, o) < m["blast"]:
                if m.get("stun"):
                    o.data["stun"] = m["stun"]
                self._damage_enemy(o, m["damage"])

    def _damage_debris(self, o, dmg):
        o.hp -= dmg
        self.snd("AsteroidHit", o.x, o.y)
        if o.hp > 0 or o.dead:
            return
        o.dead = True
        self._credit(SCORE["debris"])
        big = o.radius > 45
        self.snd("AsteroidExplodeBig" if big else "AsteroidExplosion", o.x, o.y)
        self._fx("SmallFire", o.x, o.y, "Explosions", 1.2)
        self.vfx.append(("rocks", o.x, o.y, o.radius))
        for piece in DEBRIS[o.data["name"]]["splits_into"]:
            a = self.rng.uniform(0, 360)
            vx, vy = vec(a, self.rng.uniform(40, 90))
            ox, oy = vec(a, o.radius * 0.5)
            self._add_debris(piece, (o.x + ox) % WORLD_W, (o.y + oy) % WORLD_H, o.vx + vx, o.vy + vy)

    def _damage_enemy(self, e: Entity, dmg: float, award=True):
        if e.dead:
            return
        e.hp -= dmg
        if e.hp > 0:
            self.snd("Seed Layer Damaged" if e.data["type"] == "seed_layer" else "EnemyDamagedOrig", e.x, e.y)
            return
        e.dead = True
        self.kills += 1
        self.cur.kills += 1
        if award:
            self._credit(ENEMIES[e.data["type"]]["score"])
            self.vfx.append(("score", e.x, e.y, ENEMIES[e.data["type"]]["score"]))
        self.snd("EnemyDestroyed", e.x, e.y)
        big = e.data["type"] in ("clag_bot", "death_worm", "harvester", "ezt_guard", "mothership", "rogue")
        self.vfx.append(("gore", e.x, e.y, 2.0 if big else 1.0))
        self._fx("Large Gore" if big else "Small Gore", e.x, e.y, "Explosions", 1.6)
        if e.data["type"] == "death_worm":
            for x, y, _, _ in self.worm_segments(e)[::2]:
                self._fx("Small Gore", x, y, "Explosions", 1.6)
        if e.data.get("carrying"):
            self.ezts.append(Entity("ezt", e.x, e.y, radius=14))
        if ENEMIES[e.data["type"]].get("boss"):
            # la nave nodriza cae con una gran explosión y suelta mejoras
            self.vfx.append(("explode", e.x, e.y, 4.0))
            self.vfx.append(("boss_down", e.x, e.y, ENEMIES[e.data["type"]]["score"]))
            self.snd("Big Missile Explode", e.x, e.y)
            for i in range(6):
                ox, oy = vec(i * 60, e.radius * 0.6)
                self._fx("Large Fire", (e.x + ox) % WORLD_W, (e.y + oy) % WORLD_H, "Explosions", 1.6)
            for _ in range(3):
                self._add_goody(self._roll_goody() or "shield", *self._near(e.x, e.y, 90))
            return
        chance = CFG["endless"]["drop_chance"] if self.endless else CFG["goodies"]["drop_chance"]
        if self.rng.random() < chance and self.level.goody_factors:
            self._add_goody(self._roll_goody(), e.x, e.y)

    def _check_goals(self):
        lv = self.level
        if self.state != "playing" or self.sandbox or self.endless:
            return
        if self.gate is None:
            if lv.kind == "ezt":
                carried = sum(1 for e in self.enemies if e.data.get("carrying"))
                if not self.ezts and carried == 0:
                    self._open_gate()
                    if lv.last_ezt_vo:
                        self.snd("VO:" + lv.last_ezt_vo)
            elif lv.kind == "kill":
                spawning = lv.wave_at(self.t).guys_per_minute > 0 or self.t < lv.last_wave_start
                if not spawning and not self.enemies:
                    self._open_gate()
                    if lv.last_ezt_vo:
                        self.snd("VO:" + lv.last_ezt_vo)
        if lv.time_out and self.t >= lv.time_out:
            self._win()

    def _win(self):
        if self.state != "playing":
            return
        lv = self.level
        bonus = self.bonus_left * lv.bonus_points_per_second
        self.score += bonus
        self.tally = {"time_bonus": bonus, "kills": self.kills, "ezt": self.ezt_collected,
                      "time": self.t, "score": self.score}
        self.state = "won"
        self.snd("GateShipIn")
        if lv.win_vo:
            self.snd("VO:" + lv.win_vo)

    # ------------------------------------------------------------ nivel -1: zona de pruebas
    SANDBOX_GOODIES = ["red_laser", "quad_laser", "spread_gun", "railgun", "red_missile", "blue_missile",
                       "swarmer_missiles", "mine", "electro_mine", "companion_drone", "shield", "extra_life",
                       "nova_bomb", "afterburner", "reflector", "magnet"]
    SANDBOX_ENEMIES = ["scout", "harvester", "seed_layer", "ezt_guard", "clag_bot",
                       "defense_drone", "electro_drone", "death_worm"]

    def _populate_sandbox(self):
        """Todas las mejoras en círculo alrededor de la nave, unos asteroides y unos EZT de prueba."""
        s = self.ship
        n = len(self.SANDBOX_GOODIES)
        for i, g in enumerate(self.SANDBOX_GOODIES):
            ox, oy = vec(-90 + i * 360 / n, 230)
            self.goodies.append(Entity("goody", (s.x + ox) % WORLD_W, (s.y + oy) % WORLD_H, radius=16,
                                       data={"type": g, "respawn": True}))
        self._sandbox_rocks()
        for i in range(3):
            ox, oy = vec(30 + i * 40, 520)
            self.ezts.append(Entity("ezt", (s.x + ox) % WORLD_W, (s.y + oy) % WORLD_H, radius=14))
        self._sb_pending: list[tuple] = []
        self._open_gate()

    def _sandbox_rocks(self):
        s = self.ship
        for i, name in enumerate(["Rock 1", "Rock 2", "Rock Junk 1", "Rock 1"]):
            ox, oy = vec(200 + i * 30, 650 + i * 60)
            self._add_debris(name, (s.x + ox) % WORLD_W, (s.y + oy) % WORLD_H, 0, 0)

    def _update_sandbox(self, dt):
        # escudo que se recarga, mejoras que reaparecen y asteroides nuevos al romperlos todos
        self.shield = min(self.P["shield_max"], self.shield + 25 * dt)
        # reaparecen solo cuando la nave se ha alejado (si no, se recogerían otra vez al instante)
        due = [p for p in self._sb_pending
               if p[0] <= self.t and dist_xy(p[2], p[3], self.ship.x, self.ship.y) > 80]
        for p in due:
            self._sb_pending.remove(p)
            _, kind, x, y = p
            if kind == "ezt":
                self.ezts.append(Entity("ezt", x, y, radius=14))
            else:
                self.goodies.append(Entity("goody", x, y, radius=16, data={"type": kind, "respawn": True}))
        if not self.debris:
            self._sandbox_rocks()

    def sandbox_spawn(self):
        """Hace aparecer un enemigo del tipo elegido delante de la nave."""
        kind = self.SANDBOX_ENEMIES[self.sandbox_enemy]
        before = len(self.enemies)
        self._spawn_enemy(kind)
        if len(self.enemies) > before:
            e = self.enemies[-1]
            ox, oy = vec(self.ship.angle, 420)
            e.x, e.y = (self.ship.x + ox) % WORLD_W, (self.ship.y + oy) % WORLD_H
            if kind == "death_worm":
                e.data["trail"] = [(e.x, e.y)] * len(e.data["trail"])
            self.fx[-1].x, self.fx[-1].y = e.x, e.y

    def sandbox_next_enemy(self, step=1):
        self.sandbox_enemy = (self.sandbox_enemy + step) % len(self.SANDBOX_ENEMIES)

    def sandbox_give_all(self):
        self.guns = set(GUN_ORDER)
        for m in MISSILE_ORDER:
            self.missile_stock[m] = max(self.missile_stock[m], 99)
        for m in MINE_ORDER:
            self.mine_stock[m] = max(self.mine_stock[m], 99)
        self.missile_kind = self.missile_kind or MISSILE_ORDER[0]
        self.snd("GetGuns")

    def sandbox_toggle_mace(self):
        self.mace = None if self.mace else Mace(self.ship, 40)
        self.snd("Pickup Mace" if self.mace else "Switch Guns")

    def sandbox_clear(self):
        for e in self.enemies:
            self._fx("Small Gore", e.x, e.y, "Explosions", 1.2)
        self.enemies.clear()
        self.shots = [sh for sh in self.shots if sh.team == "player"]

    # ------------------------------------------------------------ info
    @property
    def bonus_left(self) -> int:
        return max(0, int(self.level.bonus_seconds - self.t))

    def nearest_objective(self):
        """EZT más cercano o, si no quedan, el portal (para el indicador azul)."""
        if self.ezts:
            return min(self.ezts, key=lambda z: dist(self.ship, z))
        carriers = [e for e in self.enemies if e.data.get("carrying")]
        if carriers:
            return min(carriers, key=lambda z: dist(self.ship, z))
        return self.gate

    def nearest_enemy(self):
        live = [e for e in self.enemies if e.data["warp"] <= 0]
        return min(live, key=lambda e: dist(self.ship, e), default=None)

    @property
    def shield_ratio(self) -> float:
        return max(0.0, min(1.0, self.shield / self.P["shield_max"]))


def _pilot_property(name):
    return property(lambda self: getattr(self.cur, name), lambda self, v: setattr(self.cur, name, v))


for _name in PILOT_FIELDS:
    setattr(World, _name, _pilot_property(_name))
