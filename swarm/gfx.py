"""Dibujo a resolución real.

El juego trabaja en coordenadas "lógicas" (600 de alto, como el original), pero se pinta a
los píxeles reales de la ventana o del monitor con un factor de escala k. Así el texto y la
interfaz salen nítidos a cualquier tamaño y los sprites se amplían una sola vez, con calidad,
en lugar de ampliar la imagen final entera.

View imita la parte de pygame.Surface que usa el juego (blit, fill) y añade métodos para
círculos, texto, halos de luz y sprites girados. Las ampliaciones se guardan en caché.
"""
from __future__ import annotations

import math
from collections import OrderedDict

import pygame

_SCALED: dict = {}          # (id(superficie), k) -> superficie ampliada (solo superficies persistentes)
_KEEP: dict = {}            # mantiene vivas las superficies de la caché para que su id no se reutilice
_ROT: OrderedDict = OrderedDict()   # giros finos guardados (LRU con límite de memoria)
_ROT_BYTES = [0]
ROT_BUDGET = 64 * 1024 * 1024
_SHADOW: dict = {}
_GLOW: dict = {}


def clear_caches():
    for c in (_SCALED, _KEEP, _ROT, _SHADOW, _GLOW):
        c.clear()
    _ROT_BYTES[0] = 0
    _MASKS.clear()
    _NINE.clear()


def upscale(surf: pygame.Surface, k: float) -> pygame.Surface:
    """Amplía con calidad: Scale2x (conserva bordes) y después ajuste suave al tamaño exacto."""
    w, h = surf.get_size()
    tw, th = max(1, round(w * k)), max(1, round(h * k))
    if (tw, th) == (w, h):
        return surf
    if k >= 1.4 and w > 2 and h > 2:
        try:
            big = pygame.transform.scale2x(surf)
            if k >= 2.8:
                big = pygame.transform.scale2x(big)
            return pygame.transform.smoothscale(big, (tw, th))
        except (pygame.error, ValueError):
            pass
    try:
        return pygame.transform.smoothscale(surf, (tw, th))
    except (pygame.error, ValueError):
        return pygame.transform.scale(surf, (tw, th))


class View:
    """Lienzo lógico sobre una superficie real: escala k y desplazamiento (ox, oy) en píxeles."""

    def __init__(self, target: pygame.Surface, k: float, ox: int = 0, oy: int = 0,
                 w: float = 800, h: float = 600, assets=None):
        self.target = target
        self.k = k
        self.ox, self.oy = ox, oy
        self.w, self.h = w, h            # tamaño lógico
        self.A = assets
        self.kq = round(k * 100)         # clave de caché

    # ------------------------------------------------------------ coordenadas
    def px(self, x, y):
        return int(round(self.ox + x * self.k)), int(round(self.oy + y * self.k))

    def prect(self, r):
        r = pygame.Rect(r) if not isinstance(r, pygame.Rect) else r
        x, y = self.px(r.x, r.y)
        x2, y2 = self.px(r.x + r.w, r.y + r.h)
        return pygame.Rect(x, y, max(1, x2 - x), max(1, y2 - y))

    def to_logical(self, pos):
        return (pos[0] - self.ox) / self.k, (pos[1] - self.oy) / self.k

    def get_width(self):
        return self.w

    def get_height(self):
        return self.h

    def get_size(self):
        return self.w, self.h

    # ------------------------------------------------------------ superficies
    def scaled(self, surf: pygame.Surface, cache=True) -> pygame.Surface:
        if not cache:
            return upscale(surf, self.k)
        key = (id(surf), self.kq)
        s = _SCALED.get(key)
        if s is None:
            s = upscale(surf, self.k)
            _SCALED[key] = s
            _KEEP[id(surf)] = surf
        return s

    def blit(self, surf, pos, area=None, special_flags=0, cache=False):
        """Como Surface.blit, pero `surf` y `pos` están en tamaño lógico."""
        if isinstance(pos, pygame.Rect):
            pos = pos.topleft
        img = self.scaled(surf, cache)
        x, y = self.px(*pos)
        if area is not None:
            a = pygame.Rect(area)
            area = pygame.Rect(round(a.x * self.k), round(a.y * self.k), round(a.w * self.k), round(a.h * self.k))
        return self.target.blit(img, (x, y), area, special_flags)

    def blit_frame(self, frame, x, y, alpha=None):
        """Frame de sprite (superficie, ox, oy) con su punto de anclaje en (x, y)."""
        surf, ox, oy = frame
        img = self.scaled(surf)
        if alpha is not None and alpha < 255:
            img = img.copy()
            img.set_alpha(int(alpha))
        self.target.blit(img, self.px(x + ox, y + oy))

    def blit_frame_rot(self, frame, x, y, residual):
        """Frame girado `residual` grados alrededor del centro del sprite (giro continuo entre
        las 32 direcciones originales). Los giros se redondean a medio grado y se guardan."""
        surf, ox, oy = frame
        step = round(residual * 2) / 2
        if abs(step) < 0.25:
            self.blit_frame(frame, x, y)
            return
        key = (id(surf), self.kq, step)
        img = _ROT.get(key)
        if img is None:
            img = pygame.transform.rotate(self.scaled(surf), -step)
            _ROT[key] = img
            _ROT_BYTES[0] += img.get_width() * img.get_height() * 4
            while _ROT_BYTES[0] > ROT_BUDGET and len(_ROT) > 1:
                _, old = _ROT.popitem(last=False)
                _ROT_BYTES[0] -= old.get_width() * old.get_height() * 4
        else:
            _ROT.move_to_end(key)
        # el centro de la imagen respecto al punto de anclaje, girado
        w, h = surf.get_size()
        cx, cy = ox + w / 2, oy + h / 2
        a = math.radians(step)
        rx, ry = cx * math.cos(a) - cy * math.sin(a), cx * math.sin(a) + cy * math.cos(a)
        px, py = self.px(x + rx, y + ry)
        self.target.blit(img, img.get_rect(center=(px, py)))

    def shadow_frame(self, frame, x, y, residual=0.0, dx=7, dy=9, alpha=95):
        """Sombra suave bajo un sprite: su silueta oscura, desplazada."""
        surf, ox, oy = frame
        key = (id(surf), self.kq, alpha)
        sh = _SHADOW.get(key)
        if sh is None:
            sh = self.scaled(surf).copy()
            sh.fill((0, 0, 0, alpha), special_flags=pygame.BLEND_RGBA_MULT)
            _SHADOW[key] = sh
        if abs(residual) >= 0.25:
            sh = pygame.transform.rotate(sh, -round(residual * 2) / 2)
            w, h = surf.get_size()
            cx, cy = ox + w / 2, oy + h / 2
            a = math.radians(residual)
            rx, ry = cx * math.cos(a) - cy * math.sin(a), cx * math.sin(a) + cy * math.cos(a)
            self.target.blit(sh, sh.get_rect(center=self.px(x + rx + dx, y + ry + dy)))
        else:
            self.target.blit(sh, self.px(x + ox + dx, y + oy + dy))

    def blit_center(self, surf, x, y, cache=True, alpha=None):
        img = self.scaled(surf, cache)
        if alpha is not None:
            img = img.copy()
            img.set_alpha(int(alpha))
        return self.target.blit(img, img.get_rect(center=self.px(x, y)))

    def blit_native(self, img, x, y, anchor="center"):
        """Superficie ya creada a resolución real, colocada en una posición lógica."""
        r = img.get_rect(**{anchor: self.px(x, y)})
        self.target.blit(img, r)
        return r

    # ------------------------------------------------------------ formas
    def fill(self, color, rect=None, special_flags=0):
        if rect is None:
            r = pygame.Rect(self.ox, self.oy, round(self.w * self.k), round(self.h * self.k))
        else:
            r = self.prect(rect)
        return self.target.fill(color, r, special_flags)

    def rect(self, color, rect, width=0, radius=0):
        w = max(1, round(width * self.k)) if width else 0
        pygame.draw.rect(self.target, color, self.prect(rect), w, border_radius=round(radius * self.k))

    def circle(self, color, center, r, width=0):
        w = max(1, round(width * self.k)) if width else 0
        pygame.draw.circle(self.target, color, self.px(*center), max(1, round(r * self.k)), w)

    def line(self, color, a, b, width=1):
        pygame.draw.line(self.target, color, self.px(*a), self.px(*b), max(1, round(width * self.k)))

    def alpha_rect(self, color_rgba, rect, radius=0):
        r = self.prect(rect)
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(s, color_rgba, s.get_rect(), 0, border_radius=round(radius * self.k))
        self.target.blit(s, r)

    # ------------------------------------------------------------ texto
    def font(self, font):
        """Versión a resolución real de una fuente lógica (las fuentes vienen de Assets.font)."""
        size = self.A.font_size(font) if self.A else None
        if not size:
            return font
        return self.A.font(max(6, round(size * self.k)))

    def text(self, font, txt, x, y, color, anchor="topleft", shadow=True, alpha=None):
        f = self.font(font)
        surf = f.render(txt, True, color)
        if alpha is not None:
            surf.set_alpha(int(alpha))
        px, py = self.px(x, y)
        if shadow:
            sh = f.render(txt, True, (0, 0, 0))
            if alpha is not None:
                sh.set_alpha(int(alpha * 0.8))
            off = max(1, round(1.5 * self.k))
            self.target.blit(sh, sh.get_rect(**{anchor: (px + off, py + off)}))
        r = surf.get_rect(**{anchor: (px, py)})
        self.target.blit(surf, r)
        # rectángulo devuelto en coordenadas lógicas
        return pygame.Rect(int((r.x - self.ox) / self.k), int((r.y - self.oy) / self.k),
                           int(r.w / self.k) + 1, int(r.h / self.k) + 1)

    # ------------------------------------------------------------ luz
    def glow(self, color, radius, x, y, strength=1.0):
        """Halo radial con mezcla aditiva, sin escalones (degradado continuo a resolución real)."""
        strength = round(min(1.0, strength) * 10) / 10
        if strength <= 0:
            return
        rad = max(2, int(radius * self.k) // 2 * 2)
        col = tuple(int(c * strength) for c in color)
        key = (col, rad)
        g = _GLOW.get(key)
        if g is None:
            g = pygame.Surface((rad * 2, rad * 2))
            g.fill((0, 0, 0))
            r0, g0, b0 = col
            for i in range(rad, 0, -1):
                t = 1 - i / rad
                k = t * t * (3 - 2 * t)          # curva suave
                k = k ** 1.6
                pygame.draw.circle(g, (int(r0 * k), int(g0 * k), int(b0 * k)), (rad, rad), i)
            if len(_GLOW) > 3000:
                _GLOW.clear()
            _GLOW[key] = g
        px, py = self.px(x, y)
        self.target.blit(g, (px - rad, py - rad), special_flags=pygame.BLEND_ADD)

    # ------------------------------------------------------------ interfaz moderna
    def image(self, surf, x, y, scale=1.0, anchor="center", alpha=None):
        """Imagen de interfaz ampliada `scale` veces (además de la escala de la vista), en caché."""
        key = (id(surf), self.kq, round(scale * 100))
        img = _SCALED.get(key)
        if img is None:
            img = upscale(surf, self.k * scale)
            _SCALED[key] = img
            _KEEP[id(surf)] = surf
        if alpha is not None and alpha < 255:
            img = img.copy()
            img.set_alpha(int(alpha))
        return self.blit_native(img, x, y, anchor)

    def glass(self, rect, tint=(8, 14, 34), alpha=170, radius=10, border=(70, 130, 210), blur=True):
        """Panel de "cristal": desenfoca lo que hay detrás, lo tiñe y le pone bordes redondeados."""
        r = self.prect(rect).clip(self.target.get_rect())
        if r.w < 4 or r.h < 4:
            return
        rad = max(0, round(radius * self.k))
        mask = _mask(r.size, rad)
        if blur:
            try:
                back = self.target.subsurface(r).copy()
                small = (max(1, r.w // 10), max(1, r.h // 10))
                back = pygame.transform.smoothscale(pygame.transform.smoothscale(back, small), r.size)
                back = back.convert_alpha() if pygame.display.get_surface() else back
                if back.get_flags() & pygame.SRCALPHA:
                    back.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                    self.target.blit(back, r)
            except (pygame.error, ValueError):
                pass
        key = (r.size, tuple(tint), alpha, rad, tuple(border) if border else None, self.kq)
        layer = _MASKS.get(("layer",) + key)
        if layer is not None:
            self.target.blit(layer, r)
            return
        layer = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, tuple(tint) + (alpha,), layer.get_rect(), 0, border_radius=rad)
        # brillo suave en la parte de arriba
        hl = pygame.Surface((r.w, max(1, r.h // 3)), pygame.SRCALPHA)
        for y in range(hl.get_height()):
            a = int(26 * (1 - y / hl.get_height()) ** 2)
            hl.fill((255, 255, 255, a), (0, y, r.w, 1))
        hl.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        layer.blit(hl, (0, 0))
        if border:
            pygame.draw.rect(layer, tuple(border) + (200,), layer.get_rect(), max(1, round(self.k)), border_radius=rad)
        if len(_MASKS) > 200:
            _MASKS.clear()
        _MASKS[("layer",) + key] = layer           # la capa se reutiliza mientras no cambie el tamaño
        self.target.blit(layer, r)


_MASKS: dict = {}


def _mask(size, rad):
    m = _MASKS.get((size, rad))
    if m is None:
        m = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(m, (255, 255, 255, 255), m.get_rect(), 0, border_radius=rad)
        if len(_MASKS) > 200:
            _MASKS.clear()
        _MASKS[(size, rad)] = m
    return m


_NINE: dict = {}


def nine_slice(src, size, borders):
    """Imagen de marco ampliada a `size` sin deformar las esquinas (como las ventanas del juego
    original, que usan bordes "segmentados": izquierda, derecha, arriba, abajo)."""
    w, h = size
    left, right, top, bottom = borders
    sw, sh = src.get_size()
    out = pygame.Surface((max(1, w), max(1, h)), pygame.SRCALPHA)
    # proporción del borde en pantalla: si el destino es pequeño, los bordes se reducen
    k = min(1.0, w / max(1, left + right), h / max(1, top + bottom))
    L, R, T, B = (max(1, round(v * k)) for v in (left, right, top, bottom))
    sx = [0, left, sw - right, sw]
    sy = [0, top, sh - bottom, sh]
    dx = [0, L, w - R, w]
    dy = [0, T, h - B, h]
    for i in range(3):
        for j in range(3):
            sr = pygame.Rect(sx[i], sy[j], sx[i + 1] - sx[i], sy[j + 1] - sy[j])
            dw, dh = dx[i + 1] - dx[i], dy[j + 1] - dy[j]
            if sr.w <= 0 or sr.h <= 0 or dw <= 0 or dh <= 0:
                continue
            piece = src.subsurface(sr)
            out.blit(pygame.transform.smoothscale(piece, (dw, dh)), (dx[i], dy[j]))
    return out


def _nine_cached(view, surf, rect, borders, center_alpha, scale):
    r = view.prect(rect)
    key = (id(surf), r.size, tuple(borders), center_alpha, view.kq, scale)
    img = _NINE.get(key)
    if img is None:
        # los bordes se dibujan a la escala de la vista (nítidos a cualquier resolución)
        big = upscale(surf, view.k * scale) if view.k * scale != 1 else surf
        b = [round(v * view.k * scale) for v in borders]
        img = nine_slice(big, r.size, b)
        if center_alpha is not None:
            inner = pygame.Rect(b[0], b[2], max(0, r.w - b[0] - b[1]), max(0, r.h - b[2] - b[3]))
            if inner.w > 0 and inner.h > 0:
                sub = img.subsurface(inner)
                sub.fill((255, 255, 255, center_alpha), special_flags=pygame.BLEND_RGBA_MULT)
        if len(_NINE) > 300:
            _NINE.clear()
        _NINE[key] = img
    return r, img


def view_nine(view, surf, rect, borders, center_alpha=None, scale=1.0):
    r, img = _nine_cached(view, surf, rect, borders, center_alpha, scale)
    view.target.blit(img, r)
    return r
