"""Modelador 3D mínimo para crear naves y objetos nuevos sin reutilizar gráficos.

    python tools/recursos/model3d.py [carpeta_assets]           # naves, nave nodriza, objetos y llamas
    python tools/recursos/model3d.py assets --preview prev.png  # además, una hoja de muestra

Las superficies usan las texturas del juego original como detalle (el metal de la T-77 y la
textura de piedra/metal de las ventanas del menú), para que las naves nuevas encajen con los
gráficos de 1998.

Cada nave se describe con **funciones de distancia con signo** (SDF): para cualquier punto del
espacio, la distancia a la superficie de una esfera, una caja, una cápsula... Combinándolas
(unión suave, resta, simetría) se modela la nave entera en unas decenas de líneas.

Para dibujarla se lanza un rayo por píxel desde arriba (vista cenital, como las naves del
juego) y se avanza "a saltos" del tamaño de la distancia hasta tocar la superficie
(*sphere tracing*). En el punto tocado se calcula la normal, el material, la luz (desde arriba
a la izquierda, como en los gráficos originales), un brillo especular, una sombra suave y una
oclusión ambiental. Se dibuja al doble de tamaño y se reduce (antialiasing).

Se generan las 32 direcciones (cada 11,25 grados, la 0 mirando a la derecha) en una hoja
.png con su .json, en el mismo formato que los gráficos extraídos del juego.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
from PIL import Image

# ---------------------------------------------------------------- primitivas SDF
# p: array (N, 3) de puntos en coordenadas del modelo: x hacia delante, y a la derecha, z arriba.


def length(v):
    return np.sqrt(np.sum(v * v, axis=-1))


def sphere(p, c, r):
    return length(p - np.asarray(c, float)) - r


def ellipsoid(p, c, r):
    q = (p - np.asarray(c, float)) / np.asarray(r, float)
    k0 = length(q)
    k1 = length(q / np.asarray(r, float))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def box(p, c, b, round_=0.0):
    q = np.abs(p - np.asarray(c, float)) - (np.asarray(b, float) - round_)
    return length(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=-1), 0.0) - round_


def capsule(p, a, b, ra, rb=None):
    """Cápsula de a a b; con rb, el radio cambia a lo largo (forma cónica redondeada)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rb = ra if rb is None else rb
    pa, ba = p - a, b - a
    h = np.clip(np.sum(pa * ba, -1) / np.dot(ba, ba), 0.0, 1.0)
    return length(pa - ba * h[:, None]) - (ra + (rb - ra) * h)


def cylinder_x(p, c, r, half):
    """Cilindro a lo largo del eje x (toberas de motores, cañones)."""
    q = p - np.asarray(c, float)
    d = np.stack([np.sqrt(q[:, 1] ** 2 + q[:, 2] ** 2) - r, np.abs(q[:, 0]) - half], -1)
    return np.minimum(np.max(d, -1), 0.0) + length(np.maximum(d, 0.0))


def torus(p, c, R, r):
    """Toro (anillo) en el plano xy."""
    q = p - np.asarray(c, float)
    return np.sqrt((np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2) - R) ** 2 + q[:, 2] ** 2) - r


def smin(a, b, k):
    """Unión suave: las piezas se funden con un chaflán de tamaño k."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def ssub(a, b, k=0.0):
    """Resta (a menos b), suavizada si k > 0."""
    if k <= 0:
        return np.maximum(a, -b)
    h = np.clip(0.5 - 0.5 * (a + b) / k, 0.0, 1.0)
    return a + (-b - a) * h + k * h * (1.0 - h)


def mirror_y(p):
    q = p.copy()
    q[:, 1] = np.abs(q[:, 1])
    return q


def rot_z(p, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    q = p.copy()
    q[:, 0], q[:, 1] = c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]
    return q


def rot_y(p, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    q = p.copy()
    q[:, 0], q[:, 2] = c * p[:, 0] + s * p[:, 2], -s * p[:, 0] + c * p[:, 2]
    return q


def rot_x(p, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    q = p.copy()
    q[:, 1], q[:, 2] = c * p[:, 1] - s * p[:, 2], s * p[:, 1] + c * p[:, 2]
    return q


def noise(p, scale):
    """Ruido de valor 3D barato (textura del metal)."""
    q = p / scale
    i = np.floor(q)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(o):
        n = (i + o) @ np.array([127.1, 311.7, 74.7])
        return (np.sin(n) * 43758.5453) % 1.0

    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * \
                    (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * h(np.array([dx, dy, dz], float))
    return out


# ---------------------------------------------------------------- modelos


class Model:
    """Una nave: parts() devuelve {material: distancia}; colors() pinta cada material."""
    size = 64            # lado del frame en píxeles
    height = 40.0        # altura desde la que se lanzan los rayos
    scale = 1.0          # píxeles por unidad del modelo

    def parts(self, p) -> dict:
        raise NotImplementedError

    def sdf(self, p):
        return np.min(np.stack(list(self.parts(p).values())), axis=0)

    def material(self, p):
        names = list(self.parts(p).keys())
        d = np.stack(list(self.parts(p).values()))
        return np.array(names, dtype=object)[np.argmin(d, axis=0)]

    def shade(self, name, p, n):
        """(color base, brillo especular, dureza, emisión) de un material en cada punto."""
        raise NotImplementedError


def panel_lines(p, step=7.0, width=0.10, depth=0.8, cross=True):
    """1 dentro de los paneles y algo menos en las juntas entre ellos (sin cuadrícula marcada)."""
    gx = np.abs(((p[:, 0] / step) % 1.0) - 0.5) > 0.5 - width
    g = gx
    if cross:
        gy = np.abs(((p[:, 1] / (step * 1.7) + 0.25) % 1.0) - 0.5) > 0.5 - width * 0.7
        g = gx | gy
    return np.where(g, depth, 1.0)


# ---------------------------------------------------------------- texturas originales


class OrigTexture:
    """Detalle de una imagen del juego original: su luminancia dividida por su versión
    desenfocada (paso alto). Así se copian las placas, juntas y desgaste de la superficie sin
    copiar su iluminación (que no giraría con la nave)."""

    def __init__(self, img: Image.Image, center=(0, 0), tile=False, scale=1.0):
        from PIL import ImageFilter
        rgba = np.asarray(img.convert("RGBA")).astype(float) / 255
        lum = rgba[..., :3] @ np.array([0.3, 0.55, 0.15])
        blur = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))) / 255
        hp = np.clip(lum / np.maximum(blur, 0.04), 0.35, 1.8)
        hp[rgba[..., 3] < 0.5] = 1.0
        self.hp = hp
        self.h, self.w = hp.shape
        self.cx, self.cy = center
        self.tile = tile
        self.scale = scale

    def at(self, x, y):
        u = self.cx + x * self.scale
        v = self.cy + y * self.scale
        if self.tile:
            u, v = u % self.w, v % self.h
        ui, vi = np.floor(u).astype(int), np.floor(v).astype(int)
        inside = (ui >= 0) & (vi >= 0) & (ui < self.w) & (vi < self.h)
        out = np.ones(len(u))
        out[inside] = self.hp[vi[inside], ui[inside]]
        return out


TEX: dict = {}


def load_textures(root):
    """Texturas del juego original que usan los modelos (si no están, se usa solo ruido)."""
    try:
        with open(os.path.join(root, "Player", "Ship.json")) as f:
            fr = json.load(f)["frames"][0]
        sheet = Image.open(os.path.join(root, "Player", "Ship.png"))
        TEX["t77"] = OrigTexture(sheet.crop((fr["l"], fr["t"], fr["r"], fr["b"])), (-fr["ox"], -fr["oy"]))
        TEX["metal"] = OrigTexture(Image.open(os.path.join(root, "Interface", "JWindowSkins", "Window Texture.png")),
                                   tile=True, scale=2.2)
    except OSError:
        pass


def detail(p, amount_t77=1.0, amount_metal=0.6):
    """Textura de la T-77 (vista desde arriba) y del metal del juego como multiplicador."""
    out = np.ones(len(p))
    if "t77" in TEX:
        out *= TEX["t77"].at(p[:, 0], p[:, 1]) ** amount_t77
    if "metal" in TEX:
        out *= TEX["metal"].at(p[:, 0], p[:, 1] + p[:, 2] * 0.5) ** amount_metal
    return out


class T66X(Model):
    """T66-X: evolución de la T-77 del juego.

    Conserva su planta (cuerpo redondeado con la cabina delante, dos alas en media luna que
    terminan en góndolas con los cañones a ±21 px y 12 px por delante del centro, dos motores
    detrás) y su textura: el detalle de la superficie se copia de la propia T-77 y del metal de
    las ventanas del juego. Cambian el color (carmesí), la cabina (ámbar) y las aletas.
    """
    size = 62
    height = 30.0
    nozzles = [(-23.0, -8.5), (-23.0, 8.5)]          # salida de los motores (adelante, derecha)

    def parts(self, p):
        m = mirror_y(p)
        body = ellipsoid(p, (1, 0, 3.5), (17, 9.5, 7))
        body = smin(body, ellipsoid(p, (11, 0, 2.5), (10, 6.5, 4.6)), 4)               # morro
        body = smin(body, ellipsoid(p, (-11, 0, 3.2), (9, 10.5, 5.5)), 4)              # popa
        # alas en media luna, como la T-77: salen del cuerpo hacia atrás y se curvan hacia delante
        wing = ellipsoid(rot_z(m - np.array([-3.0, 13.0, 2.4]), -28), (0, 0, 0), (9.5, 7.5, 1.9))
        wing = smin(wing, ellipsoid(rot_z(m - np.array([-9.0, 17.0, 2.2]), 30), (0, 0, 0), (8, 4.5, 1.7)), 3)
        pods = capsule(m, (-8, 21, 2.4), (9, 21, 2.6), 3.6, 3.0)                        # góndolas
        tips = capsule(m, (-6, 23, 2.2), (-15, 27, 1.8), 1.8, 0.6)                       # puntas traseras
        guns = capsule(m, (8, 21, 2.8), (18, 21, 2.8), 1.25)                            # cañones (±21, +12)
        engines = capsule(m, (-21, 8.5, 3.2), (-9, 7.5, 3.6), 4.2, 3.8)                 # motores
        nozzle = cylinder_x(m, (-21.6, 8.5, 3.2), 2.8, 0.9)
        fins = box(rot_x(m - np.array([-13.0, 5.0, 9.0]), 22), (0, 0, 0), (5.5, 0.8, 3.8), 0.6)
        canopy = ellipsoid(p, (8, 0, 7.4), (8, 4.4, 3.4))
        hull = smin(smin(body, wing, 2.0), pods, 2.0)
        return {"hull": hull, "dark": np.minimum(np.minimum(engines, fins), tips), "gun": guns,
                "glass": canopy, "nozzle": nozzle}

    def shade(self, name, p, n):
        N = len(p)
        tex = detail(p)
        grain = (0.92 + 0.16 * noise(p, 2.0)) * tex
        if name == "hull":
            base = np.tile([0.50, 0.13, 0.11], (N, 1))
            dark = (np.abs(p[:, 1]) > 17.5) & (np.abs(p[:, 1]) < 24.5)
            base = np.where(dark[:, None], [0.34, 0.11, 0.10], base)
            return base * grain[:, None], 0.5, 26, np.zeros((N, 3))
        if name == "dark":
            return np.tile([0.30, 0.25, 0.22], (N, 1)) * grain[:, None], 0.45, 24, np.zeros((N, 3))
        if name == "gun":
            return np.tile([0.20, 0.19, 0.20], (N, 1)) * tex[:, None], 0.8, 40, np.zeros((N, 3))
        if name == "glass":
            return np.tile([0.50, 0.28, 0.06], (N, 1)), 1.4, 80, np.tile([0.10, 0.05, 0.0], (N, 1))
        return np.tile([0.1, 0.2, 0.3], (N, 1)), 0.2, 10, np.tile([0.3, 0.65, 1.0], (N, 1))


class T88(Model):
    """T-88 Titán: nave pesada de la misma familia. Casco ancho y blindado gris acero con
    franjas de aviso, cabina cian como la T-77, góndolas de cañones en el mismo sitio (±21, +12)
    y cuatro motores. Lenta, pero muy resistente."""
    size = 66
    height = 32.0
    nozzles = [(-25.0, -12.0), (-26.0, -4.5), (-26.0, 4.5), (-25.0, 12.0)]

    def parts(self, p):
        m = mirror_y(p)
        body = box(p, (-2, 0, 3), (17, 11, 5.5), 4.5)
        body = smin(body, ellipsoid(p, (12, 0, 3), (10, 8, 4.5)), 4)                   # morro
        body = smin(body, ellipsoid(p, (-4, 0, 7), (13, 8, 4)), 3)                       # lomo
        armor = box(rot_z(m - np.array([-2.0, 14.0, 2.6]), -10), (0, 0, 0), (12, 6.5, 2.4), 1.6)
        pods = capsule(m, (-12, 21, 2.6), (10, 21, 2.8), 4.4, 3.8)
        guns = capsule(m, (9, 21, 3.0), (18, 21, 3.0), 1.5)
        engines = np.minimum(capsule(m, (-23, 12, 3.2), (-12, 12, 3.4), 3.6),
                             capsule(m, (-24, 4.5, 3.4), (-12, 4.5, 3.6), 3.4))
        nozzle = np.minimum(cylinder_x(m, (-24.5, 12, 3.2), 2.6, 0.8), cylinder_x(m, (-25.5, 4.5, 3.4), 2.4, 0.8))
        canopy = ellipsoid(p, (9, 0, 7.6), (7, 4.6, 3.0))
        hull = smin(smin(body, armor, 2.2), pods, 2.2)
        return {"hull": hull, "dark": engines, "gun": guns, "glass": canopy, "nozzle": nozzle}

    def shade(self, name, p, n):
        N = len(p)
        tex = detail(p, 0.45, 0.85)
        grain = (0.92 + 0.16 * noise(p, 2.2)) * tex
        if name == "hull":
            base = np.tile([0.33, 0.35, 0.39], (N, 1))
            # franjas amarillas y negras de aviso en las góndolas
            pod = np.abs(np.abs(p[:, 1]) - 21) < 4.6
            stripe = pod & (((p[:, 0] + p[:, 1] * 0.4 + 40) % 5.0) < 2.5) & (p[:, 0] < -2)
            base = np.where(stripe[:, None], [0.66, 0.52, 0.12], base)
            base = np.where((pod & ~stripe & (p[:, 0] < -2))[:, None], [0.12, 0.12, 0.13], base)
            return base * grain[:, None], 0.55, 30, np.zeros((N, 3))
        if name == "dark":
            return np.tile([0.22, 0.22, 0.24], (N, 1)) * grain[:, None], 0.5, 26, np.zeros((N, 3))
        if name == "gun":
            return np.tile([0.18, 0.18, 0.20], (N, 1)) * tex[:, None], 0.8, 40, np.zeros((N, 3))
        if name == "glass":
            return np.tile([0.03, 0.30, 0.40], (N, 1)), 1.4, 80, np.tile([0.0, 0.06, 0.09], (N, 1))
        return np.tile([0.2, 0.1, 0.05], (N, 1)), 0.2, 10, np.tile([1.0, 0.6, 0.25], (N, 1))


class Mothership(Model):
    """Nave nodriza de los Clagnor: casco ancho y blindado con mandíbulas delanteras, puente
    elevado con ventanas, hangares laterales encendidos, torretas, púas y tres motores."""
    size = 210
    height = 60.0
    scale = 0.95

    def parts(self, p):
        m = mirror_y(p)
        hull = ellipsoid(p, (0, 0, 0), (74, 56, 16))
        hull = smin(hull, box(p, (-50, 0, 2), (24, 40, 13), 10), 12)                # bloque de motores
        deck = ellipsoid(p, (-6, 0, 11), (48, 30, 12))                              # cubierta superior
        hull = smin(hull, deck, 8)
        # placas del blindaje: ranuras transversales sobre la cubierta
        ribs = box(np.stack([((p[:, 0] + 200) % 12.0) - 6.0, p[:, 1], p[:, 2] - 20], -1), (0, 0, 0),
                   (0.8, 40, 5))
        hull = ssub(hull, np.maximum(ribs, ellipsoid(p, (-6, 0, 11), (50, 26, 20))), 0.8)
        bay = box(m, (8, 54, 0), (20, 10, 6), 2)                                     # hangares
        hull = ssub(hull, bay, 2)
        # placas de blindaje en el borde (12 alrededor del casco)
        ang = np.degrees(np.arctan2(p[:, 1] / 56, p[:, 0] / 74))
        sector = (np.round(ang / 30) * 30)
        a = np.radians(sector)
        loc_x = p[:, 0] - np.cos(a) * 66
        loc_y = p[:, 1] - np.sin(a) * 50
        plates = box(np.stack([loc_x, loc_y, p[:, 2] - 4], -1), (0, 0, 0), (9, 9, 6), 3)
        hull = smin(hull, plates, 3)
        bay_glow = box(m, (8, 49, -2.5), (17, 4, 2.5), 1)
        bridge = box(p, (-26, 0, 25), (13, 9, 6), 4)
        bridge = smin(bridge, ellipsoid(p, (-17, 0, 27), (9, 7, 5)), 3)
        mandible = capsule(m, (44, 28, 2), (78, 30, 0), 12, 7)
        mandible = smin(mandible, capsule(m, (78, 30, 0), (98, 14, -1), 7, 2.2), 4)
        mandible = smin(mandible, capsule(m, (92, 18, 0), (96, 5, 0), 2.6, 1.0), 2)    # garfio
        teeth = capsule(m, (56, 13, 0), (80, 9, -1), 3.5, 1.0)
        spikes = np.minimum(capsule(m, (-32, 46, 4), (-40, 74, 2), 5, 0.8),
                            capsule(m, (26, 50, 3), (22, 76, 1), 4.5, 0.8))
        turrets = np.minimum(sphere(m, (26, 28, 12), 6), sphere(m, (-44, 32, 14), 5.5))
        barrels = np.minimum(capsule(m, (26, 28, 13), (41, 28, 14), 1.5), capsule(m, (-44, 32, 15), (-29, 32, 16), 1.4))
        engines = np.minimum(cylinder_x(m, (-76, 22, 3), 10, 6), cylinder_x(p, (-77, 0, 4), 12, 6))
        nozzles = np.minimum(cylinder_x(m, (-82.5, 22, 3), 7.5, 0.8), cylinder_x(p, (-83.5, 0, 4), 9.5, 0.8))
        eye = ellipsoid(p, (68, 0, 3), (9, 7, 5))
        return {"hull": hull, "armor": np.minimum(np.minimum(mandible, spikes), bridge), "teeth": teeth,
                "metal": np.minimum(np.minimum(turrets, barrels), engines), "bay": bay_glow, "nozzle": nozzles,
                "eye": eye}

    def shade(self, name, p, n):
        N = len(p)
        pl = panel_lines(p, 12.0, 0.05, 0.8, cross=False)
        grain = 0.82 + 0.36 * noise(p, 5.0)
        none = np.zeros((N, 3))
        if name == "hull":
            base = np.tile([0.27, 0.21, 0.33], (N, 1))
            edge = np.abs(p[:, 1]) > 42                                           # bordes más oscuros
            base = np.where(edge[:, None], [0.22, 0.16, 0.26], base)
            win = (np.abs(((p[:, 0] + 200) % 6.0) - 3.0) < 0.9) & (np.abs(np.abs(p[:, 1]) - 34) < 1.3) & \
                  (p[:, 0] > -36) & (p[:, 0] < 36) & (p[:, 2] > 4)
            em = np.where(win[:, None], [1.0, 0.18, 0.12], [0, 0, 0])
            return base * (pl * grain)[:, None], 0.45, 22, em
        if name == "armor":
            win = (np.abs(p[:, 2] - 26) < 1.6) & (np.abs(((p[:, 1] + 50) % 4.0) - 2.0) < 1.0) & (p[:, 0] > -20)
            em = np.where(win[:, None], [1.0, 0.35, 0.2], [0, 0, 0])
            return np.tile([0.44, 0.31, 0.42], (N, 1)) * grain[:, None], 0.6, 30, em
        if name == "teeth":
            return np.tile([0.85, 0.78, 0.66], (N, 1)) * grain[:, None], 0.5, 20, none
        if name == "metal":
            return np.tile([0.20, 0.19, 0.22], (N, 1)) * grain[:, None], 0.7, 36, none
        if name == "bay":
            return np.tile([0.2, 0.05, 0.05], (N, 1)), 0.1, 8, np.tile([1.0, 0.25, 0.08], (N, 1))
        if name == "nozzle":
            return np.tile([0.2, 0.1, 0.05], (N, 1)), 0.1, 8, np.tile([1.0, 0.55, 0.2], (N, 1))
        return np.tile([0.3, 0.0, 0.0], (N, 1)), 1.5, 80, np.tile([1.0, 0.1, 0.15], (N, 1))


# ---------------------------------------------------------------- objetos que se recogen
# Como los del juego original, son pequeños objetos 3D que giran sobre sí mismos (32 frames).


class Goody(Model):
    size = 32
    height = 20.0
    tilt = 32                           # inclinación para que al girar se vean sus lados

    def parts(self, p):
        return self.shape(rot_y(p, self.tilt))

    def shade(self, name, p, n):
        N = len(p)
        tex = detail(p, 0.0, 0.7) * (0.92 + 0.16 * noise(p, 1.5))
        col, spec, hard, em = self.MATS[name]
        return np.tile(col, (N, 1)) * tex[:, None], spec, hard, np.tile(em, (N, 1))


class RailgunGoody(Goody):
    """Cañón de riel: dos raíles paralelos con bobinas azules encendidas."""
    MATS = {"steel": ([0.30, 0.31, 0.34], 0.8, 40, [0, 0, 0]), "coil": ([0.1, 0.2, 0.4], 0.5, 30, [0.25, 0.6, 1.0]),
            "grip": ([0.16, 0.15, 0.15], 0.3, 12, [0, 0, 0])}

    def shape(self, p):
        m = mirror_y(p)
        rails = box(m, (2, 3.2, 0), (12, 1.2, 1.6), 0.6)
        coils = np.min(np.stack([torus(rot_y(p - np.array([x, 0.0, 0.0]), 90), (0, 0, 0), 3.4, 0.9)
                                 for x in (-4, 1, 6)]), 0)
        grip = box(p, (-11, 0, -1), (4.5, 3.6, 2.6), 1.2)
        return {"steel": rails, "coil": coils, "grip": grip}


class NovaGoody(Goody):
    """Bomba nova: esfera blindada con anillos y un núcleo naranja que asoma por las ranuras."""
    MATS = {"shell": ([0.32, 0.30, 0.30], 0.7, 36, [0, 0, 0]), "core": ([0.4, 0.2, 0.05], 0.2, 8, [1.0, 0.55, 0.12]),
            "ring": ([0.55, 0.45, 0.20], 0.9, 50, [0, 0, 0])}

    def shape(self, p):
        slits = np.minimum(box(p, (0, 0, 0), (12, 1.1, 12)), box(p, (0, 0, 0), (1.1, 12, 12)))
        shell = ssub(sphere(p, (0, 0, 0), 8.0), slits, 0.4)
        core = sphere(p, (0, 0, 0), 7.2)
        ring = np.minimum(torus(p, (0, 0, 0), 8.6, 1.0), torus(rot_x(p, 90), (0, 0, 0), 8.6, 1.0))
        return {"shell": shell, "core": core, "ring": ring}


class AfterburnerGoody(Goody):
    """Turbo: tobera de motor con aletas y el interior al rojo."""
    tilt = 58
    MATS = {"body": ([0.36, 0.33, 0.30], 0.7, 34, [0, 0, 0]), "fire": ([0.4, 0.15, 0.05], 0.2, 8, [1.0, 0.5, 0.15]),
            "fin": ([0.50, 0.14, 0.10], 0.6, 30, [0, 0, 0])}

    def shape(self, p):
        q = rot_y(p, 90)                        # el eje de la tobera, en horizontal
        body = capsule(p, (-8, 0, 0), (7, 0, 0), 6.2, 4.4)
        hole = cylinder_x(p, (-9, 0, 0), 4.3, 2.4)
        body = ssub(body, hole, 0.5)
        fire = cylinder_x(p, (-7.6, 0, 0), 4.0, 0.6)
        fins = np.min(np.stack([box(rot_x(p, a) - np.array([2.0, 0, 7.0]), (0, 0, 0), (4.5, 0.6, 2.4), 0.4)
                                for a in (0, 90, 180, 270)]), 0)
        del q
        return {"body": body, "fire": fire, "fin": fins}


class ReflectorGoody(Goody):
    """Escudo reflector: placa hexagonal con borde y gema cian."""
    MATS = {"plate": ([0.30, 0.34, 0.38], 0.9, 50, [0, 0, 0]), "rim": ([0.1, 0.3, 0.35], 0.6, 30, [0.15, 0.75, 0.9]),
            "gem": ([0.1, 0.4, 0.5], 1.4, 80, [0.3, 0.9, 1.0])}

    def shape(self, p):
        hexa = np.max(np.stack([box(rot_z(p, a), (0, 0, 0), (9.5, 30, 1.6), 0.5) for a in (0, 60, 120)]), 0)
        rim = ssub(np.max(np.stack([box(rot_z(p, a), (0, 0, 0.3), (10.5, 30, 1.2), 0.4) for a in (0, 60, 120)]), 0),
                   np.max(np.stack([box(rot_z(p, a), (0, 0, 0), (9.0, 30, 3), 0) for a in (0, 60, 120)]), 0))
        gem = ellipsoid(p, (0, 0, 1.4), (3.4, 3.4, 2.0))
        return {"plate": hexa, "rim": rim, "gem": gem}


class MagnetGoody(Goody):
    """Imán: herradura roja con las puntas de metal."""
    MATS = {"red": ([0.62, 0.10, 0.08], 0.7, 36, [0, 0, 0]), "tip": ([0.62, 0.64, 0.68], 1.0, 60, [0, 0, 0])}

    def shape(self, p):
        arc = torus(p - np.array([-2.0, 0, 0]), (0, 0, 0), 6.5, 2.3)
        arc = np.maximum(arc, p[:, 0] - 0.0 - 2.0 + 2.0)          # media vuelta (la parte de atrás)
        m = mirror_y(p)
        legs = capsule(m, (-2, 6.5, 0), (6, 6.5, 0), 2.3)
        tips = capsule(m, (6, 6.5, 0), (9.5, 6.5, 0), 2.35)
        return {"red": np.minimum(arc, legs), "tip": tips}


GOODIES = {"Railgun Goody": RailgunGoody, "Nova Bomb": NovaGoody, "Afterburner": AfterburnerGoody,
           "Reflector": ReflectorGoody, "Magnet": MagnetGoody}


# ---------------------------------------------------------------- render

LIGHT = np.array([-0.55, -0.50, 0.67])      # desde arriba a la izquierda (pantalla: y hacia abajo)
LIGHT = LIGHT / np.linalg.norm(LIGHT)
FILL = np.array([0.6, 0.5, 0.35])
FILL = FILL / np.linalg.norm(FILL)


def normals(model, p, eps=0.15):
    e = np.eye(3) * eps
    n = np.stack([model.sdf(p + e[i]) - model.sdf(p - e[i]) for i in range(3)], -1)
    return n / np.maximum(length(n)[:, None], 1e-9)


def render(model: Model, heading_deg: float, ss: int = 3) -> Image.Image:
    """Una dirección de la nave. heading 0 = mirando a la derecha, en sentido horario."""
    size = model.size
    res = size * ss
    coords = (np.arange(res) + 0.5) / ss - size / 2                   # píxeles de pantalla
    sx, sy = np.meshgrid(coords, coords)
    sx, sy = sx.ravel() / model.scale, sy.ravel() / model.scale
    # pantalla -> modelo: deshacer el giro de la nave (pantalla con y hacia abajo = derecha de la nave)
    a = math.radians(heading_deg)
    mx = math.cos(a) * sx + math.sin(a) * sy
    my = -math.sin(a) * sx + math.cos(a) * sy
    z = np.full(mx.shape, model.height)
    alive = np.ones(mx.shape, bool)
    hit = np.zeros(mx.shape, bool)
    for _ in range(160):                                              # sphere tracing hacia abajo
        idx = np.nonzero(alive)[0]
        if len(idx) == 0:
            break
        p = np.stack([mx[idx], my[idx], z[idx]], -1)
        d = model.sdf(p)
        z[idx] -= d * 0.9
        done = d < 0.02
        hit[idx[done]] = True
        gone = z[idx] < -model.height
        alive[idx[done | gone]] = False
    rgb = np.zeros((len(mx), 3))
    idx = np.nonzero(hit)[0]
    p = np.stack([mx[idx], my[idx], z[idx]], -1)
    n = normals(model, p)
    # luces en coordenadas de pantalla -> modelo (la luz no gira con la nave)
    def to_model(v):
        return np.array([math.cos(a) * v[0] + math.sin(a) * v[1], -math.sin(a) * v[0] + math.cos(a) * v[1], v[2]])
    L, F = to_model(LIGHT), to_model(FILL)
    # sombra suave hacia la luz
    shadow = np.ones(len(p))
    t = np.full(len(p), 0.6)
    for _ in range(24):
        d = model.sdf(p + n * 0.05 + L[None, :] * t[:, None])
        shadow = np.minimum(shadow, np.clip(6.0 * d / t, 0, 1))
        t += np.clip(d, 0.3, 3.0)
    # oclusión ambiental
    ao = np.ones(len(p))
    for k in range(1, 5):
        h = 0.9 * k
        ao -= (h - model.sdf(p + n * h)) / (2 ** k) * 0.35
    ao = np.clip(ao, 0.25, 1.0)
    mats = model.material(p)
    view = np.array([0, 0, 1.0])
    for name in set(mats.tolist()):
        sel = mats == name
        base, spec_k, hard, emis = model.shade(name, p[sel], n[sel])
        nn = n[sel]
        diff = np.clip(nn @ L, 0, 1) * shadow[sel]
        fill = np.clip(nn @ F, 0, 1) * 0.22
        hvec = (L + view) / np.linalg.norm(L + view)
        spec = np.clip(nn @ hvec, 0, 1) ** hard * spec_k * shadow[sel]
        rim = (1 - np.clip(nn[:, 2], 0, 1)) ** 3 * 0.25
        light = 0.20 * ao[sel] + 1.05 * diff + fill
        col = base * light[:, None] + (spec + rim)[:, None] * np.array([1.0, 0.95, 0.9]) + emis
        rgb[idx[np.nonzero(sel)[0]]] = col
    rgb = np.clip(rgb, 0, 1) ** (1 / 1.15)                              # algo de contraste
    alpha = hit.astype(float)
    # reducir (antialiasing) con alfa premultiplicado
    rgb = (rgb * alpha[:, None]).reshape(size, ss, size, ss, 3).mean((1, 3))
    alpha = alpha.reshape(size, ss, size, ss).mean((1, 3))
    rgb = np.where(alpha[..., None] > 0, rgb / np.maximum(alpha[..., None], 1e-6), 0)
    img = np.dstack([rgb * 255, alpha * 255]).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def build_sheet(model: Model, out_png: str, out_json: str, frames: int = 32, ss: int = 3):
    imgs = [render(model, k * 360 / frames, ss) for k in range(frames)]
    w = model.size
    sheet = Image.new("RGBA", (w * frames, w), (0, 0, 0, 0))
    meta = []
    for k, im in enumerate(imgs):
        sheet.paste(im, (k * w, 0))
        meta.append({"l": k * w, "t": 0, "r": (k + 1) * w, "b": w, "ox": -w // 2, "oy": -w // 2})
    sheet.save(out_png, optimize=True)
    with open(out_json, "w") as f:
        json.dump({"fps": 15, "frames": meta}, f)
    return imgs


def life_icon(model: Model, out_png: str, out_json: str):
    """Icono de vida (18 px) a partir de la nave mirando hacia arriba."""
    big = render(model, -90, 4)
    img = big.resize((19, 19), Image.LANCZOS)
    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump({"fps": 15, "frames": [{"l": 0, "t": 0, "r": 19, "b": 19, "ox": 0, "oy": 0}]}, f)


# ---------------------------------------------------------------- llamas, disparos e iconos


def flame_sheet(model: Model, out_png: str, out_json: str, core=(1.0, 0.95, 0.8), outer=(1.0, 0.45, 0.1),
                length=10.0, radius=2.6, ss=2):
    """Llamas de los motores de una nave, en el formato de "Ship Thrust" del juego original:
    3 animaciones x 32 direcciones x 4 subframes = 384 frames. Cada llama sale exactamente de
    las toberas del modelo (model.nozzles), así que siempre está bien colocada."""
    size = model.size
    res = size * ss
    c = (np.arange(res) + 0.5) / ss - size / 2
    sx, sy = np.meshgrid(c, c)
    rng = np.random.default_rng(7)
    frames = []
    for g in range(3):
        for d in range(32):
            a = math.radians(d * 11.25)
            mx = math.cos(a) * sx + math.sin(a) * sy
            my = -math.sin(a) * sx + math.cos(a) * sy
            for sub in range(4):
                inten = np.zeros_like(mx)
                for nx, ny in model.nozzles:
                    L = length * (0.82 + 0.09 * sub + 0.06 * g) * rng.uniform(0.93, 1.07)
                    u = nx - mx                              # distancia por detrás de la tobera
                    v = np.abs(my - ny)
                    k = np.clip(u / L, 0, 1)
                    r = radius * (1 - k) ** 0.55 + 0.2
                    i = np.clip(1 - v / r, 0, 1) * (1 - k) ** 1.4 * ((u > -0.8) & (u < L))
                    inten = np.maximum(inten, i)
                inten = inten.reshape(size, ss, size, ss).mean((1, 3))
                t = np.clip(inten * 1.6, 0, 1)[..., None]
                rgb = np.array(outer) * (1 - t ** 2) + np.array(core) * t ** 2
                img = np.dstack([rgb * 255, np.clip(inten * 1.5, 0, 1) * 255]).round().astype(np.uint8)
                frames.append(Image.fromarray(img, "RGBA"))
    cols = 32
    sheet = Image.new("RGBA", (cols * size, (len(frames) // cols) * size), (0, 0, 0, 0))
    meta = []
    for i, im in enumerate(frames):
        x, y = (i % cols) * size, (i // cols) * size
        sheet.paste(im, (x, y))
        meta.append({"l": x, "t": y, "r": x + size, "b": y + size, "ox": -size // 2, "oy": -size // 2})
    sheet.save(out_png, optimize=True)
    with open(out_json, "w") as f:
        json.dump({"fps": 15, "frames": meta}, f)


def bolt_sheet(out_png, out_json, size=40, length=26.0, width=1.8, color=(0.35, 0.8, 1.0)):
    """Disparo del cañón de riel: un rayo alargado (32 direcciones)."""
    c = np.arange(size * 2) / 2 + 0.25 - size / 2
    sx, sy = np.meshgrid(c, c)
    frames = []
    for d in range(32):
        a = math.radians(d * 11.25)
        u = math.cos(a) * sx + math.sin(a) * sy
        v = -math.sin(a) * sx + math.cos(a) * sy
        along = np.clip(1 - np.abs(u) / (length / 2), 0, 1) ** 0.5
        i = np.exp(-(v / width) ** 2) * along
        halo = np.exp(-(v / (width * 3)) ** 2) * along * 0.5
        inten = np.maximum(i, halo).reshape(size, 2, size, 2).mean((1, 3))
        core = np.clip(i.reshape(size, 2, size, 2).mean((1, 3)) * 1.4, 0, 1)[..., None]
        rgb = np.array(color) * (1 - core) + np.array([1, 1, 1]) * core
        frames.append(Image.fromarray(np.dstack([rgb * 255, np.clip(inten, 0, 1) * 255]).round().astype(np.uint8),
                                      "RGBA"))
    sheet = Image.new("RGBA", (size * 32, size), (0, 0, 0, 0))
    meta = []
    for k, im in enumerate(frames):
        sheet.paste(im, (k * size, 0))
        meta.append({"l": k * size, "t": 0, "r": (k + 1) * size, "b": size, "ox": -size // 2, "oy": -size // 2})
    sheet.save(out_png, optimize=True)
    with open(out_json, "w") as f:
        json.dump({"fps": 15, "frames": meta}, f)


def framed_icon(root, img: Image.Image, out_png):
    """Icono de 38 px con el marco verde de los iconos originales (Goodies/... Icon)."""
    base = Image.open(os.path.join(root, "Goodies", "Red Laser Icon.png")).convert("RGBA")
    a = np.asarray(base).astype(int)
    frame = (a[..., 1] > a[..., 0] + 40) & (a[..., 1] > 80)            # los corchetes verdes
    bg = np.zeros_like(a)
    bg[..., :3] = (10, 14, 26)
    bg[..., 3] = np.where(a[..., 3] > 0, 255, 0)
    out = Image.fromarray(bg.astype(np.uint8), "RGBA")
    out.alpha_composite(img.resize((30, 30), Image.LANCZOS), (4, 4))
    o = np.asarray(out).copy()
    o[frame] = a[frame]
    Image.fromarray(o.astype(np.uint8), "RGBA").save(out_png)


def single(img: Image.Image, out_png, out_json, size=None):
    if size:
        img = img.resize((size, size), Image.LANCZOS)
    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump({"fps": 15, "frames": [{"l": 0, "t": 0, "r": img.width, "b": img.height,
                                          "ox": -img.width // 2, "oy": -img.height // 2}]}, f)


def main(assets="assets", preview=None, only=None):
    root = os.path.join(assets, "sprites")
    load_textures(root)
    P = lambda *a: os.path.join(root, *a)                                     # noqa: E731
    made = {}
    if only in (None, "ships"):
        for cls, name, core, outer in ((T66X, "T66X", (0.85, 0.95, 1.0), (0.25, 0.55, 1.0)),
                                       (T88, "T88", (1.0, 0.95, 0.75), (1.0, 0.45, 0.1))):
            made[name] = build_sheet(cls(), P("Player", f"{name}.png"), P("Player", f"{name}.json"))
            flame_sheet(cls(), P("Player", f"{name} Thrust.png"), P("Player", f"{name} Thrust.json"), core, outer)
            life_icon(cls(), P("Interface", f"{name} Life Icon.png"), P("Interface", f"{name} Life Icon.json"))
            print("creado", name)
    if only in (None, "goodies"):
        for name, cls in GOODIES.items():
            made[name] = build_sheet(cls(), P("Goodies", f"{name}.png"), P("Goodies", f"{name}.json"), ss=4)
            framed_icon(root, render(cls(), 20, 4), P("Goodies", f"{name} Icon.png"))
            with open(P("Goodies", f"{name} Icon.json"), "w") as f:
                json.dump({"fps": 15, "frames": [{"l": 0, "t": 0, "r": 38, "b": 38, "ox": 0, "oy": 0}]}, f)
            print("creado", name)
        single(render(RailgunGoody(), 0, 4), P("Interface", "Railgun Select Icon.png"),
               P("Interface", "Railgun Select Icon.json"), 18)
        bolt_sheet(P("Player", "Rail Shot.png"), P("Player", "Rail Shot.json"))
        print("creado Rail Shot")
    if only in (None, "mothership"):
        made["Mothership"] = build_sheet(Mothership(), P("Enemies", "Mothership.png"), P("Enemies", "Mothership.json"),
                                         ss=2)
        print("creado Enemies/Mothership")
    if preview:
        pv = Image.new("RGBA", (8 * 140, 3 * 140), (16, 18, 34, 255))
        x = 0
        for name, imgs in made.items():
            if name != "Mothership":
                pv.alpha_composite(imgs[4].resize((128, 128), Image.LANCZOS), ((x % 8) * 140, (x // 8) * 140))
                x += 1
        pv.save(preview)


if __name__ == "__main__":
    args = sys.argv[1:]
    pv = only = None
    if "--preview" in args:
        pv = args[args.index("--preview") + 1]
        args = [a for a in args if a not in ("--preview", pv)]
    if "--only" in args:                       # ships / goodies / mothership
        only = args[args.index("--only") + 1]
        args = [a for a in args if a not in ("--only", only)]
    main(*args, preview=pv, only=only)
