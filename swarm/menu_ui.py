"""Menú principal y presentación con los gráficos originales del juego.

- Fondo: el anillo de piedra del menú original (Interface/MainMenu/MenuBackground). Por su
  ventana central se ve el espacio en movimiento (la imagen de planetas del selector de nivel,
  desplazándose despacio) y, de vez en cuando, tu nave cruzándolo.
- Las 6 gemas azules del anillo (Interface/MainMenu/MenuLights) se encienden una tras otra.
- Ventana y botones del "skin" original (Interface/JWindowSkins/Swarm.JWindowSkin): la ventana
  SimpleWindow y los botones SimpleButton / Hover / Select se estiran por segmentos (las esquinas
  no se deforman), con los mismos anchos de borde que el juego original.
- Presentación: la pantalla de título original (Interface/Splash) con "PYTHON" en lugar de "GOLD".

Es una parte de la clase Game (game.py).
"""
from __future__ import annotations

import math

import pygame

from . import gfx, i18n
from .render import C_DIM, C_GOLD, C_TEXT, text
from .sim import SHIPS

UI_W, UI_H = 800, 600
PORTHOLE = (399, 300, 152)            # centro y radio de la ventana del anillo (medidos en la imagen)
SKIN = "Interface/JWindowSkins/MenuSkin/"
# anchos de borde del skin original (Swarm.JWindowSkin)
WINDOW_BORDERS = (58, 55, 75, 69)
BUTTON_BORDERS = (6, 6, 6, 6)
HOVER_BORDERS = (15, 15, 6, 6)


class MenuScreens:
    # ------------------------------------------------------------ piezas del skin original
    def skin(self, name):
        sp = self.A.sprite(SKIN + name)
        return sp.frames[0][0] if sp else None

    def window(self, rect, center_alpha=150, scale=0.7):
        """Ventana de piedra del juego original (SimpleWindow), con el centro translúcido."""
        surf = self.skin("SimpleWindow")
        if surf is None:
            self.panel(pygame.Rect(rect))
            return
        gfx.view_nine(self.screen, surf, pygame.Rect(rect), WINDOW_BORDERS, center_alpha, scale)

    def button(self, label, cx, y, selected, width=190):
        """Botón original (SimpleButton; al elegirlo, SimpleButtonHover; al pulsarlo, SimpleButtonSelect)."""
        scr = self.screen
        a = self.anim(("btn", label, cx, y), 1.0 if selected else 0.0, 12)
        pressed = getattr(self, "_pressed", None)
        is_pressed = pressed is not None and pressed[0] == label and self.t - pressed[1] < 0.22
        name = "SimpleButtonSelect" if is_pressed else ("SimpleButtonHover" if selected else "SimpleButton")
        surf = self.skin(name)
        h = 32
        w = width + 8 * a
        if a > 0.02 and self.save.settings["effects"]:
            scr.glow((70, 90, 255), 60 + 30 * a, cx, y, 0.30 * a)
        if surf is not None:
            gfx.view_nine(scr, surf, pygame.Rect(round(cx - w / 2), round(y - h / 2), round(w), h),
                          BUTTON_BORDERS if name == "SimpleButton" else HOVER_BORDERS)
        col = tuple(int(c1 + (c2 - c1) * a) for c1, c2 in zip((200, 208, 230), C_GOLD))
        text(scr, self.f_mid if selected else self.f, label, cx, y - 1, col, "center")

    def press(self, label):
        self._pressed = (label, self.t)

    # ------------------------------------------------------------ fondo animado
    def _ring_image(self):
        """MenuBackground con la ventana central transparente y los lados difuminados."""
        key = ("ring", self.ui.kq)
        img = self._ui_imgs.get(key)
        if img is None:
            sp = self.A.sprite("Interface/MainMenu/MenuBackground")
            if not sp:
                return None
            # la imagen original usa el negro como transparente: se pone sobre negro opaco
            src = pygame.Surface(sp.frames[0][0].get_size(), pygame.SRCALPHA)
            src.fill((0, 0, 0, 255))
            src.blit(sp.frames[0][0], (0, 0))
            cx, cy, r = PORTHOLE
            pygame.draw.circle(src, (0, 0, 0, 0), (cx, cy), r)
            w = src.get_width()
            for x in range(36):                        # bordes laterales que se funden con el fondo
                a = int(255 * (x / 36) ** 1.5)
                for col in (x, w - 1 - x):
                    src.fill((255, 255, 255, a), (col, 0, 1, src.get_height()), special_flags=pygame.BLEND_RGBA_MULT)
            img = gfx.upscale(src, self.ui.k)
            self._ui_imgs[key] = img
        return img

    def _space_image(self):
        key = ("space", self.ui.kq)
        img = self._ui_imgs.get(key)
        if img is None:
            sp = self.A.sprite("Interface/LevelSelectScreen/LevelSelectBackground")
            if not sp:
                return None
            img = gfx.upscale(sp.frames[0][0], self.ui.k * 1.35)
            self._ui_imgs[key] = img
        return img

    def draw_menu_backdrop(self):
        """Anillo original con el espacio en movimiento detrás de su ventana central."""
        ui, real = self.ui, self.real
        real.fill((0, 0, 0))
        self.R.background(self.t * 30, self.t * 12)          # estrellas a los lados (formato panorámico)
        cx, cy, r = PORTHOLE
        space = self._space_image()
        if space is not None:
            # se recorre la imagen de planetas despacio, en una curva suave
            pr = round(r * ui.k) + 2
            sw, sh = space.get_size()
            ox = (sw - 2 * pr) * (0.5 + 0.45 * math.sin(self.t * 0.045))
            oy = (sh - 2 * pr) * (0.5 + 0.45 * math.sin(self.t * 0.031 + 1.3))
            px, py = ui.px(cx, cy)
            real.blit(space, (px - pr, py - pr), pygame.Rect(round(ox), round(oy), 2 * pr, 2 * pr))
        self._flyby()
        ring = self._ring_image()
        if ring is not None:
            real.blit(ring, (ui.ox, ui.oy))
        self._menu_lights()

    def _flyby(self):
        """Cada 14 s tu nave cruza la ventana del anillo con el motor encendido."""
        period = 14.0
        f = (self.t % period) / period
        if f > 0.45:
            return
        k = f / 0.45
        cx, cy, r = PORTHOLE
        ship_id = self.save.settings.get("ship", "t77")
        spec = SHIPS.get(ship_id, SHIPS["t77"])
        ang = -18 + 10 * math.sin(self.t * 0.3)                # de izquierda a derecha, algo inclinada
        x = cx - r - 60 + (2 * r + 120) * k
        y = cy + 40 - 90 * k
        thr = self.A.sprite("Player/" + spec["thrust"])
        ship = self.A.sprite("Player/" + spec["sprite"])
        from .render import dir_and_residual
        d, res = dir_and_residual(ang)
        if thr and len(thr) >= 384:
            a = int(self.t * 30)
            self.ui.blit_frame_rot(thr.frames[(a // 4 % 3) * 128 + d * 4 + a % 4], x, y, res)
        if ship:
            self.ui.blit_frame_rot(ship.frames[d % len(ship)], x, y, res)

    def _menu_lights(self):
        """Las 6 gemas azules del anillo se encienden en secuencia (como en el original)."""
        sp = self.A.sprite("Interface/MainMenu/MenuLights")
        if not sp:
            return
        phase = self.t * 1.4
        for i, fr in enumerate(sp.frames):
            k = max(0.0, 1 - ((phase - i) % len(sp.frames)) / 2.2)
            if k <= 0.02:
                continue
            surf, ox, oy = fr
            self.ui.blit_frame(fr, 0, 0, alpha=255 * k)
            if self.save.settings["effects"]:
                self.ui.glow((80, 110, 255), 48, ox + surf.get_width() / 2, oy + surf.get_height() / 2, 0.55 * k)

    def _title_logo(self, y=60, scale=0.95):
        """El logo "SWARM PYTHON" sobre el "SWARM GOLD" del anillo, tapándolo con una sombra suave."""
        key = ("shade", 520, 150)
        shade = self._ui_imgs.get(key)
        if shade is None:
            shade = pygame.Surface((520, 150), pygame.SRCALPHA)
            for i in range(40, 0, -1):
                a = int(255 * min(1.0, 1.25 * (1 - i / 40) ** 0.45))
                pygame.draw.ellipse(shade, (0, 0, 0, a), (260 - 260 * i / 40, 75 - 75 * i / 40,
                                                          520 * i / 40, 150 * i / 40))
            self._ui_imgs[key] = shade
        self.screen.image(shade, UI_W / 2, y + 2)
        self.logo(y, scale)

    # ------------------------------------------------------------ pantallas
    MENU_SPLIT = 5          # opciones en la ventana izquierda; el resto, en la derecha

    def menu_columns(self):
        from .game import MENU
        return list(range(min(self.MENU_SPLIT, len(MENU)))), list(range(self.MENU_SPLIT, len(MENU)))

    def menu_side_key(self, left, right):
        """← → saltan entre las dos ventanas del menú."""
        lcol, rcol = self.menu_columns()
        if right and self.menu_i in lcol and rcol:
            self.menu_i = rcol[min(lcol.index(self.menu_i), len(rcol) - 1)]
        elif left and self.menu_i in rcol:
            self.menu_i = lcol[min(rcol.index(self.menu_i), len(lcol) - 1)]
        else:
            return False
        self.A.play("Button Switch")
        return True

    def draw_menu(self):
        """Dos ventanas de piedra a los lados del anillo; por el centro se ve el espacio."""
        from .game import MENU
        scr = self.screen
        self._title_logo()
        gap = 44
        for col, items in zip((0, 1), self.menu_columns()):
            if not items:
                continue
            h = gap * len(items) + 96
            cx = 136 if col == 0 else UI_W - 136
            win = pygame.Rect(cx - 118, 304 - h // 2, 236, h)
            self.window(win, center_alpha=170, scale=0.6)
            for j, i in enumerate(items):
                y = win.y + 60 + j * gap
                self.button(MENU[i][1], cx, y, i == self.menu_i, width=176)
                self.add_hot(pygame.Rect(cx - 88, y - 16, 176, 32), ("menu", i))
        best = self.save.highscores[0]["score"] if self.save.highscores else 0
        r = pygame.Rect(UI_W // 2 - 150, 520, 300, 22)
        scr.alpha_rect((0, 0, 0, 160), r, radius=10)
        text(scr, self.f_small, f"Récord: {best}    Nivel máximo: {self.save.max_level}",
             UI_W / 2, r.centery, C_DIM, "center")
        self.draw_update_banner()

    def draw_update_banner(self):
        """Aviso de actualización bajo el menú (solo si hay algo que contar)."""
        up = getattr(self, "updater", None)
        msg = up.banner(en=i18n.LANG == "en") if up else None
        if not msg:
            return
        r = pygame.Rect(UI_W // 2 - 250, 548, 500, 24)
        self.screen.alpha_rect((20, 40, 90, 210), r, radius=10)
        text(self.screen, self.f_small, msg, UI_W / 2, r.centery, C_GOLD, "center")
        if up.actionable:
            self.add_hot(r, ("update",))

    def update_action(self):
        """U o clic en el aviso: primero descarga y, cuando está lista, instala y cierra el juego."""
        up = self.updater
        self.A.play("Button Action")
        if up.state == "available":
            up.download()
        elif up.state == "ready" and up.install():
            self.running = False

    def draw_splash(self):
        scr = self.screen
        sp = self.A.sprite("Interface/CompanyLogo")
        if self.scene_t < 1.5 and sp:
            sp.blit_topleft(scr)
            return
        title = self.A.sprite("Interface/Splash")
        if not title:
            self.logo(UI_H / 2 - 30, 1.3)
            return
        title.blit_topleft(scr)
        # "PYTHON" en lugar de "GOLD", con los colores del logo
        scr.alpha_rect((5, 3, 5, 255), (200, 364, 400, 42), radius=18)
        lg = self.A.sprite("Logo/Swarm Python")
        if lg:
            src = lg.frames[0][0]
            key = ("python_word",)
            word = self._ui_imgs.get(key)
            if word is None:
                word = src.subsurface(pygame.Rect(0, 62, src.get_width(), src.get_height() - 62)).copy()
                self._ui_imgs[key] = word
            scr.image(word, UI_W / 2, 386, 0.62)
        a = min(1.0, (self.scene_t - 1.5) * 1.5)
        text(scr, self.f_small, "Remake del clásico de Reflexive Entertainment", UI_W / 2, 424, C_TEXT, "center")
        if a < 1:
            scr.alpha_rect((0, 0, 0, int(255 * (1 - a))), (0, 0, UI_W, UI_H))
