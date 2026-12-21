"""Dibujo de la partida: fondo por capas, mundo, luz, partículas, indicadores y HUD.

Se dibuja sobre una View (gfx.py): coordenadas lógicas de 600 de alto que se pintan a la
resolución real de la pantalla. SCREEN_W / SCREEN_H son el tamaño lógico visible (800x600 en
formato original; en panorámico el ancho se adapta a la ventana).
"""
from __future__ import annotations

import math
import random
from collections import OrderedDict

import pygame

from .assets import Assets
from ..core.i18n import T
from ..core.sim import World, WORLD_W, WORLD_H, wrap_delta, vec, ENEMIES, POWERUPS

SCREEN_W, SCREEN_H = 800, 600


def set_view(w: float, h: float):
    global SCREEN_W, SCREEN_H
    SCREEN_W, SCREEN_H = w, h


GOODY_SPRITES = {
    "shield": "Shield", "extra_life": "Extra Life", "red_laser": "Red Laser Goody",
    "quad_laser": "Quad Laser Goody", "spread_gun": "Spread Gun Goody",
    "red_missile": "Red Missile Goody", "blue_missile": "Blue Missile Goody",
    "swarmer_missiles": "Swarmer Missiles", "mine": "Mine Goody",
    "electro_mine": "Electro Mine Goody", "companion_drone": "Companion Drone Goody",
    # objetos nuevos del remake (modelados con tools/model3d.py)
    "railgun": "Railgun Goody", "nova_bomb": "Nova Bomb", "afterburner": "Afterburner",
    "reflector": "Reflector", "magnet": "Magnet",
}
GOODY_NAMES = {
    "shield": "Escudo recargado", "extra_life": "¡Vida extra!", "red_laser": "Láseres rojos",
    "quad_laser": "Láser cuádruple", "spread_gun": "Cañón de dispersión", "red_missile": "Misiles rojos",
    "blue_missile": "Misiles azules", "swarmer_missiles": "Misiles enjambre", "mine": "Minas",
    "electro_mine": "Minas eléctricas", "companion_drone": "Dron compañero",
    "railgun": "Cañón de riel", "nova_bomb": "¡Bomba nova!", "afterburner": "Posquemador",
    "reflector": "Reflector", "magnet": "Imán",
}
# mejoras con tiempo: color del indicador del HUD y del efecto alrededor de la nave
POWER_COLORS = {"afterburner": (255, 150, 60), "reflector": (110, 230, 255), "magnet": (230, 90, 255)}
RACKS = {"red_missile": "Red Missile Rack", "blue_missile": "Blue Missile Rack",
         "swarmer_missiles": "Swarmer Missile Rack"}
GUN_OVERLAY = {"red_laser": "Red Lasers", "quad_laser": "Quad Lasers", "spread_gun": "Spread Gun"}
# Casillas de "Weapon Select" (centro x de cada hueco, medido sobre la imagen original)
WEAPON_SLOTS = [("red_laser", 14), ("quad_laser", 43), ("spread_gun", 72), ("red_missile", 101),
                ("blue_missile", 130), ("swarmer_missiles", 159), ("mine", 188), ("electro_mine", 217)]
SLOT_ICONS = {"red_laser": "Red Laser Select Icon", "quad_laser": "Quad Laser Select Icon",
              "spread_gun": "Spread Gun Select Icon", "red_missile": "Red Missile Select Icon",
              "blue_missile": "Blue Missile Select Icon", "swarmer_missiles": "Swarmer Missile Select Icon",
              "mine": "Mine Select Icon", "electro_mine": "Electro Mine Select Icon"}
WEAPON_NAMES = {"default": "Cañones de plasma", "red_laser": "Láseres rojos", "quad_laser": "Láser cuádruple",
                "spread_gun": "Cañón de dispersión", "red_missile": "Misiles rojos",
                "blue_missile": "Misiles azules",
                "swarmer_missiles": "Misiles enjambre", "railgun": "Cañón de riel"}

# Color de la luz de cada proyectil (para los brillos y las chispas de impacto)
SHOT_COLORS = {
    "Default Shot": (255, 190, 90), "Red Lasers Shot": (255, 70, 50), "Quad Laser Shot": (90, 255, 140),
    "Spread Gun Shot": (110, 170, 255), "Red Missile": (255, 140, 60), "Blue Missile": (90, 160, 255),
    "Swarmer Missile": (255, 120, 220), "Scout Shot": (255, 80, 200), "Drone Shot": (80, 220, 255),
    "Seed Shot": (140, 255, 80), "Death Worm Shot": (255, 90, 60), "enemy": (255, 120, 90),
    "Rail Shot": (150, 230, 255), "reflect": (120, 235, 255),
}
# Color de la llama de cada nave (luz y chispas de los motores)
FLAME_COLORS = {"t66x": ((120, 170, 255), (190, 225, 255))}

# Posición de los DOS motores de la T-77 respecto al centro, para cada una de las 32
# direcciones (medida sobre las llamas originales de "Ship Thrust"). El humo sale de aquí.
ENGINES = [
    ((-22, -12), (-24, 6)), ((-20, -16), (-25, 2)), ((-17, -19), (-25, -3)), ((-13, -22), (-25, -7)),
    ((-9, -23), (-23, -11)), ((-5, -24), (-21, -15)), ((0, -25), (-18, -18)), ((4, -24), (-14, -21)),
    ((8, -23), (-10, -23)), ((12, -21), (-6, -24)), ((16, -18), (-2, -25)), ((19, -15), (3, -24)),
    ((22, -11), (8, -24)), ((23, -7), (11, -21)), ((24, -3), (15, -19)), ((24, 2), (19, -16)),
    ((21, 6), (21, -12)), ((20, 11), (22, -8)), ((17, 14), (24, -4)), ((13, 17), (23, 1)),
    ((8, 19), (22, 5)), ((3, 21), (20, 10)), ((-2, 21), (18, 13)), ((-7, 20), (14, 17)),
    ((-11, 19), (9, 19)), ((-16, 16), (5, 20)), ((-20, 13), (0, 21)), ((-22, 9), (-5, 20)),
    ((-24, 5), (-10, 19)), ((-25, 1), (-15, 17)), ((-25, -4), (-18, 14)), ((-24, -8), (-21, 10)),
]
# Colores de estrellas (blancas, azuladas, amarillas y alguna rojiza)
STAR_COLORS = [(235, 240, 255), (200, 215, 255), (170, 195, 255), (255, 240, 210), (255, 220, 170),
               (255, 190, 160)]

C_TEXT = (220, 230, 255)
PLAYER_COLORS = [(110, 200, 255), (255, 150, 90), (140, 255, 140), (230, 140, 255)]
C_DIM = (130, 145, 180)
C_ACCENT = (110, 200, 255)
C_WARN = (255, 110, 80)
C_GOLD = (255, 212, 59)


def text(screen, font, txt, x, y, color=C_TEXT, anchor="topleft", shadow=True):
    """Texto traducido. Sobre una View se genera a resolución real (nítido)."""
    txt = T(txt)
    if hasattr(screen, "text"):
        return screen.text(font, txt, x, y, color, anchor, shadow)
    if shadow:
        sh = font.render(txt, True, (0, 0, 0))
        screen.blit(sh, sh.get_rect(**{anchor: (int(x) + 2, int(y) + 2)}))
    surf = font.render(txt, True, color)
    r = surf.get_rect(**{anchor: (int(x), int(y))})
    screen.blit(surf, r)
    return r


def dir_and_residual(angle: float):
    """Frame de los 32 originales más cercano y el giro que falta para el ángulo exacto."""
    d = int(round(angle % 360 / 11.25)) % 32
    res = (angle - d * 11.25 + 180) % 360 - 180
    return d, res


# ---------------------------------------------------------------- partículas


class Particles:
    """Partículas decorativas en coordenadas del mundo (no afectan a la partida)."""
    MAX = 1400

    def __init__(self):
        self.items: list[list] = []     # [x, y, vx, vy, edad, vida, tamaño, color, aditiva, rozamiento]
        self.rng = random.Random(3)
        self.quality = 1.0

    def emit(self, x, y, n, color, speed=(60, 220), life=(0.3, 0.8), size=(2, 4), add=True, drag=2.0,
             spread=360, angle=0, inherit=(0, 0)):
        rng = self.rng
        n = n * self.quality
        n = int(n) + (1 if rng.random() < n - int(n) else 0)
        for _ in range(n):
            if len(self.items) >= self.MAX:
                self.items.pop(0)
            a = math.radians(angle + rng.uniform(-spread / 2, spread / 2))
            sp = rng.uniform(*speed)
            c = color if not isinstance(color, list) else rng.choice(color)
            self.items.append([x, y, math.cos(a) * sp + inherit[0], math.sin(a) * sp + inherit[1], 0.0,
                               rng.uniform(*life), rng.uniform(*size), c, add, drag])

    def update(self, dt):
        alive = []
        for p in self.items:
            p[4] += dt
            if p[4] >= p[5]:
                continue
            k = 1 - p[9] * dt
            p[2] *= k
            p[3] *= k
            p[0] = (p[0] + p[2] * dt) % WORLD_W
            p[1] = (p[1] + p[3] * dt) % WORLD_H
            alive.append(p)
        self.items = alive

    def clear(self):
        self.items.clear()


# ---------------------------------------------------------------- fondo por capas


class Background:
    """Fondo con paralaje en capas.

    Arreglo del fallo "el planeta desaparece": se usa una cámara "desenrollada" que nunca
    salta al dar la vuelta al mundo, cada capa tiene su propio periodo y cada planeta se
    recorta según su tamaño real.
    """

    def __init__(self, assets: Assets):
        self.A = assets
        self.level = None
        self._grad = None

    def setup(self, level_number: int):
        self.level = level_number
        rng = random.Random(1000 + level_number * 7)
        # estrellas: (periodo, paralaje, número, brillo, tamaños)
        self.star_layers = []
        for period, par, n, bright, sizes in (((1700, 1300), 0.10, 170, 0.45, (0.8, 1.0)),
                                              ((2100, 1600), 0.25, 120, 0.7, (1.0, 1.2, 1.5)),
                                              ((2600, 1900), 0.55, 70, 1.0, (1.3, 1.6, 2.0))):
            stars = []
            for _ in range(n):
                c = rng.choice(STAR_COLORS)
                b = bright * rng.uniform(0.55, 1.0)
                stars.append((rng.uniform(0, period[0]), rng.uniform(0, period[1]), rng.choice(sizes),
                              rng.uniform(0, 6.28), rng.random() < 0.3,
                              (int(c[0] * b), int(c[1] * b), int(c[2] * b)), rng.random() < 0.08))
            self.star_layers.append((period, par, stars))
        sheet = "Backgrounds/Red On Red" if (level_number // 3) % 2 else "Backgrounds/Blue On Black"
        self.sheet = self.A.sprite(sheet) or self.A.sprite("Backgrounds/Blue On Black")
        n = len(self.sheet) if self.sheet else 0
        self.neb_period = (3400, 2600)
        self.neb_par = 0.38
        self.nebulae = []
        if n:
            picks = rng.sample(range(n), min(n, 9))
            placed = []
            for i in picks:
                for _ in range(30):              # que no se amontonen
                    x, y = rng.uniform(0, self.neb_period[0]), rng.uniform(0, self.neb_period[1])
                    if all(math.hypot(x - a, y - b) > 600 for a, b in placed):
                        break
                placed.append((x, y))
                surf, ox, oy = self.sheet.frames[i]
                self.nebulae.append((x, y, i, surf.get_width() / 2 + abs(ox + surf.get_width() / 2),
                                     surf.get_height() / 2 + abs(oy + surf.get_height() / 2)))
        tones = [(6, 8, 22), (14, 6, 20), (4, 12, 22), (12, 10, 6), (6, 14, 14)]
        self.tone = tones[level_number % len(tones)]
        self._grad = None

    def gradient(self, size):
        if self._grad is None or self._grad.get_size() != size:
            w, h = size
            g = pygame.Surface(size)
            r, gg, b = self.tone
            for y in range(h):
                k = 0.55 + 0.45 * math.sin(math.pi * y / max(1, h))
                g.fill((int(r * k), int(gg * k), int(b * k)), (0, y, w, 1))
            self._grad = g
        return self._grad

    @staticmethod
    def _tiles(base, period, size, half):
        x = base % period
        out = []
        k = -1
        while x + (k * period) - half < size:
            px = x + k * period
            if px + half > 0:
                out.append(px)
            k += 1
        return out

    def draw(self, v, ucx, ucy, t):
        """v: View; ucx, ucy: cámara "desenrollada" (no salta al dar la vuelta al mundo)."""
        v.target.blit(self.gradient((round(SCREEN_W * v.k) + 1, round(SCREEN_H * v.k) + 1)), (v.ox, v.oy))
        cx0, cy0 = ucx - SCREEN_W / 2, ucy - SCREEN_H / 2
        k = v.k
        for li, ((pw, ph), par, stars) in enumerate(self.star_layers):
            ox, oy = -cx0 * par, -cy0 * par
            for x, y, size, phase, twinkle, col, flare in stars:
                c = col
                if twinkle:
                    f = 0.6 + 0.4 * math.sin(t * 2.2 + phase)
                    c = (int(col[0] * f), int(col[1] * f), int(col[2] * f))
                for sx in self._tiles(x + ox, pw, SCREEN_W, 3):
                    for sy in self._tiles(y + oy, ph, SCREEN_H, 3):
                        px, py = v.px(sx, sy)
                        s = max(1, round(size * k))
                        v.target.fill(c, (px, py, s, s))
                        if flare and li == 2:          # las más cercanas y brillantes tienen halo
                            v.glow(c, 7, sx + size / 2, sy + size / 2, 0.5)
            if li == 1 and self.sheet:
                self._draw_nebulae(v, cx0, cy0)

    def _draw_nebulae(self, v, cx0, cy0):
        pw, ph = self.neb_period
        ox, oy = -cx0 * self.neb_par, -cy0 * self.neb_par
        for x, y, i, hw, hh in self.nebulae:
            for sx in self._tiles(x + ox, pw, SCREEN_W, hw):
                for sy in self._tiles(y + oy, ph, SCREEN_H, hh):
                    v.blit_frame(self.sheet.frames[i], sx, sy)


# ---------------------------------------------------------------- renderizador


class WorldRenderer:
    def __init__(self, view, assets: Assets):
        self.v = view
        self.A = assets
        self.bg = Background(assets)
        self.parts = Particles()
        self.show_markers = True
        self.effects = 2               # 0 = sin efectos, 1 = bajos, 2 = altos
        self.shake_enabled = True
        self.lookahead = True
        self.set_hud_scale("normal")
        self._world_id = None
        self.cam_x = self.cam_y = 0.0
        self.ucx = self.ucy = 0.0      # cámara desenrollada para el paralaje
        self.look_x = self.look_y = 0.0
        self.shake = 0.0
        self.shake_off = (0.0, 0.0)
        self.hurt = 0.0
        self.flash = 0.0
        self.alpha = 1.0               # interpolación entre el paso anterior y el actual
        self.popups: list[list] = []   # [x, y, texto|anillo, edad, color]
        self.notes: list[list] = []    # [texto, edad, color]
        self._last_t = None
        self._dt = 1 / 60
        self._cache: dict = {}
        self.score_shown = 0.0         # marcador que "rueda" hasta la puntuación real
        self.shield_shown = 1.0        # parte de la barra que se vacía despacio al recibir daño
        self._rocks: OrderedDict = OrderedDict()   # giros de asteroides (caché con límite de memoria)
        self._rock_bytes = 0

    def clear_caches(self):
        self._cache.clear()
        self._rocks.clear()
        self._rock_bytes = 0

    # compatibilidad con el código anterior
    @property
    def screen(self):
        return self.v

    @screen.setter
    def screen(self, value):
        self.v = value

    def set_hud_scale(self, size: str):
        """Tamaño de los textos del HUD: normal o grande."""
        k = 1.25 if size == "large" else 1.0
        A = self.A
        self.hud_k = k
        self.f_tiny = A.font(int(10 * k + 1))
        self.f_small = A.font(int(13 * k))
        self.f = A.font(int(16 * k))
        self.f_score = A.font(int(22 * k))
        self.f_big = A.font(int(30 * k))

    # ------------------------------------------------------------ cámara
    def reset(self, w: World):
        self._world_id = id(w)
        self.score_shown = float(w.score)
        self.shield_shown = w.shield_ratio
        self.cam_x, self.cam_y = w.ship.x, w.ship.y
        self.ucx, self.ucy = w.ship.x, w.ship.y
        self.look_x = self.look_y = 0.0
        self.shake = self.hurt = 0.0
        self.parts.clear()
        self.popups.clear()
        self.notes.clear()
        self.bg.setup(w.level.number)

    def ipos(self, o):
        """Posición interpolada entre el paso de física anterior y el actual (movimiento fluido)."""
        px = getattr(o, "px", None)
        if px is None or self.alpha >= 0.999:
            return o.x, o.y
        a = self.alpha
        return ((px + wrap_delta(o.x - px, WORLD_W) * a) % WORLD_W,
                (o.py + wrap_delta(o.y - o.py, WORLD_H) * a) % WORLD_H)

    def ship_angle(self, w):
        s = w.ship
        pa = getattr(s, "pangle", None)
        if pa is None:
            return s.angle
        return pa + ((s.angle - pa + 180) % 360 - 180) * self.alpha

    def update_camera(self, w: World, dt: float):
        s = w.ship
        sx, sy = self.ipos(s)
        lx = ly = 0.0
        if self.lookahead and w.respawn <= 0:
            lx, ly = s.vx * 0.32, s.vy * 0.32
            m = math.hypot(lx, ly)
            lim = min(150, SCREEN_W * 0.18)
            if m > lim:
                lx, ly = lx / m * lim, ly / m * lim
        k = 1 - math.exp(-dt * 3.0)
        self.look_x += (lx - self.look_x) * k
        self.look_y += (ly - self.look_y) * k
        tx, ty = (sx + self.look_x) % WORLD_W, (sy + self.look_y) % WORLD_H
        dx, dy = wrap_delta(tx - self.cam_x, WORLD_W), wrap_delta(ty - self.cam_y, WORLD_H)
        self.cam_x = (self.cam_x + dx) % WORLD_W
        self.cam_y = (self.cam_y + dy) % WORLD_H
        self.ucx += dx
        self.ucy += dy
        self.shake = max(0.0, self.shake - dt * 18)
        if self.shake > 0 and self.shake_enabled:
            a = random.uniform(0, 6.28)
            self.shake_off = (math.cos(a) * self.shake, math.sin(a) * self.shake)
        else:
            self.shake_off = (0.0, 0.0)
        self.hurt = max(0.0, self.hurt - dt * 1.8)
        self.flash = max(0.0, self.flash - dt * 2.5)

    def to_screen(self, w, x, y):
        return (wrap_delta(x - self.cam_x, WORLD_W) + SCREEN_W / 2 + self.shake_off[0],
                wrap_delta(y - self.cam_y, WORLD_H) + SCREEN_H / 2 + self.shake_off[1])

    def obj_screen(self, w, o):
        return self.to_screen(w, *self.ipos(o))

    def ship_screen(self, w):
        return self.obj_screen(w, w.ship)

    @staticmethod
    def visible(sx, sy, margin=150):
        return -margin < sx < SCREEN_W + margin and -margin < sy < SCREEN_H + margin

    def background(self, cx, cy, level_number=1):
        """Fondo animado para los menús."""
        if self.bg.level != level_number:
            self.bg.setup(level_number)
        self.bg.draw(self.v, cx, cy, cx / 40)

    # ------------------------------------------------------------ efectos
    def on_vfx(self, w: World, events):
        """Convierte los avisos de la simulación en partículas, sacudidas y textos."""
        P = self.parts
        q = self.effects
        for kind, x, y, extra in events:
            if kind == "spark" and q:
                col = SHOT_COLORS.get(extra, (255, 200, 120))
                P.emit(x, y, 7, [col, (255, 255, 230)], speed=(80, 260), life=(0.12, 0.35), size=(1, 3))
            elif kind in ("explode", "shock") and q:
                big = float(extra or 1)
                if kind == "shock":
                    P.emit(x, y, 30 * big, [(120, 220, 255), (200, 240, 255)], speed=(60, 380), life=(0.2, 0.6))
                else:
                    P.emit(x, y, 26 * big, [(255, 180, 60), (255, 110, 30), (255, 240, 180)],
                           speed=(40, 300 * min(2, big)), life=(0.3, 1.0), size=(2, 5))
                    P.emit(x, y, 10 * big, [(90, 80, 70), (60, 55, 50)], speed=(20, 90), life=(0.6, 1.4),
                           size=(3, 6), add=False, drag=1.2)
                self._ring(x, y, 40 * big, (255, 200, 120) if kind == "explode" else (120, 220, 255))
                self.kick(w, x, y, 5 * big)
            elif kind == "gore" and q:
                big = float(extra)
                P.emit(x, y, 18 * big, [(180, 40, 30), (120, 200, 60), (220, 90, 40)], speed=(40, 220),
                       life=(0.4, 1.0), size=(2, 4), add=False, drag=2.5)
                P.emit(x, y, 14 * big, [(255, 160, 60), (255, 220, 120)], speed=(60, 240), life=(0.2, 0.6))
                self.kick(w, x, y, 3 * big)
            elif kind == "rocks" and q:
                r = float(extra)
                P.emit(x, y, r / 3, [(120, 105, 90), (90, 80, 70), (150, 135, 115)], speed=(30, 160),
                       life=(0.5, 1.3), size=(2, 4), add=False, drag=1.0)
                P.emit(x, y, r / 5, [(255, 200, 120)], speed=(60, 200), life=(0.15, 0.4))
            elif kind == "hurt":
                if abs(wrap_delta(x - w.ship.x, WORLD_W)) > 40 or abs(wrap_delta(y - w.ship.y, WORLD_H)) > 40:
                    continue                         # daño a otro jugador: sin destello rojo
                self.hurt = min(1.0, self.hurt + 0.25 + float(extra) / 60)
                self.shake = min(14, self.shake + 3 + float(extra) / 6)
            elif kind == "score":
                self.popup(x, y, f"+{extra}", C_GOLD)
            elif kind == "ezt":
                if q:
                    P.emit(x, y, 26, [(255, 220, 90), (255, 255, 200)], speed=(40, 200), life=(0.3, 0.9))
                self.popup(x, y, f"+{extra}", C_GOLD)
            elif kind == "pickup":
                if q:
                    P.emit(x, y, 22, [(120, 255, 160), (230, 255, 240)], speed=(40, 180), life=(0.3, 0.8))
                self.note(GOODY_NAMES.get(extra, extra), C_ACCENT if extra != "extra_life" else C_GOLD)
            elif kind == "nova":
                r = float(extra or 400)
                for k in (0.55, 0.8, 1.0):
                    self._ring(x, y, r * k / 1.5, (255, 190, 90) if k < 1 else (255, 240, 200))
                if q:
                    P.emit(x, y, 120, [(255, 200, 90), (255, 120, 40), (255, 250, 220)], speed=(200, r * 1.6),
                           life=(0.3, 0.8), size=(2, 5))
                self.kick(w, x, y, 16)
                if abs(wrap_delta(x - w.ship.x, WORLD_W)) < 900 and abs(wrap_delta(y - w.ship.y, WORLD_H)) < 700:
                    self.flash = min(0.8, self.flash + 0.6)        # destello blanco de la pantalla
            elif kind == "power" and q:
                col = POWER_COLORS.get(extra, C_ACCENT)
                P.emit(x, y, 30, [col, (255, 255, 255)], speed=(60, 220), life=(0.3, 0.8))
                self._ring(x, y, 50, col)
            elif kind == "warp" and q:
                P.emit(x, y, 20, [(190, 120, 255), (120, 160, 255)], speed=(20, 120), life=(0.4, 1.0))
            elif kind == "gate":
                if q:
                    P.emit(x, y, 40, [(120, 230, 255), (230, 250, 255)], speed=(60, 260), life=(0.5, 1.2))
                self.note("¡Portal de salida abierto!", C_ACCENT)
            elif kind == "wave":
                self.note(f"OLEADA {extra}", C_GOLD)
            elif kind == "wave_clear":
                self.note(f"¡Oleada superada! +{extra}", C_ACCENT)
            elif kind == "boss":
                self.note("¡Nave nodriza a la vista!", C_WARN)
                self.shake = min(14, self.shake + 6)
            elif kind == "boss_down":
                self.note("¡Nave nodriza destruida!", C_GOLD)
                self.popup(x, y, f"+{extra}", C_GOLD)
                self.kick(w, x, y, 14)

    def kick(self, w, x, y, amount):
        """Sacudida de cámara según la distancia a la explosión."""
        sx, sy = self.to_screen(w, x, y)
        cx, cy = self.ship_screen(w)
        d = math.hypot(sx - cx, sy - cy)
        if d < 600:
            self.shake = min(14, self.shake + amount * (1 - d / 600))

    def _ring(self, x, y, radius, color):
        self.popups.append([x, y, ("ring", radius), 0.0, color])

    def popup(self, x, y, txt, color):
        self.popups.append([x, y, txt, 0.0, color])

    def note(self, txt, color=C_ACCENT):
        self.notes = [n for n in self.notes if n[0] != txt]
        self.notes.append([txt, 0.0, color])
        del self.notes[:-3]

    # ------------------------------------------------------------ mundo
    def _sprite_at(self, sprite, e, sx, sy, directional, t=None, shadow=False):
        v = self.v
        if not sprite:
            v.circle((255, 0, 255), (sx, sy), e.radius, 1)
            return
        if directional and len(sprite) == 32:
            d, res = dir_and_residual(e.angle)
            fr = sprite.frames[d]
            if shadow and self.effects:
                v.shadow_frame(fr, sx, sy, res)
            v.blit_frame_rot(fr, sx, sy, res)
        else:
            fr = sprite.frame_anim(e.age if t is None else t)
            if shadow and self.effects:
                v.shadow_frame(fr, sx, sy)
            v.blit_frame(fr, sx, sy)

    def draw(self, w: World, t: float, dt: float | None = None):
        A, v = self.A, self.v
        if self._world_id != id(w):
            self.reset(w)
        if dt is None:
            dt = 0.0 if self._last_t is None else max(0.0, min(0.1, t - self._last_t))
        self._last_t = t
        self._dt = dt
        self.update_camera(w, dt)
        self.parts.quality = (0, 0.45, 1.0)[self.effects]
        self.parts.update(dt)
        self.bg.draw(v, self.ucx + self.shake_off[0], self.ucy + self.shake_off[1], t)
        fx_on = self.effects > 0
        lights = []                     # (color, radio, x, y, intensidad) para la pasada aditiva

        if w.gate:
            sx, sy = self.obj_screen(w, w.gate)
            if self.visible(sx, sy, 200):
                for name in ("Sequences/ExitGate", "Sequences/Exit Gate Lights", "Sequences/Jump Gate Vortex"):
                    sp = A.sprite(name)
                    if sp:
                        v.blit_frame(sp.frame_anim(t), sx, sy)
                lights.append(((80, 200, 255), 110, sx, sy, 0.55 + 0.25 * math.sin(t * 3)))

        for o in w.debris:
            sx, sy = self.obj_screen(w, o)
            if self.visible(sx, sy, o.radius + 60):
                sp = A.sprite("Debris/" + o.data["sprite"])
                if sp:
                    # se gira la imagen ya ampliada: bordes limpios a cualquier resolución
                    if self.effects:
                        sh = self._rock(sp, o.angle, True)
                        v.target.blit(sh, sh.get_rect(center=v.px(sx + 8, sy + 10)))
                    v.blit_native(self._rock(sp, o.angle), sx, sy)

        for z in w.ezts:
            sx, sy = self.obj_screen(w, z)
            if self.visible(sx, sy):
                for name in ("Goodies/EZT Ring", "Goodies/EZT"):
                    sp = A.sprite(name)
                    if sp:
                        v.blit_frame(sp.frame_anim(t), sx, sy)
                lights.append(((255, 200, 70), 34, sx, sy, 0.5 + 0.3 * math.sin(t * 4 + z.id)))

        for g in w.goodies:
            sx, sy = self.obj_screen(w, g)
            if self.visible(sx, sy):
                bob = math.sin(t * 2.5 + g.id) * 2          # flotan suavemente
                self._sprite_at(A.sprite("Goodies/" + GOODY_SPRITES.get(g.data["type"], "Shield")), g,
                                sx, sy + bob, False)
                lights.append(((90, 255, 150), 26, sx, sy + bob, 0.35 + 0.2 * math.sin(t * 5 + g.id)))

        for h in w.helpers:
            sx, sy = self.obj_screen(w, h)
            if self.visible(sx, sy):
                if h.data["sprite"] == "Electro Mine":
                    aura = A.sprite("Player/Electro Mine Aura")
                    if aura:
                        v.blit_frame(aura.frame_anim(h.age), sx, sy)
                self._sprite_at(A.sprite("Player/" + h.data["sprite"]), h, sx, sy, h.kind == "drone")
                if h.kind == "mine" and int(t * 4) % 2:
                    lights.append(((255, 60, 40) if h.data["kind"] == "mine" else (80, 200, 255), 22, sx, sy, 0.8))

        self._draw_particles(w, additive=False)

        for f in w.fx:            # estelas de misil por debajo de todo lo demás
            if f.kind == "fx" and f.data["sprite"] == "Missile Trails":
                sx, sy = self.to_screen(w, f.x, f.y)
                sp = A.sprite("Player/Missile Trails")
                if sp and self.visible(sx, sy):
                    v.blit_frame(sp.frame_anim(f.age, loop=False), sx, sy)

        for e in w.enemies:
            sx, sy = self.obj_screen(w, e)
            if e.data["type"] == "death_worm" and e.data["warp"] <= 0:
                for x, y, a, name in reversed(w.worm_segments(e)):
                    px, py = self.to_screen(w, x, y)
                    sp = A.sprite("Enemies/" + name)
                    if sp and self.visible(px, py):
                        d, res = dir_and_residual(a)
                        v.blit_frame_rot(sp.frames[d], px, py, res)
            if not self.visible(sx, sy) or e.data["warp"] > 0:
                continue
            spec = ENEMIES[e.data["type"]]
            if "aura_radius" in spec:
                if int(t * 12) % 3:
                    aura = A.sprite("Player/Electro Mine Aura")
                    if aura:
                        v.blit_frame(aura.frame_anim(e.age), sx, sy)
                lights.append(((80, 200, 255), spec["aura_radius"], sx, sy, 0.25 + 0.15 * math.sin(t * 20)))
            if "thrust" in spec and e.data.get("thrust"):        # naves enemigas: llama del motor
                thr = A.sprite("Enemies/" + spec["thrust"])
                if thr and len(thr) >= 384:
                    d, res = dir_and_residual(e.angle)
                    anim = int(t * 30) + e.id
                    v.blit_frame_rot(thr.frames[(anim // 4 % 3) * 128 + d * 4 + anim % 4], sx, sy, res)
            self._sprite_at(A.sprite("Enemies/" + e.data["sprite"]), e, sx, sy, True, shadow=True)
            if spec.get("boss"):
                pulse = 0.5 + 0.3 * math.sin(t * 4 + e.id)
                lights.append(((255, 60, 120), 150, sx, sy, 0.35 * pulse))
                lights.append(((255, 90, 40), 40, sx, sy, pulse))
            if e.data.get("carrying"):
                sp = A.sprite("Goodies/EZT")
                if sp:
                    v.blit_frame(sp.frame_anim(t), sx, sy - e.radius - 6)
            if e.data.get("stun", 0) > 0 and int(t * 10) % 2:
                v.circle((120, 200, 255), (sx, sy), e.radius + 6, 1)

        for s in w.shots:
            sx, sy = self.obj_screen(w, s)
            if not self.visible(sx, sy, 40):
                continue
            sp = A.find(s.data["sprite"])
            if s.kind == "missile":
                thr = A.sprite("Player/" + s.data.get("thrust", ""))
                if thr:
                    d, res = dir_and_residual(s.angle)
                    v.blit_frame_rot(thr.frames[d], sx, sy, res)
            directional = s.kind in ("missile", "pshot") and sp is not None and len(sp) == 32
            self._sprite_at(sp, s, sx, sy, directional)
            col = SHOT_COLORS.get(s.data["sprite"], (255, 200, 120))
            lights.append((col, 26 if s.kind == "missile" else 16, sx, sy, 0.8))

        me = w.cur
        for p in getattr(w, "pilots", [me]):       # todos los jugadores (uno en la campaña)
            if p.respawn > 0 or getattr(p, "out", False):
                continue
            w.cur = p
            if w.mace:
                self.draw_mace(w)
            self.draw_ship(w, t, lights)
            if p is not me:                          # nombre sobre las naves de los compañeros
                sx, sy = self.ship_screen(w)
                col = PLAYER_COLORS[p.pid % 4]
                v.text(self.f_small, p.name or "Piloto", sx, sy - 44, col, "center", True)
                v.rect(col, (sx - 18, sy - 34, 36 * w.shield_ratio, 3))
        w.cur = me

        for f in w.fx:
            if f.kind == "flash":
                me = w.cur
                owner = next((p for p in getattr(w, "pilots", [me]) if p.pid == f.data.get("pid", me.pid)), me)
                w.cur = owner
                if w.respawn <= 0:
                    sp = A.sprite("Player/" + f.data["sprite"])
                    if sp and len(sp) >= 128:
                        d, res = dir_and_residual(self.ship_angle(w))
                        n = len(sp) // 32
                        cx, cy = self.ship_screen(w)
                        v.blit_frame_rot(sp.frames[d * n + min(n - 1, int(f.age * 30))], cx, cy, res)
                w.cur = me
                continue
            if f.data["sprite"] == "Missile Trails":
                continue
            sx, sy = self.to_screen(w, f.x, f.y)
            if self.visible(sx, sy):
                sp = A.sprite(f"{f.data['seq']}/{f.data['sprite']}")
                if sp:
                    v.blit_frame(sp.frame_anim(f.age, loop=False), sx, sy)
                k = 1 - f.age / max(0.01, f.life)
                if f.data["seq"] == "Explosions" and f.data["sprite"] != "Goodie PickUp Puff":
                    big = 70 if "Large" in f.data["sprite"] or f.data["sprite"] == "HugeMine" else 42
                    lights.append(((255, 150, 60), big, sx, sy, k))

        if fx_on:
            for col, rad, x, y, strength in lights:
                v.glow(col, rad, x, y, strength * (0.8 if self.effects == 1 else 1.0))
            self._draw_particles(w, additive=True)

        if self.show_markers and w.respawn <= 0 and w.state == "playing":
            self.draw_markers(w, t)
        self._draw_popups(w)
        self._overlays()

    ROCK_BUDGET = 96 * 1024 * 1024      # bytes como máximo para los giros guardados

    def _rock(self, sp, angle, shadow=False):
        """Asteroide (o su sombra) girado en pasos de 3 grados, a resolución real.

        Se guardan los últimos usados hasta ROCK_BUDGET bytes: a 4K una imagen girada ocupa
        bastante, así que no se precalculan todos los ángulos.
        """
        step = int(round(angle % 360 / 3)) % 120
        key = (id(sp), self.v.kq, step, shadow)
        img = self._rocks.get(key)
        if img is not None:
            self._rocks.move_to_end(key)
            return img
        base = self.v.scaled(sp.frames[0][0])
        if shadow:
            skey = ("rock_shadow", id(sp), self.v.kq)
            sb = self._cache.get(skey)
            if sb is None:
                sb = base.copy()
                sb.fill((0, 0, 0, 90), special_flags=pygame.BLEND_RGBA_MULT)
                self._cache[skey] = sb
            base = sb
        img = pygame.transform.rotate(base, -step * 3)
        size = img.get_width() * img.get_height() * 4
        self._rocks[key] = img
        self._rock_bytes += size
        while self._rock_bytes > self.ROCK_BUDGET and len(self._rocks) > 1:
            _, old = self._rocks.popitem(last=False)
            self._rock_bytes -= old.get_width() * old.get_height() * 4
        return img

    def _draw_particles(self, w, additive):
        v = self.v
        k = v.k
        for x, y, vx, vy, age, life, size, col, add, drag in self.parts.items:
            if add != additive:
                continue
            sx, sy = self.to_screen(w, x, y)
            if not (-10 < sx < SCREEN_W + 10 and -10 < sy < SCREEN_H + 10):
                continue
            f = 1 - age / life
            if additive:
                v.glow(col, size * 3, sx, sy, f)
            else:
                c = (int(col[0] * (0.4 + 0.6 * f)), int(col[1] * (0.4 + 0.6 * f)), int(col[2] * (0.4 + 0.6 * f)))
                sz = max(1, round(size * (0.5 + 0.5 * f) * k))
                px, py = v.px(sx, sy)
                v.target.fill(c, (px, py, sz, sz))

    def _draw_popups(self, w):
        v = self.v
        dt = self._dt
        keep = []
        for p in self.popups:
            x, y, what, age, col = p
            p[3] = age = age + dt
            ring = isinstance(what, tuple)
            life = 0.45 if ring else 1.1
            if age > life:
                continue
            keep.append(p)
            sx, sy = self.to_screen(w, x, y)
            f = age / life
            if ring:
                if self.effects:
                    r = what[1] * (0.3 + 1.2 * f)
                    c = tuple(int(c * (1 - f)) for c in col)
                    if r > 1:
                        v.circle(c, (sx, sy), r, max(1, 4 * (1 - f)))
            else:
                v.text(self.f, what, sx, sy - 18 - 40 * f, col, "center", True, alpha=255 * (1 - f * f))
        self.popups = keep

    def _overlay(self, kind):
        """Viñeta oscura en los bordes o destello rojo de daño, del tamaño real de la pantalla."""
        v = self.v
        size = (round(SCREEN_W * v.k) + 1, round(SCREEN_H * v.k) + 1)
        key = (kind, size)
        surf = self._cache.get(key)
        if surf is None:
            sw, sh = 64, 48
            small = pygame.Surface((sw, sh), pygame.SRCALPHA)
            col = (0, 0, 0) if kind == "vignette" else (255, 25, 15)
            top = 120 if kind == "vignette" else 200
            for y in range(sh):
                for x in range(sw):
                    dx, dy = (x + 0.5) / sw * 2 - 1, (y + 0.5) / sh * 2 - 1
                    d = min(1.0, math.hypot(dx, dy) / 1.25)
                    a = max(0.0, (d - 0.45) / 0.55) ** 2
                    small.set_at((x, y), col + (int(top * a),))
            surf = pygame.transform.smoothscale(small, size)
            self._cache[key] = surf
        return surf

    def _overlays(self):
        v = self.v
        tgt = v.target
        if self.effects:
            tgt.blit(self._overlay("vignette"), (v.ox, v.oy))
        if self.hurt > 0.01:
            img = self._overlay("hurt")
            img.set_alpha(int(255 * min(1.0, self.hurt)))
            tgt.blit(img, (v.ox, v.oy))
        if self.flash > 0.01 and self.effects:
            tgt.fill((int(120 * self.flash),) * 2 + (int(70 * self.flash),), (v.ox, v.oy, round(SCREEN_W * v.k),
                     round(SCREEN_H * v.k)), special_flags=pygame.BLEND_RGB_ADD)

    def draw_mace(self, w: World):
        A, v = self.A, self.v
        link = A.sprite("Player/Mace Chain Link")
        pts = w.mace.pts
        for x, y in pts[1:-1]:
            sx, sy = self.to_screen(w, x % WORLD_W, y % WORLD_H)
            if link:
                v.blit_frame(link.frames[0], sx, sy)
        bx, by = pts[-1]
        px, py = pts[-2]
        a = math.degrees(math.atan2(by - py, bx - px))
        ball = A.sprite("Player/Mace End")
        sx, sy = self.to_screen(w, bx % WORLD_W, by % WORLD_H)
        if ball:
            d, res = dir_and_residual(a)
            v.blit_frame_rot(ball.frames[d], sx, sy, res)

    def draw_ship(self, w: World, t: float, lights=None):
        A, v = self.A, self.v
        s = w.ship
        cx, cy = self.ship_screen(w)
        ang = self.ship_angle(w)
        d, res = dir_and_residual(ang)            # frame original + giro continuo que falta
        shielded = w.invuln > 0 or w.hit_flash > 0
        if w.thrusting and self.effects:
            # humo y chispas de cada motor: los de la T-77 se midieron en sus llamas originales; las naves
            # modeladas traen la posición de sus toberas ("engines", con la nave mirando a la derecha)
            bx6, by6 = vec(ang + 180, 6)
            light, spark = FLAME_COLORS.get(w.ship_type, ((255, 170, 90), (255, 200, 120)))
            if "engines" in w.ship_spec:
                ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                engines = [(ex * ca - ey * sa, ex * sa + ey * ca) for ex, ey in w.ship_spec["engines"]]
            else:
                engines = ENGINES[d]
            boost = w.power["afterburner"] > 0
            for ex, ey in engines:
                wx, wy = (s.x + ex + bx6) % WORLD_W, (s.y + ey + by6) % WORLD_H
                self.parts.emit(wx, wy, 2.5 if boost else 1, [(120, 180, 255), spark],
                                speed=(120, 260) if boost else (60, 140),
                                life=(0.12, 0.3), size=(2, 3), spread=30, angle=ang + 180,
                                inherit=(s.vx * 0.5, s.vy * 0.5))
                self.parts.emit(wx, wy, 0.6, [(110, 110, 120), (80, 80, 90)], speed=(30, 70),
                                life=(0.4, 0.8), size=(3, 5), spread=40, angle=ang + 180, add=False,
                                drag=1.5, inherit=(s.vx * 0.3, s.vy * 0.3))
                if lights is not None:
                    lights.append((light, 26 if boost else 18, cx + ex, cy + ey,
                                   0.55 + 0.2 * math.sin(t * 40 + ex)))
        ship = A.sprite("Player/" + w.ship_spec["sprite"]) or A.sprite("Player/Ship")
        if ship and self.effects:
            v.shadow_frame(ship.frames[d % len(ship)], cx, cy, res, dx=9, dy=12)
        if shielded:
            under = A.sprite("Player/Shield Under")
            if under:
                v.blit_frame(under.frame_anim(t), cx, cy)
            if lights is not None:
                lights.append(((90, 120, 255), 60, cx, cy, 0.4))
        if w.thrusting:
            thr = A.sprite("Player/" + w.ship_spec["thrust"]) or A.sprite("Player/Ship Thrust")
            if thr and len(thr) >= 384:
                anim = int(t * 30)
                # 3 animaciones x 32 direcciones x 4 subframes
                v.blit_frame_rot(thr.frames[(anim // 4 % 3) * 128 + d * 4 + anim % 4], cx, cy, res)
        if w.mace:
            hook = A.sprite("Player/Mace Hook")
            if hook:
                v.blit_frame_rot(hook.frames[d % len(hook)], cx, cy, res)
        if ship:
            v.blit_frame_rot(ship.frames[d % len(ship)], cx, cy, res)
        gun = GUN_OVERLAY.get(w.current_gun)
        if gun:
            sp = A.sprite("Player/" + gun)
            if sp:
                v.blit_frame_rot(sp.frames[d % len(sp)], cx, cy, res)
        if w.missile_kind:
            rack = A.sprite("Player/" + RACKS[w.missile_kind])
            if rack:
                v.blit_frame_rot(rack.frames[d % len(rack)], cx, cy, res)
        if shielded:
            over = A.sprite("Player/Shield Over")
            if over and (w.invuln > 0.6 or w.hit_flash > 0 or int(t * 10) % 2 == 0):
                v.blit_frame(over.frame_anim(t), cx, cy)
        self.draw_powers(w, t, cx, cy, lights)

    def draw_powers(self, w: World, t: float, cx: float, cy: float, lights=None):
        """Efectos de las mejoras con tiempo: burbuja del reflector, anillo del imán, brillo del posquemador."""
        v = self.v
        pw = w.power
        blink = lambda left: left > 2 or int(t * 8) % 2 == 0           # parpadea al acabarse  # noqa: E731
        if pw["reflector"] > 0 and blink(pw["reflector"]):
            col = POWER_COLORS["reflector"]
            r = 36 + 2 * math.sin(t * 6)
            if self.effects:
                v.glow(col, r + 18, cx, cy, 0.12)
            v.circle(col, (cx, cy), r, 2)
            for i in range(6):                                  # facetas hexagonales que giran
                a = math.radians(t * 70 + i * 60)
                b = math.radians(t * 70 + (i + 1) * 60)
                v.line((200, 250, 255), (cx + math.cos(a) * r, cy + math.sin(a) * r),
                       (cx + math.cos(b) * r, cy + math.sin(b) * r), 1)
        if pw["magnet"] > 0 and blink(pw["magnet"]):
            col = POWER_COLORS["magnet"]
            f = (t * 0.8) % 1                                   # ondas que se cierran hacia la nave
            for k in (f, (f + 0.5) % 1):
                r = 26 + 90 * (1 - k)
                c = tuple(int(c * k) for c in col)
                v.circle(c, (cx, cy), r, 1)
        if pw["afterburner"] > 0 and blink(pw["afterburner"]) and lights is not None and w.thrusting:
            bx, by = vec(self.ship_angle(w) + 180, 34)              # estela de luz detrás de los motores
            lights.append((POWER_COLORS["afterburner"], 34, cx + bx, cy + by, 0.4 + 0.15 * math.sin(t * 30)))

    def draw_markers(self, w: World, t: float):
        """Círculo azul hacia el EZT/portal más cercano y barra roja hacia el enemigo más cercano."""
        A, v = self.A, self.v
        cx, cy = self.ship_screen(w)
        obj = w.nearest_objective()
        if obj is not None:
            sx, sy = self.obj_screen(w, obj)
            if not (40 < sx < SCREEN_W - 40 and 40 < sy < SCREEN_H - 40):
                a = math.atan2(sy - cy, sx - cx)
                m = A.sprite("Player/EZT Marker")
                mx, my = cx + math.cos(a) * 58, cy + math.sin(a) * 58
                if m:
                    v.blit_frame(m.frames[0], mx, my)
                    v.circle((90, 170, 255), (mx, my), 7, 1)
                    v.glow((60, 140, 255), 14, mx, my, 0.6)
        en = w.nearest_enemy()
        if en is not None:
            sx, sy = self.obj_screen(w, en)
            if not (0 < sx < SCREEN_W and 0 < sy < SCREEN_H):
                ang = math.degrees(math.atan2(sy - cy, sx - cx))
                bar = A.sprite("Player/Enemy Marker")
                if bar:
                    surf, ox, oy = bar.frames[0]
                    img = pygame.transform.rotate(v.scaled(surf), -ang)
                    r = (ox + surf.get_width() / 2)
                    mx, my = cx + math.cos(math.radians(ang)) * r, cy + math.sin(math.radians(ang)) * r
                    v.blit_native(img, mx, my)

    # ------------------------------------------------------------ HUD
    def hud(self, w: World, t: float):
        A, v = self.A, self.v
        lv = w.level
        # barra de escudo (arriba, a todo lo ancho)
        frame = A.sprite("Interface/Shield Bar Frame")
        light = A.sprite("Interface/Shield Bar Light")
        ratio = w.shield_ratio
        if frame:
            self._stretch(frame.frames[0][0], 0, 0, SCREEN_W)
        dt = self._dt
        # el daño recibido se queda marcado en blanco un momento y se vacía despacio
        if ratio < self.shield_shown:
            self.shield_shown = max(ratio, self.shield_shown - dt * 0.45)
        else:
            self.shield_shown = ratio
        if light:
            lh = light.frames[0][0].get_height()
            if self.shield_shown > ratio + 0.002:
                v.fill((255, 235, 200), (SCREEN_W * ratio, 3, SCREEN_W * (self.shield_shown - ratio), lh))
            lw = SCREEN_W * ratio
            if lw > 0:
                self._stretch(light.frames[0][0], 0, 3, SCREEN_W, clip=lw)
            if ratio < 0.3 and w.state == "playing":       # escudo bajo: la barra late en rojo
                pulse = 0.5 + 0.5 * math.sin(t * 9)
                v.alpha_rect((255, 40, 30, int(70 + 110 * pulse)), (0, 3, max(2, lw), lh))
        pc = C_TEXT if ratio > 0.6 else (C_GOLD if ratio > 0.3 else C_WARN)
        text(v, self.f_tiny, f"{int(round(ratio * 100))}%", SCREEN_W - 8, 9, pc, "topright")
        # selector de armas
        ws = A.sprite("Interface/Weapon Select")
        wx, wy = 6, 24
        if ws:
            ws.blit_topleft(v, wx, wy)
            owned = {g: None for g in w.guns if g != "default"}
            owned.update({m: n for m, n in w.missile_stock.items() if n > 0})
            owned.update({m: n for m, n in w.mine_stock.items() if n > 0})
            for key, sx in WEAPON_SLOTS:
                if key in owned:
                    ic = A.sprite("Interface/" + SLOT_ICONS[key])
                    if ic:
                        v.blit_frame(ic.frames[0], wx + sx + 1, wy + 21)
                    if owned[key] is not None and not w.sandbox:
                        text(v, self.f_tiny, str(owned[key]), wx + sx + 1, wy + 36, C_TEXT, "midtop")
            hl_gun = A.sprite("Interface/Weapon Select Gun Highlight")
            for key, sx in WEAPON_SLOTS[:6]:
                if key == w.weapon and hl_gun:
                    hl_gun.blit_topleft(v, wx + sx - 10, wy + 11)
            hl_mine = A.sprite("Interface/Weapon Select Mine Highlight")
            for key, sx in WEAPON_SLOTS[6:]:
                if w.mines and key == w.mine_kind and hl_mine:
                    hl_mine.blit_topleft(v, wx + sx - 10, wy + 11)
            self._rail_slot(w, wx + 236, wy + 9)
        text(v, self.f_small, WEAPON_NAMES[w.weapon], wx + 4, wy + 48, C_DIM)
        self._power_bars(w, t, wx + 4, wy + 68)
        # vidas
        life = A.sprite("Interface/" + w.ship_spec["life_icon"]) or A.sprite("Interface/Extra Life Icon")
        lx = 280
        if life:
            for i in range(min(w.lives, 5)):
                life.blit_topleft(v, lx + i * 21, 30)
            if w.lives > 5:
                text(v, self.f_small, f"x{w.lives}", lx + 5 * 21 + 2, 31, C_TEXT)
        # objetivo
        cxm = SCREEN_W / 2 + 70
        if lv.kind == "ezt":
            fr = A.sprite("Interface/EZT Counter Frame")
            ic = A.sprite("Interface/EZT Counter Icon")
            if fr:
                fr.blit_topleft(v, cxm, 26)
            if ic:
                v.blit_frame(ic.frame_anim(t), cxm + 11, 36)
            text(v, self.f, f"{w.ezt_collected}/{lv.num_ezt}", cxm + 42, 27, C_GOLD)
        elif lv.kind == "kill":
            ic = A.sprite("Interface/BadguyCounter")
            if ic:
                ic.blit_topleft(v, cxm + 4, 31)
            text(v, self.f, f"{len(w.enemies)}", cxm + 22, 27, C_WARN)
        elif lv.kind == "sandbox":
            text(v, self.f_small, "ZONA DE PRUEBAS", cxm, 30, C_GOLD)
        elif lv.kind == "endless":
            self.hud_endless(w, t, cxm)
        else:
            text(v, self.f_small, "BONUS", cxm, 30, C_GOLD)
        # puntuación (el marcador "rueda" hasta el valor real) y tiempo, sobre una placa de cristal
        self.score_shown += (w.score - self.score_shown) * min(1.0, dt * 7)
        if abs(w.score - self.score_shown) < 1:
            self.score_shown = float(w.score)
        rolling = self.score_shown != w.score
        stxt = f"{int(self.score_shown):,}".replace(",", ".")
        extra = []
        if lv.bonus_seconds:
            extra.append(f"Bonus {w.bonus_left}")
        if lv.time_out:
            extra.append(f"Tiempo {max(0, int(lv.time_out - w.t))}")
        sw = self.f_score.size(stxt)[0] + self.f_tiny.size(T("PUNTOS"))[0] + 30
        if extra:
            sw = max(sw, self.f_small.size(T("   ".join(extra)))[0] + 20)
        ph = int(32 * self.hud_k) + (int(20 * self.hud_k) if extra else 0) + 6
        v.glass((SCREEN_W - 8 - sw, 21, sw, ph), alpha=120, radius=8, border=(60, 100, 160), blur=False)
        r = text(v, self.f_score, stxt, SCREEN_W - 14, 23, C_GOLD if rolling else C_TEXT, "topright")
        text(v, self.f_tiny, "PUNTOS", r.left - 6, r.top + 6, C_DIM, "topright")
        if extra:
            text(v, self.f_small, "   ".join(extra), SCREEN_W - 14, 25 + int(28 * self.hud_k), C_DIM, "topright")
        if not w.sandbox and not w.endless:
            name = f"{lv.number}. {lv.name}"
            nw = self.f_small.size(T(name))[0] + 20
            v.glass((6, SCREEN_H - 26, nw, 22), alpha=110, radius=6, border=None, blur=False)
            text(v, self.f_small, name, 16, SCREEN_H - 23, C_DIM)
        # cuenta atrás de los últimos segundos del bonus
        if lv.bonus_seconds and w.state == "playing" and 0 < lv.bonus_seconds - w.t <= 3:
            n = int(math.ceil(lv.bonus_seconds - w.t))
            sp = A.sprite(f"Interface/BonusCountDown{n}")
            if sp:
                f = (lv.bonus_seconds - w.t) % 1
                img = pygame.transform.rotozoom(v.scaled(sp.frames[0][0]), 0, 0.25 + 0.2 * f)
                img.set_alpha(int(80 + 120 * f))
                v.blit_native(img, SCREEN_W / 2, SCREEN_H / 2 - 120)
        self._draw_notes()
        self.radar(w)

    def _rail_slot(self, w, x, y):
        """Casilla extra del selector para el cañón de riel (arma nueva; tecla 0)."""
        A, v = self.A, self.v
        sel = w.weapon == "railgun"
        v.glass((x, y, 28, 27), alpha=150, radius=5, border=(120, 200, 255) if sel else (60, 90, 130), blur=False)
        if "railgun" in w.guns:
            ic = A.sprite("Interface/Railgun Select Icon")
            if ic:
                v.blit_frame(ic.frames[0], x + 14, y + 13)
            if sel:
                v.glow(SHOT_COLORS["Rail Shot"], 22, x + 14, y + 13, 0.5)
        text(v, self.f_tiny, "0", x + 25, y + 15, C_DIM, "topright")

    def _power_bars(self, w, t, x, y):
        """Mejoras activas: icono y barra con el tiempo que les queda."""
        A, v = self.A, self.v
        for k in ("afterburner", "reflector", "magnet"):
            left = w.power[k]
            if left <= 0:
                continue
            col = POWER_COLORS[k]
            total = POWERUPS[k]["time"]
            v.glass((x, y, 150, 24), alpha=120, radius=6, border=None, blur=False)
            ic = A.sprite("Goodies/" + GOODY_SPRITES[k] + " Icon")
            if ic:
                v.image(ic.frames[0][0], x + 12, y + 12, 0.5,
                        alpha=255 if left > 2 or int(t * 8) % 2 == 0 else 110)
            v.rect((30, 36, 50), (x + 26, y + 9, 84, 6))
            v.rect(col, (x + 26, y + 9, 84 * min(1.0, left / total), 6))
            text(v, self.f_tiny, f"{int(math.ceil(left))} s", x + 144, y + 5, col, "topright")
            y += 27

    def hud_endless(self, w, t, cx):
        """Oleada, enemigos que quedan, barra de la nave nodriza y marcador de los jugadores."""
        v = self.v
        if w.wave_state == "pause":
            label = f"Oleada {w.wave + 1} · {int(math.ceil(w.wave_timer))}" if w.wave else \
                f"Preparados... {int(math.ceil(w.wave_timer))}"
            text(v, self.f, label, cx, 27, C_ACCENT)
        else:
            left = w.wave_to_spawn + len(w.enemies)
            r = text(v, self.f, f"OLEADA {w.wave}", cx, 27, C_GOLD)
            ic = self.A.sprite("Interface/BadguyCounter")
            if ic:
                ic.blit_topleft(v, r.right + 12, 31)
            text(v, self.f, str(left), r.right + 30, 27, C_WARN)
        bosses = [e for e in w.enemies if ENEMIES[e.data["type"]].get("boss") and e.data.get("warp", 0) <= 0]
        for i, b in enumerate(bosses[:2]):
            ratio = max(0.0, min(1.0, b.hp / max(0.01, b.data.get("maxhp", 1))))
            bw, bx, by = 300, SCREEN_W / 2 - 150, 70 + i * 26
            text(v, self.f_tiny, "NAVE NODRIZA", SCREEN_W / 2, by - 12, C_WARN, "midtop")
            v.alpha_rect((20, 0, 10, 170), (bx - 2, by + 2, bw + 4, 10), radius=4)
            v.rect((200 + int(55 * math.sin(t * 6)), 40, 90), (bx, by + 4, max(2, bw * ratio), 6), radius=3)
        if len(w.pilots) > 1:
            y = 24 + int(64 * self.hud_k)
            for p in sorted(w.pilots, key=lambda q: -q.score):
                col = PLAYER_COLORS[p.pid % 4] if not p.out else C_DIM
                state = "  ✝" if p.out else ("" if p.respawn <= 0 else "  …")
                text(v, self.f_small, f"{p.name}{state}", SCREEN_W - 170, y, col)
                text(v, self.f_small, f"{p.score:,}".replace(",", "."), SCREEN_W - 14, y, col, "topright")
                y += 18
        if w.me.out and w.state == "playing":
            text(v, self.f_big, "Sin vidas: vuelves en la siguiente oleada", SCREEN_W / 2, SCREEN_H / 2 - 60,
                 C_WARN, "center")

    def _stretch(self, surf, x, y, width, clip=None):
        """Imagen estirada a lo ancho (barra de escudo), guardada en caché por tamaño."""
        v = self.v
        key = ("stretch", id(surf), v.kq, round(width))
        img = self._cache.get(key)
        if img is None:
            size = (max(1, round(width * v.k)), max(1, round(surf.get_height() * v.k)))
            img = pygame.transform.smoothscale(surf, size)
            self._cache[key] = img
        px, py = v.px(x, y)
        if clip is None:
            v.target.blit(img, (px, py))
        else:
            v.target.blit(img, (px, py), pygame.Rect(0, 0, max(0, round(clip * v.k)), img.get_height()))

    def _draw_notes(self):
        """Avisos centrados ("Láser cuádruple", "Portal abierto") que se desvanecen."""
        dt = self._dt
        y = 78
        keep = []
        for n in self.notes:
            n[1] += dt
            txt, age, col = n
            if age > 2.4:
                continue
            keep.append(n)
            a = min(1.0, age * 6) * min(1.0, (2.4 - age) * 2)
            self.v.text(self.f_big, T(txt), SCREEN_W / 2, y - (1 - min(1, age * 6)) * 12, col, "midtop",
                        True, alpha=255 * a)
            y += 36
        self.notes = keep

    def radar(self, w: World):
        A, v = self.A, self.v
        border = A.sprite("Interface/RadarBorder")
        bw, bh = (166, 120)
        bx, by = SCREEN_W - bw - 6, SCREEN_H - bh - 6
        ix, iy, iw, ih = bx + 27, by + 8, 120, 100      # interior medido sobre la imagen original
        v.alpha_rect((10, 30, 70, 150), (ix, iy, iw, ih))
        s = w.ship

        def dot(o, col, size=2):
            dx = wrap_delta(o.x - s.x, WORLD_W) / WORLD_W * iw + iw / 2
            dy = wrap_delta(o.y - s.y, WORLD_H) / WORLD_H * ih + ih / 2
            v.fill(col, (ix + dx - size / 2, iy + dy - size / 2, size, size))

        for o in w.debris:
            dot(o, (90, 90, 100))
        for o in w.goodies:
            dot(o, (90, 220, 120))
        for o in w.ezts:
            dot(o, (255, 220, 60), 3)
        for o in w.enemies:
            dot(o, (255, 80, 70), 3)
        if w.gate:
            dot(w.gate, (100, 220, 255), 5)
        for p in getattr(w, "pilots", []):
            if p is not w.me and p.respawn <= 0 and not p.out:
                dot(p.ship, PLAYER_COLORS[p.pid % 4], 4)
        vw, vh = SCREEN_W / WORLD_W * iw, SCREEN_H / WORLD_H * ih
        v.rect((80, 130, 200), (ix + iw / 2 - vw / 2, iy + ih / 2 - vh / 2, vw, vh), 1)
        ov = A.sprite("Interface/RadarOverlay")
        if ov:
            v.blit_frame(ov.frames[0], ix + iw / 2, iy + ih / 2)
        if border:
            border.blit_topleft(v, bx, by)


def draw_cursor(view, assets, pos, kind="menu"):
    """Cursores originales. pos en píxeles reales; se dibujan a la escala de la vista."""
    sp = assets.sprite("Interface/MouseCursor" if kind == "menu" else "Interface/DirCursor")
    x, y = view.to_logical(pos)
    if sp:
        if kind == "menu":
            view.blit_frame(sp.frames[0], x + 2, y + 3)
        else:
            view.blit_frame(sp.frames[0], x, y)
            view.circle((255, 70, 60), (x, y), 9, 1)
    else:
        view.circle((255, 255, 255), (x, y), 5, 1)
