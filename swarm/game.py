"""Bucle principal y pantallas del juego (pygame)."""
from __future__ import annotations

import importlib
import math
import os
import time

import pygame

from .assets import Assets, Sprite
from .controls import ACTIONS, ACTION_NAMES, Controls, PAD_PAUSE
from .level import load_all, sandbox_level
from . import gfx, render
from .gfx import View
from .render import dir_and_residual
from .render import C_ACCENT, C_DIM, C_GOLD, C_TEXT, C_WARN, WorldRenderer, draw_cursor, text
from . import i18n
from .i18n import T
from .lan_ui import LanScreens
from .menu_ui import MenuScreens
from .save import SaveData
from .updater import Updater
from .sim import DIFFICULTY, ENEMIES, SHIP_ORDER, SHIPS, World, Input, ship_params

UI_W, UI_H = 800, 600       # los menús se diseñan a 800x600 y se centran en pantalla
# Música según el tipo de nivel (pistas originales)
# Camino del selector de nivel original (Resources/Interface/LevelSelectButtonPositions):
# punto inicial y luego pares (control, final) de curvas de Bézier cuadráticas.
PROGRESS_PATH = [(140.081, 112.243), ((101, 263), (167.911, 393.399)), ((267, 566), (447.933, 575.702)),
                 ((616, 579), (705.544, 458.921)), ((773, 370), (763.142, 259.819)),
                 ((748, 175), (706.276, 129.075)), ((589, -1), (425.378, 65.078)),
                 ((312, 131), (321.187, 256.676)), ((336, 332), (394.837, 365.431)),
                 ((477, 403), (526.97, 349.721)), ((575.178, 304.596), (535.297, 253.761)),
                 ((498.613, 228.626), (477.811, 264.439))]
MUSIC_BY_KIND = {"ezt": ["March", "Bond", "EztGrub", "Rock"], "kill": ["Fight", "Rock", "Bond"],
                 "bonus": ["SomeGroove", "EztGrub"], "sandbox": ["SomeGroove"]}
VIEW_SIZES = {"classic": (800, 600), "wide": (1066, 600)}
MAX_WIDE = 1422             # ancho lógico máximo en panorámico (hasta 21:9)
SIM_DT = 1 / 120            # paso fijo de la simulación (independiente de los FPS)
MAX_STEPS = 12              # evita la "espiral de la muerte" si el ordenador va muy lento
FPS = 60

# Textos originales de la ayuda (extraídos del juego y traducidos), uno por panel de "Help Panes".
HELP = [
    ("La nave de asalto T-77", "Originalmente un caza ligero antipersonal, su gran maniobrabilidad y su bodega "
     "blindada la hacen perfecta para extraer EZT en la Nebulosa."),
    ("Controles", "Las T-77 se pilotan con el ratón moviéndolo en la dirección en la que quieres volar y "
     "pulsando la barra espaciadora (actívalo en Opciones). Con teclado: flechas para girar y Mayús izquierda "
     "para propulsar."),
    ("EZT", "Endron Zymithium Trisystaline, lo que buscas. Completar un nivel suele consistir en recoger "
     "todos los EZT que encuentres."),
    ("Localizador de EZT", "El círculo azul que gira alrededor de tu nave indica dónde está el EZT o el portal de "
     "salida más cercano. Así no tienes que apartar la vista de la acción."),
    ("Localizador de enemigos", "La barra roja apunta al enemigo más cercano. Conviene saberlo tanto si vas "
     "a matar como si vas a huir."),
    ("Harvester", "Su misión es la misma que la tuya: conseguir EZT. No son muy listos y no les importas "
     "salvo que te cruces en su camino."),
    ("Seed Layer", "Disfrutan del cálido resplandor del EZT y se enfadan cuando alguien intenta llevárselo. "
     "No se mueven, pero escupen semillas a las naves despistadas."),
    ("Clag Scout", "Diseñados para acabar con cualquier resistencia, los Clag Scouts presentan algo de "
     "pelea, pero nada que unas buenas ráfagas de plasma no puedan silenciar."),
    ("EZT Guard", "El mejor amigo de un Harvester. No les gusta que nadie se acerque a su EZT y, sobre todo, "
     "no les gusta alejarse de él. Si te enfrentas a uno, acaba con él cuanto antes."),
    ("Clag Bot", "Suicidas y muy peligrosos. No tienen mucho cerebro, pero te odian. Huir parece muy buena "
     "idea cuando te enfrentas a ellos."),
    ("Defense Drone", "La primera auténtica máquina de matar de los Clagnor. Cazan a los jugadores "
     "desprevenidos y, cuando los encuentran, los matan."),
    ("Electro Drone", "Cuando los Harvesters no traían suficiente EZT, los Clagnor necesitaron algo más "
     "contundente. Acercarse demasiado a uno puede costarte mucho pelo."),
    ("Death Worm", "El arma más despiadada y eficaz que han creado los Clagnor. Inteligente, rápido y "
     "mortal: muy pocos han sobrevivido para describir a la bestia."),
]

MENU = [("play", "Jugar"), ("levels", "Elegir nivel"), ("lan", "Oleadas y LAN"), ("sandbox", "Zona de pruebas"),
        ("scores", "Récords"),
        ("help", "Ayuda"), ("options", "Opciones"), ("credits", "Créditos"), ("quit", "Salir")]

ENEMY_NAMES = {"scout": "Clag Scout", "harvester": "Harvester", "seed_layer": "Seed Layer", "ezt_guard": "EZT Guard",
               "clag_bot": "Clag Bot", "defense_drone": "Defense Drone", "electro_drone": "Electro Drone",
               "death_worm": "Death Worm"}
SANDBOX_ACTIONS = [("F1", "Traer enemigo", "spawn"), ("F2", "Cambiar enemigo", "next"),
                   ("F3", "Todas las armas", "give"), ("F4", "Maza sí/no", "mace"),
                   ("F5", "Quitar enemigos", "clear"), ("F6", "Enemigos inofensivos", "harmless")]


class Game(LanScreens, MenuScreens):
    def __init__(self, assets_dir: str, start_level: int | None = None, fullscreen: bool | None = None,
                 save_path: str | None = None):
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
        except pygame.error:
            pass
        pygame.init()
        try:
            pygame.mixer.init()
            pygame.mixer.set_num_channels(32)
        except pygame.error:
            pass
        self.save = SaveData(save_path)
        st = self.save.settings
        if fullscreen is not None:
            st["fullscreen"] = fullscreen
        self.icon_path = os.path.join(assets_dir, "icon.png")
        self.real = None
        self.R = None
        self.A = Assets(assets_dir)
        self.create_display(first=True)
        self.clock = pygame.time.Clock()
        self.fps_shown = 0.0
        self.work_ms = 0.0                   # tiempo medio de cálculo y dibujo de cada frame
        self.A.set_volumes(st["music_volume"], st["sfx_volume"], st["voice_volume"])
        i18n.set_language(st["language"])
        self.R = WorldRenderer(self.view, self.A)
        self.apply_render_settings()
        self.controls = Controls(st)
        all_levels = load_all(os.path.join(assets_dir, "Levels"))
        self.levels = [l for l in all_levels if l.number >= 1]
        self.credits_text = self._load_credits(os.path.join(assets_dir, "Credits.txt"))
        self.f_small, self.f, self.f_mid, self.f_big = (self.A.font(s) for s in (13, 16, 22, 34))
        self.t = 0.0
        self.scene = "splash"
        self.scene_t = 0.0
        self.menu_i = 0
        self.level_i = max(0, min(len(self.levels) - 1, (start_level or 1) - 1))
        self.start_sandbox_now = start_level == -1
        if start_level and start_level > 0:
            self.save.unlock(start_level)
        self.opt_i = 0
        self.ctrl_i = 0
        self.waiting_key = False
        self.help_i = 0
        self.ship_i = 0                      # nave marcada en el hangar
        self.hangar_next = None              # qué empieza al despegar: nº de nivel o "sandbox"
        self.hangar_back = "menu"
        self.world: World | None = None
        self.carry: dict = {}
        self.paused = False
        self.pause_i = 0
        self.acc = 0.0
        self.name = ""
        self.last_rank = 0
        self.after_name = "menu"
        self.running = True
        self.hot: list = []                  # zonas clicables de la pantalla actual
        self.mouse = (UI_W // 2, UI_H // 2)
        self.opt_page = "main"
        self._backdrops: dict = {}
        self._ui_imgs: dict = {}
        self._anim: dict = {}                # animación de los botones (0 = normal, 1 = elegido)
        self.opt_return = None               # "play" si se abrieron las opciones desde la pausa
        self.fade = 1.0
        self.beep_t = 0.0
        self.frame_dt = 1 / 60
        self.mouse_moved = 0.0
        self.message = ""
        self.lan_init()
        self.message_t = 0.0
        self.updater = Updater(os.path.dirname(self.save.path))      # solo actúa en el juego instalado y configurado
        self.updater.start()

    # ------------------------------------------------------------ utilidades
    @staticmethod
    def _load_credits(path):
        lines = []
        try:
            with open(path, encoding="latin1") as f:
                for raw in f:
                    raw = raw.rstrip("\r\n")
                    if raw.startswith("//"):
                        continue
                    lines.append(raw)
        except OSError:
            pass
        lines += ["", "", "", "FRAME:Swarm Python", "", "+Remake en Python", "",
                  "Proyecto de clase", "Python + pygame", "",
                  "_Extracción de recursos e ingeniería inversa",
                  "Formato Data.dat, .Sequence y .Frame", "", "_Gracias a",
                  "Reflexive Entertainment por el juego original", "", "", ""]
        return lines

    def go(self, scene):
        if scene == "options" and self.scene not in ("options", "controls"):
            self.opt_page, self.opt_i = "main", 0
        if self.scene != scene:
            self.fade = 1.0                      # transición: fundido desde negro
        self.scene = scene
        self.scene_t = 0.0
        self.waiting_key = False
        if scene != "play":
            self.A.loop(None)
        if self.opt_return == "play" and scene in ("options", "controls"):
            return                               # opciones desde la pausa: sigue la música de la partida
        if scene in ("menu", "levels", "scores", "help", "options", "controls", "hangar", "lan", "browse", "lobby",
                     "entry"):
            self.A.music("Mystery")
        elif scene == "credits":
            self.A.music("Deep")

    def apply_settings(self):
        st = self.save.settings
        self.A.set_volumes(st["music_volume"], st["sfx_volume"], st["voice_volume"])
        i18n.set_language(st["language"])
        self.apply_render_settings()
        self.save.save()

    def apply_render_settings(self):
        st = self.save.settings
        self.R.show_markers = st["show_markers"]
        self.R.effects = st["effects"]
        self.R.shake_enabled = st["screen_shake"]
        self.R.lookahead = st["camera_lookahead"]
        self.R.set_hud_scale(st["hud_size"])

    # ------------------------------------------------------------ ventana y pantalla
    @staticmethod
    def _window():
        """Objeto ventana de SDL (pygame-ce: pygame.Window; pygame: pygame._sdl2.video.Window)."""
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for get in (lambda: pygame.display.get_window(),            # pygame-ce reciente
                        lambda: pygame.Window.from_display_module(),    # pygame-ce 2.4-2.5
                        lambda: importlib.import_module("pygame._sdl2.video").Window.from_display_module()):
                try:
                    win = get()
                    if win is not None:
                        return win
                except Exception:  # noqa: BLE001
                    continue
        return None

    def remember_window(self):
        st = self.save.settings
        if st["fullscreen"]:
            return
        win = self._window()
        if win is not None:
            try:
                st["window"] = {"x": win.position[0], "y": win.position[1], "w": win.size[0], "h": win.size[1]}
            except Exception:  # noqa: BLE001
                pass

    def create_display(self, first=False):
        """Crea (o vuelve a crear) la ventana según las opciones de pantalla.

        Ya no se usa el escalado de SDL: la ventana tiene su tamaño real y todo se dibuja a esos
        píxeles con una View (gfx.py). Así el texto, la interfaz y los giros salen nítidos a
        cualquier tamaño. RESIZABLE: se puede redimensionar y maximizar. La pantalla completa es
        "de escritorio": usa la resolución actual del monitor (cambio instantáneo).
        """
        st = self.save.settings
        if not first:
            self.remember_window()
            pygame.display.quit()
            pygame.display.init()
        win = st.get("window") or {}
        prev = getattr(self, "_display_format", None)
        if not first and prev is not None and prev != st["display_format"]:
            # Cambio de formato (clásico <-> panorámico): se conserva la posición de la ventana pero
            # no su tamaño, que era el del formato anterior (si no, el panorámico se quedaba en 800x600).
            win = {k: v for k, v in win.items() if k in ("x", "y")}
        self._display_format = st["display_format"]
        if first and win and not st["fullscreen"]:
            os.environ["SDL_VIDEO_WINDOW_POS"] = f"{win['x']},{win['y']}"
        if os.path.exists(self.icon_path):
            try:
                pygame.display.set_icon(pygame.image.load(self.icon_path))
            except pygame.error:
                pass
        monitor = st["monitor"] if st["monitor"] < self.num_monitors() else 0
        if st["fullscreen"]:
            flags, size = pygame.FULLSCREEN, (0, 0)
        else:
            flags = pygame.RESIZABLE
            vw, vh = VIEW_SIZES.get(st["display_format"], VIEW_SIZES["classic"])
            size = (max(400, win.get("w", vw)), max(300, win.get("h", vh))) if win else (vw, vh)
            try:                                       # que quepa en el monitor
                dw, dh = pygame.display.get_desktop_sizes()[monitor]
                if size[0] > dw or size[1] > dh - 60:
                    k = min(dw / size[0], (dh - 60) / size[1])
                    size = (int(size[0] * k), int(size[1] * k))
            except (pygame.error, AttributeError, IndexError):
                pass
        try:
            self.real = pygame.display.set_mode(size, flags, vsync=int(st["vsync"]), display=monitor)
        except (pygame.error, TypeError):
            try:
                self.real = pygame.display.set_mode(size, flags)
            except pygame.error:
                self.real = pygame.display.set_mode((800, 600))
        os.environ.pop("SDL_VIDEO_WINDOW_POS", None)
        pygame.display.set_caption("Swarm Python")
        try:
            pygame.mouse.set_visible(False)            # se dibujan los cursores originales
        except pygame.error:
            pass
        self.layout()

    def layout(self):
        """Calcula la escala y las vistas para el tamaño actual de la ventana.

        Original 4:3: 800x600 lógicos, con bandas a los lados o arriba si no encaja.
        Panorámico: 600 de alto y el ancho que quepa (se ve más mapa a los lados).
        Los menús se diseñan a 800x600 y se centran.
        """
        self.real = pygame.display.get_surface() or self.real
        W, H = self.real.get_size()
        W, H = max(W, 80), max(H, 60)          # ventana minimizada
        wide = self.save.settings["display_format"] == "wide"
        if wide:
            k = min(H / UI_H, W / UI_W)
            lw = min(W / k, MAX_WIDE)
        else:
            k = min(W / UI_W, H / UI_H)
            lw = UI_W
        lh = UI_H
        ox, oy = int(round((W - lw * k) / 2)), int(round((H - lh * k) / 2))
        render.set_view(lw, lh)
        old = getattr(self, "view", None)
        if old is None or old.k != k:
            gfx.clear_caches()
            self._backdrops = {}
            self._ui_imgs = {}
            if self.R:
                self.R.clear_caches()
        self.view = View(self.real, k, ox, oy, lw, lh, self.A)
        self.ui = View(self.real, k, ox + int(round((lw - UI_W) / 2 * k)), oy, UI_W, UI_H, self.A)
        self.view_rect = pygame.Rect(ox, oy, int(round(lw * k)), int(round(lh * k)))
        self.screen = self.view
        if self.R:
            self.R.v = self.view
        self.mouse = (W // 2, H // 2)

    @staticmethod
    def num_monitors() -> int:
        try:
            return max(1, pygame.display.get_num_displays())
        except (pygame.error, AttributeError):
            return 1

    def toggle_fullscreen(self):
        st = self.save.settings
        if not st["fullscreen"]:
            self.remember_window()
        st["fullscreen"] = not st["fullscreen"]
        self.create_display()
        self.save.save()
        self.flash_message("Pantalla completa" if st["fullscreen"] else "Ventana  (F11 / Alt+Enter para cambiar)")

    # ------------------------------------------------------------ bucle
    def step(self) -> bool:
        """Un frame completo: eventos, lógica, sonido y dibujo. Devuelve False al salir."""
        dt = min(self.clock.tick(self.save.settings["fps_limit"]) / 1000, 0.1)
        self.frame_dt = dt
        self.t += dt
        self.scene_t += dt
        t0 = time.perf_counter()
        for ev in pygame.event.get():
            self.handle_event(ev)
        self.update(dt)
        self.A.update()
        self.draw()
        # tiempo de trabajo del frame (sin la espera del límite de FPS): ver ESTANDARES.md
        self.work_ms += ((time.perf_counter() - t0) * 1000 - self.work_ms) * 0.1
        pygame.display.flip()
        return self.running

    def close(self):
        self.lan_close()
        self.remember_window()
        self.save.save()
        pygame.quit()

    def run(self):
        while self.step():
            pass
        self.close()

    def handle_event(self, ev):
        if ev.type == pygame.QUIT:
            self.running = False
            return
        playing = self.scene == "play" and self.world and self.world.state == "playing" and not self.paused
        if playing and self.controls.on_event(ev):
            return
        if ev.type == pygame.MOUSEMOTION:
            self.mouse = ev.pos
            self.mouse_moved = self.t
            self.on_hover(ev.pos)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.mouse = ev.pos
            if not (playing and not self.hot_at(ev.pos)):
                self.on_click(ev.pos)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3 and self.scene not in ("play", "menu"):
            self.on_key(pygame.K_ESCAPE, "")           # botón derecho = volver
        elif ev.type == pygame.KEYDOWN:
            alt = ev.mod & pygame.KMOD_ALT if hasattr(ev, "mod") else 0
            if ev.key == pygame.K_F11 or (ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and alt):
                self.toggle_fullscreen()
            elif ev.key == pygame.K_F10:
                st = self.save.settings
                st["show_fps"] = not st["show_fps"]
                self.save.save()
            elif ev.key == pygame.K_F12:
                self.screenshot()
            else:
                self.on_key(ev.key, getattr(ev, "unicode", ""))
        elif ev.type == getattr(pygame, "VIDEORESIZE", -1) or ev.type == getattr(pygame, "WINDOWSIZECHANGED", -1):
            self.layout()
            self.remember_window()
        elif ev.type == getattr(pygame, "WINDOWMOVED", -1) or ev.type == getattr(pygame, "WINDOWRESIZED", -1):
            self.layout()
            self.remember_window()
        elif ev.type in (getattr(pygame, "WINDOWFOCUSLOST", -1), getattr(pygame, "WINDOWMINIMIZED", -1)):
            # pausa automática al cambiar de ventana o minimizar
            if self.scene == "play" and self.world and self.world.state == "playing" and not self.paused:
                self.set_paused(True)
        elif ev.type == getattr(pygame, "JOYDEVICEADDED", -1) or ev.type == getattr(pygame, "JOYDEVICEREMOVED", -1):
            self.controls.refresh_pads()
        elif ev.type == getattr(pygame, "JOYBUTTONDOWN", -1):
            # el mando también navega por los menús
            b = ev.button
            key = {0: pygame.K_RETURN, 1: pygame.K_ESCAPE, PAD_PAUSE: pygame.K_p}.get(b)
            if key is not None and not (self.scene == "play" and b == 0 and not self.paused):
                self.on_key(key, "")
        elif ev.type == getattr(pygame, "JOYHATMOTION", -1) and self.scene != "play":
            hx, hy = ev.value
            key = {(0, 1): pygame.K_UP, (0, -1): pygame.K_DOWN,
                   (-1, 0): pygame.K_LEFT, (1, 0): pygame.K_RIGHT}.get((hx, hy))
            if key is not None:
                self.on_key(key, "")

    def update(self, dt):
        if self.start_sandbox_now:
            self.start_sandbox_now = False
            self.start_sandbox()
        if self.scene == "splash" and self.scene_t > 3.0:
            self.go("menu")
        elif self.scene == "lobby":
            self.update_lobby()
        elif self.scene == "play" and self.world and self.mp:
            self.update_mp_play(dt)
        elif self.scene == "play" and self.world and not self.paused:
            inp = self.controls.read(self.view.px(*self.R.ship_screen(self.world)))
            self.acc += dt
            steps = 0
            events = []
            vfx = []
            while self.acc >= SIM_DT and steps < MAX_STEPS:
                self.world.update(SIM_DT, inp)
                inp = Input(inp.left, inp.right, inp.thrust, inp.fire, inp.missile, inp.mine, inp.aim)
                events += self.world.sounds
                vfx += self.world.vfx
                self.acc -= SIM_DT
                steps += 1
            if steps == MAX_STEPS:
                self.acc = 0.0
            # movimiento fluido: se dibuja entre el paso anterior y el actual
            self.R.alpha = max(0.0, min(1.0, self.acc / SIM_DT))
            self.play_sounds(events)
            if vfx:
                self.R.on_vfx(self.world, vfx)
            self.engine_and_alarm(dt)
            w = self.world
            if w.state == "won":                     # sonido al aparecer cada línea del recuento
                shown = min(5, int(w.end_timer * 2.5))
                if shown > getattr(w, "_tally_shown", 0):
                    w._tally_shown = shown
                    self.A.play("TallyTimeBonus" if shown == 4 else "Button Action", 0.7)
            if w.state != "playing" and w.end_timer > 8:
                self.after_level()
        elif self.scene == "credits" and self.scene_t > len(self.credits_text) * 0.9 + 12:
            self.go("menu")

    # ------------------------------------------------------------ sonido de la partida
    def play_sounds(self, sounds):
        """Sonidos de la simulación: uno por nombre y frame (el más cercano), en estéreo y con distancia."""
        w = self.world
        best = {}
        cx, cy = self.R.ship_screen(w)
        for name, x, y in sounds:
            if x is None:
                pan, vol, d = 0.5, 1.0, 0.0
            else:
                sx, sy = self.R.to_screen(w, x, y)
                dx, dy = sx - cx, sy - cy
                d = math.hypot(dx, dy)
                pan = 0.5 + max(-0.45, min(0.45, dx / (render.SCREEN_W * 0.9)))
                vol = 1.0 if d < 350 else max(0.12, 1 - (d - 350) / 1100)
            if name not in best or d < best[name][2]:
                best[name] = (pan, vol, d)
        for name, (pan, vol, _) in best.items():
            self.A.play(name, vol, pan)

    def engine_and_alarm(self, dt):
        """Sonido del motor en bucle mientras se propulsa y pitido de escudo bajo."""
        w = self.world
        alive = w.state == "playing" and w.respawn <= 0
        self.A.loop("Thrust" if alive and w.thrusting else None, 0.35)
        self.beep_t -= dt
        if (alive and self.save.settings["low_shield_beep"] and not w.sandbox and w.shield_ratio < 0.25
                and self.beep_t <= 0):
            self.A.beep()
            self.beep_t = 0.5 + 1.5 * w.shield_ratio * 4

    # ------------------------------------------------------------ ratón en los menús
    def add_hot(self, rect, ident):
        # en píxeles reales: así se comparan directamente con la posición del ratón
        self.hot.append((self.screen.prect(pygame.Rect(rect)), ident))

    def hot_at(self, pos):
        for rect, ident in reversed(self.hot):
            if rect.collidepoint(pos):
                return ident
        return None

    def on_hover(self, pos):
        ident = self.hot_at(pos)
        if not ident:
            return
        kind, *arg = ident
        idx = arg[0] if arg else None
        before = (self.menu_i, self.opt_i, self.ctrl_i, self.level_i, self.pause_i, self.ship_i, self.lan_i,
                  self.browse_i)
        if kind == "menu":
            self.menu_i = idx
        elif kind == "opt":
            self.opt_i = idx
        elif kind == "ctrl" and not self.waiting_key:
            self.ctrl_i = idx
        elif kind == "ship":
            self.ship_i = idx
        elif kind == "lan":
            self.lan_i = idx
        elif kind == "browse":
            self.browse_i = idx
        elif kind == "level":
            self.level_i = idx
        elif kind == "pause":
            self.pause_i = idx
        if before != (self.menu_i, self.opt_i, self.ctrl_i, self.level_i, self.pause_i, self.ship_i, self.lan_i,
                      self.browse_i):
            self.A.play("Button Switch")

    def on_click(self, pos):
        ident = self.hot_at(pos)
        if self.scene == "splash":
            self.go("menu")
            return
        if not ident:
            return
        kind, *arg = ident
        again = kind == "ship" and arg[0] == self.ship_i      # clic en la nave ya elegida: despegar
        self.on_hover(pos)
        if again:
            self.launch()
            return
        if kind in ("menu", "opt", "ctrl", "level", "continue", "launch", "lan", "browse", "lobby_start"):
            self.on_key(pygame.K_RETURN, "")
        elif kind in ("optl", "optr"):
            self.opt_i = arg[0]
            self.on_key(pygame.K_LEFT if kind == "optl" else pygame.K_RIGHT, "")
        elif kind == "help":
            self.on_key(pygame.K_LEFT if arg[0] < 0 else pygame.K_RIGHT, "")
        elif kind == "pause":
            self.pause_choice(arg[0])
        elif kind == "back":
            self.on_key(pygame.K_ESCAPE, "")
        elif kind == "update":
            self.update_action()
        elif kind == "sandbox":
            self.sandbox_action(arg[0])
        elif kind == "page":
            unlocked = min(self.save.max_level, len(self.levels))
            first = (max(0, self.level_i) // self.LEVELS_PER_PAGE + arg[0]) * self.LEVELS_PER_PAGE
            self.level_i = max(0, min(unlocked - 1, first))
            self.A.play("Button Switch")

    # ------------------------------------------------------------ teclas
    def on_key(self, key, uni):
        K = pygame
        up = key in (K.K_UP, K.K_w)
        down = key in (K.K_DOWN, K.K_s)
        left = key in (K.K_LEFT, K.K_a)
        right = key in (K.K_RIGHT, K.K_d)
        ok = key in (K.K_RETURN, K.K_KP_ENTER, K.K_SPACE)
        back = key == K.K_ESCAPE
        sc = self.scene

        if sc == "entry":
            self.entry_key(key, uni)
            return
        if sc == "splash":
            self.go("menu")
        elif sc == "lan":
            self.lan_key(up, down, left, right, ok, back)
        elif sc == "browse":
            self.browse_key(up, down, ok, back)
        elif sc == "lobby":
            self.lobby_key(left, right, ok, back)
        elif sc == "menu":
            if (left or right) and self.menu_side_key(left, right):
                pass
            elif up:
                self.menu_i = (self.menu_i - 1) % len(MENU)
                self.A.play("Button Switch")
            elif down:
                self.menu_i = (self.menu_i + 1) % len(MENU)
                self.A.play("Button Switch")
            elif key == K.K_u and self.updater.actionable:
                self.update_action()
            elif back:
                self.running = False
            elif ok:
                self.A.play("Button Action")
                self.press(MENU[self.menu_i][1])
                choice = MENU[self.menu_i][0]
                if choice == "play":
                    self.carry = {}
                    self.open_hangar(min(self.save.max_level, len(self.levels)) - 1, "menu")
                elif choice == "sandbox":
                    self.start_sandbox()
                elif choice == "quit":
                    self.running = False
                else:
                    self.go(choice)
        elif sc == "levels":
            n = len(self.levels)
            unlocked = min(self.save.max_level, n)
            # level_i = -1 es la zona de pruebas (nivel -1), antes del nivel 1
            if left:
                self.level_i = max(-1, self.level_i - 1)
            elif right:
                self.level_i = min(unlocked - 1, self.level_i + 1)
            elif up:
                self.level_i = max(-1, self.level_i - 10) if self.level_i >= 0 else -1
            elif down:
                self.level_i = min(unlocked - 1, max(0, self.level_i + 10))
            elif back:
                self.go("menu")
            elif ok:
                self.carry = {}
                self.open_hangar("sandbox" if self.level_i < 0 else self.level_i, "levels")
            if left or right or up or down:
                self.A.play("Button Switch")
        elif sc == "hangar":
            n = len(SHIP_ORDER)
            if left or up:
                self.ship_i = (self.ship_i - 1) % n
                self.A.play("Button Switch")
            elif right or down:
                self.ship_i = (self.ship_i + 1) % n
                self.A.play("Button Switch")
            elif back:
                self.go(self.hangar_back)
            elif ok:
                self.launch()
        elif sc in ("scores", "credits"):
            if back or ok:
                self.go("menu")
        elif sc == "help":
            if left:
                self.help_i = (self.help_i - 1) % len(HELP)
            elif right or ok:
                self.help_i = (self.help_i + 1) % len(HELP)
            elif back:
                self.go("menu")
        elif sc == "options":
            self.options_key(up, down, left, right, ok, back)
        elif sc == "controls":
            self.controls_key(key, up, down, ok, back)
        elif sc == "play":
            self.play_key(key, up, down, ok, back)
        elif sc == "name":
            if key == K.K_RETURN or key == K.K_KP_ENTER:
                self.last_rank = self.save.add_score(self.name, self.world.score, self.world.level.number)
                self.go("scores")
            elif key == K.K_BACKSPACE:
                self.name = self.name[:-1]
            elif back:
                self.go("menu")
            elif uni and uni.isprintable() and len(self.name) < 12:
                self.name += uni

    def play_key(self, key, up, down, ok, back):
        w = self.world
        if w.sandbox and w.state == "playing" and not self.paused:
            for k, _, action in SANDBOX_ACTIONS:
                if key == getattr(pygame, "K_" + k):
                    self.sandbox_action(action)
                    return
        if w.state != "playing":
            if (ok or back) and w.end_timer > 1.0:
                self.after_level()
            return
        if key in (pygame.K_p,) or back:
            self.set_paused(not self.paused)
            return
        if self.paused:
            if up or down:
                self.pause_i = (self.pause_i + (1 if down else -1)) % 3
            elif ok:
                self.pause_choice(self.pause_i)

    def set_paused(self, value):
        self.paused = value
        self.pause_i = 0
        if value:
            self.A.loop(None)
        if self.A.audio and self.mp not in ("host", "client"):     # en red la partida no se detiene
            try:
                pygame.mixer.music.pause() if value else pygame.mixer.music.unpause()
            except pygame.error:
                pass

    PAUSE_ITEMS = ["Continuar", "Opciones", "Abandonar partida"]

    def pause_choice(self, i):
        if i == 1 and self.mp in ("host", "client"):
            self.flash_message("En multijugador la partida sigue: las opciones, desde el menú")
            return
        if i == 1:                                   # opciones sin salir de la partida
            self.opt_return = "play"
            self.go("options")
            return
        self.set_paused(False)
        if i == 2:
            self.end_game(abandon=True)

    OPTION_PAGES = {
        "main": ["language", "difficulty", "control_scheme", "always_thrust", "music_volume", "sfx_volume",
                 "voice_volume", "low_shield_beep", "show_markers", "video", "controls", "back"],
        "video": ["fullscreen", "display_format", "hud_size", "monitor", "vsync", "fps_limit", "show_fps",
                  "effects", "screen_shake", "camera_lookahead", "back"],
    }
    DIFF_ORDER = ["kids", "normal", "hard", "insane"]
    CHOICES = {"display_format": ["classic", "wide"], "fps_limit": [60, 120, 144, 0], "effects": [2, 1, 0],
               "language": ["es", "en"], "hud_size": ["normal", "large"]}
    NEEDS_NEW_DISPLAY = {"display_format", "monitor", "vsync"}

    @property
    def OPTIONS(self):
        return self.OPTION_PAGES[self.opt_page]

    def options_key(self, up, down, left, right, ok, back):
        st = self.save.settings
        n = len(self.OPTIONS)
        self.opt_i = min(self.opt_i, n - 1)
        if up:
            self.opt_i = (self.opt_i - 1) % n
        elif down:
            self.opt_i = (self.opt_i + 1) % n
        elif back:
            self.options_back()
            return
        key = self.OPTIONS[self.opt_i]
        step = -1 if left else 1
        change = ok or left or right
        if key in ("music_volume", "sfx_volume", "voice_volume") and (left or right):
            st[key] = round(min(1.0, max(0.0, st[key] + (0.1 if right else -0.1))), 2)
            self.apply_settings()
            self.A.play("Button Switch")
        elif key == "fullscreen" and change:
            self.toggle_fullscreen()
        elif key in ("always_thrust", "show_markers", "show_fps", "screen_shake", "camera_lookahead",
                     "vsync", "low_shield_beep") and change:
            st[key] = not st[key]
            self.after_option(key)
        elif key in self.CHOICES and change:
            opts = self.CHOICES[key]
            i = opts.index(st[key]) if st[key] in opts else 0
            st[key] = opts[(i + step) % len(opts)]
            self.after_option(key)
        elif key == "monitor" and change:
            st["monitor"] = (st["monitor"] + step) % self.num_monitors()
            self.after_option(key)
        elif key == "difficulty" and change:
            i = self.DIFF_ORDER.index(st["difficulty"]) if st["difficulty"] in self.DIFF_ORDER else 1
            st["difficulty"] = self.DIFF_ORDER[(i + step) % len(self.DIFF_ORDER)]
            self.after_option(key)
        elif key == "control_scheme" and change:
            st["control_scheme"] = "keyboard" if st["control_scheme"] == "mouse" else "mouse"
            self.after_option(key)
        elif key == "video" and ok:
            self.opt_page, self.opt_i = "video", 0
        elif key == "controls" and ok:
            self.ctrl_i = 0
            self.go("controls")
        elif key == "back" and ok:
            self.options_back()

    def after_option(self, key):
        self.apply_settings()
        self.A.play("Button Switch")
        if key in self.NEEDS_NEW_DISPLAY:
            self.create_display()

    def options_back(self):
        self.apply_settings()
        if self.opt_page == "video":
            self.opt_page = "main"
            self.opt_i = self.OPTION_PAGES["main"].index("video")
        elif self.opt_return == "play":
            self.opt_return = None
            self.scene = "play"                      # vuelve a la partida, todavía en pausa
            self.fade = 0.6
        else:
            self.go("menu")

    def controls_key(self, key, up, down, ok, back):
        n = len(ACTIONS) + 2
        if self.waiting_key:
            if key != pygame.K_ESCAPE:
                self.controls.bind(ACTIONS[self.ctrl_i], key)
                self.save.save()
                self.A.play("Button Action")
            self.waiting_key = False
            return
        if up:
            self.ctrl_i = (self.ctrl_i - 1) % n
        elif down:
            self.ctrl_i = (self.ctrl_i + 1) % n
        elif back:
            self.go("options")
        elif ok:
            if self.ctrl_i < len(ACTIONS):
                self.waiting_key = True
            elif self.ctrl_i == len(ACTIONS):
                self.save.reset_keys()
                self.A.play("Button Action")
            else:
                self.go("options")

    # ------------------------------------------------------------ partida
    # ------------------------------------------------------------ hangar (elegir nave)
    def open_hangar(self, nxt, back):
        """Antes de despegar se elige la nave. nxt: nº de nivel (índice) o "sandbox"."""
        self.hangar_next, self.hangar_back = nxt, back
        cur = self.save.settings.get("ship", "t77")
        self.ship_i = SHIP_ORDER.index(cur) if cur in SHIP_ORDER else 0
        self.go("hangar")

    def launch(self):
        self.save.settings["ship"] = SHIP_ORDER[self.ship_i]
        self.save.save()
        self.A.play("Button Action")
        if self.hangar_next == "sandbox":
            self.start_sandbox()
        else:
            self.start_level(self.hangar_next or 0)

    def start_level(self, idx: int):
        self.level_i = idx
        lv = self.levels[idx]
        self.world = World(lv, carry=self.carry, options={"difficulty": self.save.settings["difficulty"],
                                                             "ship": self.save.settings["ship"]})
        self.paused = False
        self.acc = 0.0
        self.go("play")
        self.A.music(choices=MUSIC_BY_KIND.get(lv.kind))
        self.A.play("GateShipOut")
        if lv.start_vo:
            self.A.play("VO:" + lv.start_vo)

    def record_stats(self):
        w = self.world
        if not w or w.sandbox or getattr(w, "_stats_saved", False):
            return
        w._stats_saved = True
        self.save.add_stats(levels_won=int(w.state == "won"), kills=w.kills, ezt=w.ezt_collected,
                            ships_lost=w.ships_lost, play_time=w.t, best_level=w.level.number)

    def start_sandbox(self):
        """Nivel -1: zona de pruebas."""
        self.world = World(sandbox_level(), options={"difficulty": "normal", "ship": self.save.settings["ship"]})
        self.paused = False
        self.acc = 0.0
        self.go("play")
        self.A.music("SomeGroove")
        self.A.play("GateShipOut")
        self.flash_message("Zona de pruebas: recoge las mejoras o pulsa F3 para tenerlo todo")

    def sandbox_action(self, action):
        w = self.world
        if action == "spawn":
            w.sandbox_spawn()
        elif action == "next":
            w.sandbox_next_enemy()
            self.flash_message("Enemigo: " + ENEMY_NAMES[w.SANDBOX_ENEMIES[w.sandbox_enemy]])
        elif action == "give":
            w.sandbox_give_all()
            self.flash_message("Todas las armas, misiles y minas (munición infinita)")
        elif action == "mace":
            w.sandbox_toggle_mace()
        elif action == "clear":
            w.sandbox_clear()
        elif action == "harmless":
            w.harmless = not w.harmless
            self.flash_message("Enemigos inofensivos" if w.harmless else "Enemigos normales")
        for e in dict.fromkeys(w.events):
            self.A.play(e)

    def flash_message(self, msg):
        self.message, self.message_t = msg, self.t

    def screenshot(self):
        try:
            d = self.save.screenshot_dir
            os.makedirs(d, exist_ok=True)
            n = len([f for f in os.listdir(d) if f.endswith(".png")]) + 1
            path = os.path.join(d, f"Captura {n:02d}.png")
            pygame.image.save(self.real, path)
            self.flash_message("Captura guardada: " + path)
        except (OSError, pygame.error):
            self.flash_message("No se pudo guardar la captura")

    def after_level(self):
        w = self.world
        if w.endless:
            self.end_endless()
            return
        if w.sandbox:
            self.go("menu")
            return
        self.record_stats()
        if w.state == "won":
            nxt = self.level_i + 1
            self.save.unlock(nxt + 1)
            if nxt < len(self.levels):
                self.carry = {"score": w.score, "lives": w.lives}
                self.start_level(nxt)
            else:
                self.end_game(completed=True)
        else:
            self.end_game()

    def end_game(self, completed=False, abandon=False):
        w = self.world
        if w and w.endless:
            self.end_endless()
            return
        self.after_name = "credits" if completed else "menu"
        if w and w.sandbox:
            self.go("menu")
            return
        self.record_stats()
        self.save.add_stats(games=1)
        kids = DIFFICULTY.get(self.save.settings["difficulty"], {}).get("indestructible")
        if w and self.save.qualifies(w.score) and not kids:
            self.name = ""
            self.go("name")
        else:
            self.go(self.after_name if not abandon else "menu")

    # ------------------------------------------------------------ dibujo
    def draw(self):
        """Dibuja la pantalla actual a la resolución real de la ventana.

        La partida y el HUD usan la vista de juego (800x600 o panorámica); los menús y paneles,
        una vista de 800x600 centrada encima.
        """
        sc = self.scene
        self.hot = []
        real = self.real
        self.screen = self.view
        if sc == "play":
            w = self.world
            if self.view_rect.size != real.get_size():
                real.fill((0, 0, 0))
            real.set_clip(self.view_rect)
            self.R.draw(w, self.t, self.frame_dt)
            self.R.hud(w, self.t)
            real.set_clip(None)
            if w.sandbox and w.state == "playing":
                self.draw_sandbox_panel()
            if w.state != "playing" or self.paused:
                if self.paused:
                    self.view.alpha_rect((0, 0, 0, 110), (0, 0, render.SCREEN_W, render.SCREEN_H))
                self.screen = self.ui
                self.draw_tally() if w.state != "playing" else self.draw_pause()
                self.screen = self.view
        else:
            if sc == "splash" and self.scene_t < 1.5:
                real.fill((0, 0, 0))
            else:
                self.draw_backdrop(sc)
            self.screen = self.ui
            getattr(self, "draw_" + sc)()
            self.draw_footer()
            self.screen = self.view
        v = self.view
        if self.message and self.t - self.message_t < 3:
            text(v, self.f, self.message, render.SCREEN_W / 2, render.SCREEN_H - 60, C_GOLD, "center")
        if self.save.settings["show_fps"]:
            self.fps_shown += (self.clock.get_fps() - self.fps_shown) * 0.1
            text(v, self.f_small, f"{self.fps_shown:.0f} FPS · {self.work_ms:.1f} ms", 8,
                 render.SCREEN_H - 38 if sc == "play" else 6,
                 (140, 255, 140))
        if self.fade > 0:                           # transición entre pantallas
            veil = self._veil()
            veil.set_alpha(int(255 * min(1.0, self.fade) ** 1.5))
            real.blit(veil, (0, 0))
            self.fade = max(0.0, self.fade - self.frame_dt * 4)
        self.draw_mouse()

    def _veil(self):
        size = self.real.get_size()
        if getattr(self, "_veil_surf", None) is None or self._veil_surf.get_size() != size:
            self._veil_surf = pygame.Surface(size)
            self._veil_surf.fill((0, 0, 0))
        return self._veil_surf

    def draw_mouse(self):
        playing = self.scene == "play" and self.world.state == "playing" and not self.paused
        pos = pygame.mouse.get_pos()
        if playing and self.controls.mouse_mode:
            draw_cursor(self.view, self.A, pos, "flight")
        elif not playing or self.t - self.mouse_moved < 2 or self.controls.mouse_mode:
            draw_cursor(self.view, self.A, pos, "menu")

    def anim(self, key, target, speed=10.0):
        """Valor que se acerca suavemente a `target` (animación de botones y selecciones)."""
        v = self._anim.get(key, target)
        v += (target - v) * min(1.0, self.frame_dt * speed)
        self._anim[key] = v
        return v

    def draw_sandbox_panel(self):
        w = self.world
        scr = self.screen
        x, y = 8, 120
        self.panel(pygame.Rect(x, y, 200, 30 + len(SANDBOX_ACTIONS) * 26 + 40), 150)
        text(scr, self.f, "ZONA DE PRUEBAS", x + 100, y + 8, C_GOLD, "midtop")
        for i, (k, label, action) in enumerate(SANDBOX_ACTIONS):
            r = pygame.Rect(x + 6, y + 30 + i * 26, 188, 23)
            hover = scr.prect(r).collidepoint(pygame.mouse.get_pos())
            scr.rect((40, 70, 120) if hover else (20, 35, 70), r, radius=5)
            on = (action == "mace" and w.mace) or (action == "harmless" and w.harmless)
            text(scr, self.f_small, f"{k}  {label}", r.x + 6, r.y + 4, C_GOLD if on else C_TEXT, shadow=False)
            self.add_hot(r, ("sandbox", action))
        name = ENEMY_NAMES[w.SANDBOX_ENEMIES[w.sandbox_enemy]]
        text(scr, self.f_small, "Enemigo: " + name, x + 8, y + 36 + len(SANDBOX_ACTIONS) * 26, C_ACCENT)
        text(scr, self.f_small, "1-9 / rueda: armas · Esc: salir", x + 8, y + 54 + len(SANDBOX_ACTIONS) * 26, C_DIM)

    def draw_backdrop(self, sc):
        """Fondo original de los menús, escalado para cubrir toda la ventana."""
        if sc == "menu":
            self.draw_menu_backdrop()
            return
        if sc == "splash":
            self.real.fill((0, 0, 0))
            self.R.background(self.t * 20, self.t * 8)
            return
        name = {"scores": "Interface/LevelSelect", "credits": "Interface/LevelSelect"}.get(
            sc, "Interface/LevelSelectScreen/LevelSelectBackground")
        W, H = self.real.get_size()
        key = (name, W, H)
        surf = self._backdrops.get(key)
        if surf is None:
            bg = self.A.sprite(name)
            if bg:
                src = bg.frames[0][0]
                k = max(W / src.get_width(), H / src.get_height())
                surf = gfx.upscale(src, k)
            self._backdrops[key] = surf
        if surf is not None:
            self.real.blit(surf, ((W - surf.get_width()) // 2, (H - surf.get_height()) // 2))
        else:
            self.real.fill((0, 0, 0))
            self.R.background(self.t * 40, self.t * 15)

    def logo(self, y, scale=1.0):
        lg = self.A.sprite("Logo/Swarm Python")
        if lg:
            self.screen.image(lg.frames[0][0], UI_W / 2, y, scale)
        else:
            text(self.screen, self.f_big, "SWARM PYTHON", UI_W / 2, y, C_ACCENT, "center")

    def panel(self, rect, alpha=170):
        """Panel de cristal: desenfoca el fondo, con bordes redondeados (estilo moderno)."""
        self.screen.glass(pygame.Rect(rect), alpha=alpha, radius=12,
                          blur=self.save.settings["effects"] > 0)

    def level_path(self):
        """Puntos del camino curvo original del selector de nivel (LevelSelectButtonPositions).

        El archivo original define una espiral con curvas de Bézier cuadráticas en coordenadas de
        800x600; aquí se ajusta para dejar sitio al título y al panel de información.
        """
        if getattr(self, "_path", None):
            return self._path
        pts = []
        cur = PROGRESS_PATH[0]
        for (c1, end) in PROGRESS_PATH[1:]:
            for i in range(1, 25):
                t = i / 24
                x = (1 - t) ** 2 * cur[0] + 2 * (1 - t) * t * c1[0] + t * t * end[0]
                y = (1 - t) ** 2 * cur[1] + 2 * (1 - t) * t * c1[1] + t * t * end[1]
                pts.append((x, y))
            cur = end
        pts.insert(0, PROGRESS_PATH[0])
        # ajustar al hueco disponible (x 70..730, y 90..450)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        kx = 660 / (max(xs) - min(xs))
        ky = 360 / (max(ys) - min(ys))
        pts = [(70 + (x - min(xs)) * kx, 90 + (y - min(ys)) * ky) for x, y in pts]
        cum = [0.0]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            cum.append(cum[-1] + math.hypot(x2 - x1, y2 - y1))
        self._path = (pts, cum)
        return self._path

    def path_point(self, frac):
        pts, cum = self.level_path()
        target = frac * cum[-1]
        for i in range(1, len(cum)):
            if cum[i] >= target:
                k = (target - cum[i - 1]) / max(1e-6, cum[i] - cum[i - 1])
                (x1, y1), (x2, y2) = pts[i - 1], pts[i]
                return x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
        return pts[-1]

    LEVELS_PER_PAGE = 10

    def draw_levels(self):
        A, scr = self.A, self.screen
        n = len(self.levels)
        pages = (n + self.LEVELS_PER_PAGE - 1) // self.LEVELS_PER_PAGE
        page = max(0, self.level_i) // self.LEVELS_PER_PAGE
        text(scr, self.f_big, "ELIGE NIVEL", UI_W / 2, 38, C_TEXT, "center")
        icons = {"ezt": A.sprite("Interface/LevelSelectScreen/LevelTypeEZT"),
                 "kill": A.sprite("Interface/LevelSelectScreen/LevelTypeKillThemAll"),
                 "bonus": A.sprite("Interface/LevelSelectScreen/LevelTypePowerUp")}
        dot = A.sprite("Interface/LevelSelectScreen/LevelDot")
        unlocked = min(self.save.max_level, n)
        first = page * self.LEVELS_PER_PAGE
        count = min(self.LEVELS_PER_PAGE, n - first)
        # camino: puntos luminosos animados
        pts, cum = self.level_path()
        total = cum[-1]
        steps = int(total // 14)
        for j in range(steps):
            fr = j / steps
            x, y = self.path_point(fr)
            last = min(unlocked - 1, first + count - 1) - first
            reached = fr <= (last + 0.5) / max(1, count - 1) if count > 1 else True
            glow_k = 0.5 + 0.5 * math.sin(self.t * 3 - j * 0.35)
            col = (int(70 + 120 * glow_k), int(140 + 90 * glow_k), 255) if reached else (60, 70, 100)
            scr.circle(col, (x, y), 2)
        for k in range(count):
            i = first + k
            lv = self.levels[i]
            x, y = self.path_point(0.03 + 0.94 * k / max(1, count - 1))
            locked = i >= unlocked
            ic = icons[lv.kind]
            sel = self.anim(("lvl", i), 1.0 if i == self.level_i else 0.0, 14)
            if sel > 0.02:
                if self.save.settings["effects"]:
                    scr.glow((255, 200, 60), 34, x, y, 0.45 * sel)
                scr.circle((255, 212, 59), (x, y), 12 + 5 * sel, 2)
            if locked:
                if dot:
                    Sprite.blit(scr, dot.frames[0], x, y)
                scr.circle((30, 30, 45), (x, y), 6)
            elif ic:
                Sprite.blit(scr, ic.frames[0], x, y)
            text(scr, self.f_small, str(lv.number), x, y + 13, C_GOLD if i == self.level_i else
                 (C_DIM if locked else C_TEXT), "midtop")
            if not locked:
                self.add_hot(pygame.Rect(x - 18, y - 18, 36, 44), ("level", i))
        # páginas
        nxt = A.sprite("Interface/LevelSelectScreen/NextLevel")
        py = 40
        for d, px in ((-1, UI_W - 150), (1, UI_W - 50)):
            active = (page > 0) if d < 0 else (first + count < unlocked)
            if nxt:
                img = self._ui_imgs.get(("next", d))
                if img is None:
                    img = nxt.frames[0][0] if d > 0 else pygame.transform.flip(nxt.frames[0][0], True, False)
                    self._ui_imgs[("next", d)] = img
                scr.image(img, px, py, alpha=None if active else 70)
            text(scr, self.f_mid, "‹" if d < 0 else "›", px, py - 1, C_TEXT if active else C_DIM, "center",
                 shadow=False)
            if active:
                self.add_hot(pygame.Rect(px - 16, py - 16, 32, 32), ("page", d))
        text(scr, self.f, f"{page + 1} / {pages}", UI_W - 100, py, C_DIM, "center")
        # nivel -1 (zona de pruebas), siempre disponible
        sx, sy = 40, 40
        ic = icons["bonus"]
        if ic:
            Sprite.blit(scr, ic.frames[0], sx, sy)
        text(scr, self.f_small, "-1", sx, sy + 12, C_GOLD, "midtop")
        if self.level_i == -1:
            scr.circle((255, 212, 59), (sx, sy), 17, 2)
        self.add_hot(pygame.Rect(sx - 18, sy - 18, 36, 44), ("level", -1))
        # información del nivel elegido
        self.panel(pygame.Rect(150, 478, 500, 64))
        if self.level_i < 0:
            text(scr, self.f_mid, "Nivel -1: Zona de pruebas", UI_W / 2, 496, C_TEXT, "center")
            text(scr, self.f_small, "Prueba libremente todas las armas, mejoras, enemigos y la maza",
                 UI_W / 2, 523, C_ACCENT, "center")
            return
        lv = self.levels[self.level_i]
        kind = {"ezt": "Recupera los EZT", "kill": "Elimínalos a todos", "bonus": "Nivel de bonus"}[lv.kind]
        text(scr, self.f_mid, f"Nivel {lv.number}: {lv.name}", UI_W / 2, 496, C_TEXT, "center")
        extra = f" · {lv.num_ezt} EZT" if lv.num_ezt else ""
        extra += " · con maza" if lv.has_mace else ""
        text(scr, self.f_small, T(kind) + extra, UI_W / 2, 523, C_ACCENT, "center")

    def draw_scores(self):
        scr = self.screen
        text(scr, self.f_big, "RÉCORDS", UI_W / 2, 45, C_TEXT, "center")
        self.panel(pygame.Rect(140, 80, 520, 330))
        hs = self.save.highscores
        if not hs:
            text(scr, self.f, "Todavía no hay puntuaciones. ¡Juega una partida!", UI_W / 2, 230, C_DIM, "center")
        for i, e in enumerate(hs):
            col = C_GOLD if i + 1 == self.last_rank else C_TEXT
            y = 95 + i * 31
            text(scr, self.f_mid, f"{i + 1:>2}.", 170, y, col)
            text(scr, self.f_mid, e["name"], 220, y, col)
            text(scr, self.f_mid, f"{e['score']:,}".replace(",", "."), 520, y, col, "topright")
            text(scr, self.f_small, f"nivel {e['level']}  {e['date']}", 540, y + 5, C_DIM)
        # estadísticas de carrera (como "Career Totals" del original)
        st = self.save.stats
        mins = int(st.get("play_time", 0) // 60)
        self.panel(pygame.Rect(140, 420, 520, 120))
        text(scr, self.f_mid, "Estadísticas", UI_W / 2, 432, C_GOLD, "midtop")
        rows = [("Partidas", st.get("games", 0)), ("Niveles superados", st.get("levels_won", 0)),
                ("Nivel máximo", st.get("best_level", 0)), ("Enemigos eliminados", st.get("kills", 0)),
                ("EZT recuperados", st.get("ezt", 0)), ("Naves perdidas", st.get("ships_lost", 0)),
                ("Tiempo jugado", f"{mins // 60}h {mins % 60:02d}m")]
        for i, (k, v) in enumerate(rows):
            x = 160 + (i % 2) * 260
            y = 462 + (i // 2) * 19
            text(scr, self.f_small, k, x, y, C_DIM)
            text(scr, self.f_small, str(v), x + 240, y, C_TEXT, "topright")

    def draw_help(self):
        A, scr = self.A, self.screen
        text(scr, self.f_big, "AYUDA", UI_W / 2, 45, C_TEXT, "center")
        panes = A.sprite("Interface/Help Panes")
        cy = 310
        if panes and self.help_i < len(panes):
            # cada panel original trae arriba un recuadro negro (x 4..492, y 4..126) para el texto
            Sprite.blit(scr, panes.frames[self.help_i], UI_W / 2, cy)
        top = cy - 123
        title, body = (i18n.HELP_EN if i18n.LANG == "en" else HELP)[self.help_i]
        text(scr, self.f_mid, title, UI_W / 2, top + 12, C_GOLD, "midtop")
        font = A.font(14)
        words, line, y = body.split(), "", top + 44
        for wd in words:
            if font.size(line + " " + wd)[0] > 450:
                text(scr, font, line, UI_W / 2, y, C_TEXT, "midtop")
                line, y = wd, y + 19
            else:
                line = (line + " " + wd).strip()
        text(scr, font, line, UI_W / 2, y, C_TEXT, "midtop")
        text(scr, self.f, f"‹  {self.help_i + 1} / {len(HELP)}  ›", UI_W / 2, cy + 150, C_DIM, "center")
        self.add_hot(pygame.Rect(0, 60, UI_W // 2, 480), ("help", -1))
        self.add_hot(pygame.Rect(UI_W // 2, 60, UI_W // 2, 480), ("help", 1))

    def option_label(self, key):
        st = self.save.settings
        yn = lambda v: "Sí" if v else "No"
        fps = st["fps_limit"]
        return {
            "music_volume": f"Música: {int(st['music_volume'] * 100)}%",
            "sfx_volume": f"Efectos de sonido: {int(st['sfx_volume'] * 100)}%",
            "difficulty": f"Dificultad: {DIFFICULTY[st['difficulty']]['label']}",
            "control_scheme": "Control: " + ("Ratón (original)" if st["control_scheme"] == "mouse" else "Teclado"),
            "always_thrust": f"Propulsión siempre: {yn(st['always_thrust'])}",
            "show_markers": f"Indicadores de dirección: {yn(st['show_markers'])}",
            "video": "Pantalla y gráficos...",
            "controls": "Controles...",
            "fullscreen": "Modo: " + ("Pantalla completa" if st["fullscreen"] else "Ventana"),
            "display_format": "Formato: " + ("Panorámico 16:9" if st["display_format"] == "wide"
                                             else "Original 4:3 (800x600)"),
            "language": "Idioma: " + i18n.LANGUAGES[st["language"]],
            "voice_volume": f"Voces: {int(st['voice_volume'] * 100)}%",
            "low_shield_beep": f"Aviso de escudo bajo: {yn(st['low_shield_beep'])}",
            "hud_size": "Tamaño de la interfaz: " + ("Grande" if st["hud_size"] == "large" else "Normal"),
            "monitor": f"Monitor: {st['monitor'] + 1} de {self.num_monitors()}",
            "vsync": f"Sincronización vertical: {yn(st['vsync'])}",
            "fps_limit": "Límite de FPS: " + (f"{fps}" if fps else "Sin límite"),
            "show_fps": f"Mostrar FPS: {yn(st['show_fps'])}",
            "effects": "Efectos visuales: " + {2: "Altos", 1: "Bajos", 0: "Desactivados"}[st["effects"]],
            "screen_shake": f"Sacudida de cámara: {yn(st['screen_shake'])}",
            "camera_lookahead": f"Cámara con adelanto: {yn(st['camera_lookahead'])}",
            "back": "Volver",
        }[key]

    def draw_options(self):
        scr = self.screen
        title = "OPCIONES" if self.opt_page == "main" else "PANTALLA Y GRÁFICOS"
        text(scr, self.f_big, title, UI_W / 2, 50, C_TEXT, "center")
        rows = self.OPTIONS
        gap = min(39, 370 // len(rows))
        self.panel(pygame.Rect(150, 92, 500, gap * len(rows) + 26))
        hy = self.anim(("opt_y", self.opt_page), 118 + self.opt_i * gap, 18)   # barra que se desliza
        scr.alpha_rect((90, 150, 255, 45), (166, hy - gap / 2 + 3, 468, gap - 6), radius=8)
        for i, key in enumerate(rows):
            sel = i == self.opt_i
            y = 118 + i * gap
            arrows = sel and key not in ("video", "controls", "back")
            text(scr, self.f_mid if sel else self.f, ("› " if sel and not arrows else "") + self.option_label(key),
                 UI_W / 2, y, C_GOLD if sel else C_TEXT, "center")
            self.add_hot(pygame.Rect(160, y - gap // 2, 480, gap), ("opt", i))
            if arrows:
                # flechas para cambiar el valor con el ratón
                for d, ax in ((-1, 188), (1, 612)):
                    hot = scr.prect(pygame.Rect(ax - 14, y - 12, 28, 24)).collidepoint(pygame.mouse.get_pos())
                    text(scr, self.f_mid, "‹" if d < 0 else "›", ax, y - 1, C_GOLD if hot else C_ACCENT, "center")
                    self.add_hot(pygame.Rect(ax - 14, y - 12, 28, 24), ("optl" if d < 0 else "optr", i))
        st = self.save.settings
        tips = {
            "difficulty": {"kids": "Kids Mode: tu nave nunca explotará al perder todos los escudos (sin récords).",
                           "normal": "Dificultad normal.", "hard": "Enemigos más duros, rápidos y dañinos.",
                           "insane": "Solo para pilotos de la T-77 con experiencia."}[st["difficulty"]],
            "control_scheme": "Ratón: la nave apunta al cursor · Espacio propulsa · clic izq. dispara · "
                              "clic der. minas · rueda cambia de arma",
            "always_thrust": "La nave acelera siempre, sin pulsar el propulsor.",
            "fullscreen": "F11 o Alt+Enter cambian en cualquier momento. La ventana se puede redimensionar.",
            "display_format": "Panorámico: se ve más mapa a los lados. Original: como el juego de 1998.",
            "language": "Idioma de la interfaz.",
            "voice_volume": "Volumen de las voces de los personajes.",
            "low_shield_beep": "Avisa con un pitido cuando el escudo está por debajo del 25 %.",
            "hud_size": "Interfaz más grande y legible.",
            "monitor": "En qué pantalla se abre el juego si tienes varias.",
            "vsync": "Evita el efecto de imagen partida; puede añadir algo de retardo.",
            "fps_limit": "Más FPS = movimiento más fluido en monitores rápidos.",
            "show_fps": "También con F10.",
            "effects": "Brillos, partículas y viñeta. Bájalos si el ordenador va lento.",
            "camera_lookahead": "La cámara se adelanta un poco hacia donde vuelas.",
        }
        tip = tips.get(rows[self.opt_i])
        if tip:
            text(scr, self.f_small, tip, UI_W / 2, 535, C_DIM, "center")

    def draw_controls(self):
        scr = self.screen
        text(scr, self.f_big, "CONTROLES", UI_W / 2, 50, C_TEXT, "center")
        self.panel(pygame.Rect(130, 95, 540, 420))
        for i, a in enumerate(ACTIONS):
            sel = i == self.ctrl_i
            y = 108 + i * 33
            col = C_GOLD if sel else C_TEXT
            text(scr, self.f_mid if sel else self.f, ACTION_NAMES[a], 160, y, col)
            label = "Pulsa una tecla..." if sel and self.waiting_key else self.controls.label(a)
            text(scr, self.f, label, 640, y, C_ACCENT if sel else C_DIM, "topright")
            self.add_hot(pygame.Rect(140, y - 4, 520, 30), ("ctrl", i))
        for j, label in enumerate(["Restablecer teclas", "Volver"]):
            i = len(ACTIONS) + j
            sel = i == self.ctrl_i
            text(scr, self.f_mid if sel else self.f, label, UI_W / 2, 108 + i * 33 + 10,
                 C_GOLD if sel else C_TEXT, "midtop")
            self.add_hot(pygame.Rect(240, 108 + i * 33 + 6, 320, 30), ("ctrl", i))
        text(scr, self.f_small, "Teclas 1-9: elegir arma · Mando: stick girar, A disparar, Y/RB propulsor, X misiles, "
             "B minas, LB arma", UI_W / 2, 500, C_DIM, "center")

    def draw_credits(self):
        A, scr = self.A, self.screen
        y = UI_H + 20 - self.scene_t * 40
        for line in self.credits_text:
            if -80 < y < UI_H + 40:
                if line.startswith("FRAME:"):
                    name = line[6:].strip()
                    sp = A.sprite("Logo/" + name) or A.sprite("Credits art/" + name.replace("Swarm-logo", "Swarm-Logo"))
                    if sp:
                        Sprite.blit(scr, sp.frames[0], UI_W / 2, y + 20)
                    y += 40
                elif line.startswith("_") or line.startswith("+"):
                    r = text(scr, self.f_mid, line[1:], UI_W / 2, y, C_GOLD, "midtop")
                    scr.line((120, 90, 30), (r.left, r.bottom + 2), (r.right, r.bottom + 2))
                else:
                    text(scr, self.f, line, UI_W / 2, y, C_TEXT, "midtop")
            y += 26

    SHIP_COLORS = {"t77": (120, 200, 255), "t66x": (255, 120, 90), "t88": (255, 205, 90)}
    STAT_ROWS = [("Velocidad", lambda p, s: p["max_speed"]), ("Maniobra", lambda p, s: p["turn_speed"]),
                 ("Escudo", lambda p, s: p["shield_max"] / s.get("damage_taken", 1.0)),
                 ("Cadencia", lambda p, s: 1 / s.get("fire_rate", 1.0))]

    def ship_preview(self, ship_id, cx, cy, scale, angle, thrust=True):
        """Nave girando, ampliada `scale` veces sobre la vista de la interfaz, con llama y sombra."""
        ui = self.screen
        spec = SHIPS[ship_id]
        px, py = ui.px(cx, cy)
        zv = View(ui.target, ui.k * scale, px, py, 0, 0, self.A)       # vista ampliada centrada en la nave
        ship = self.A.sprite("Player/" + spec["sprite"])
        thr = self.A.sprite("Player/" + spec["thrust"])
        d, res = dir_and_residual(angle)
        if self.save.settings["effects"]:
            ui.glow(self.SHIP_COLORS.get(ship_id, (90, 140, 255)), 70 * scale / 2, cx, cy + 6, 0.35)
        if ship:
            zv.shadow_frame(ship.frames[d], 0, 0, res, dx=6, dy=8, alpha=110)
        if thrust and thr and len(thr) >= 384:
            a = int(self.t * 30)
            zv.blit_frame_rot(thr.frames[(a // 4 % 3) * 128 + d * 4 + a % 4], 0, 0, res)
        if ship:
            zv.blit_frame_rot(ship.frames[d], 0, 0, res)

    def draw_hangar(self):
        scr = self.screen
        text(scr, self.f_big, "ELIGE TU NAVE", UI_W / 2, 48, C_TEXT, "center")
        n = len(SHIP_ORDER)
        gap = 24
        cw = (UI_W - 100 - gap * (n - 1)) / n
        stats = {sid: ship_params(sid) for sid in SHIP_ORDER}
        tops = [max(f(stats[sid], SHIPS[sid]) for sid in SHIP_ORDER) for _, f in self.STAT_ROWS]
        for i, sid in enumerate(SHIP_ORDER):
            spec = SHIPS[sid]
            x = 50 + i * (cw + gap)
            rect = pygame.Rect(int(x), 80, int(cw), 408)
            sel = i == self.ship_i
            a = self.anim(("card", sid), 1.0 if sel else 0.0, 10)
            self.panel(rect, 150 + int(40 * a))
            if a > 0.02:
                gold = tuple(int(c * a + 40 * (1 - a)) for c in C_GOLD)
                scr.rect(gold, rect.inflate(4, 4), 2, radius=13)
            cx = rect.centerx
            # la elegida gira deprisa y con el motor encendido; la otra, despacio
            ang = (self.t * (70 if sel else 18) + i * 140) % 360
            self.ship_preview(sid, cx, rect.y + 112, 1.6 + 0.35 * a, ang, thrust=sel)
            name_col = tuple(int(c1 + (c2 - c1) * a) for c1, c2 in zip(C_TEXT, C_GOLD))
            text(scr, self.f_big, spec["name"], cx, rect.y + 214, name_col, "center")
            text(scr, self.f_small, spec["title"], cx, rect.y + 238, C_ACCENT, "center")
            # descripción en varias líneas
            words, line, y = T(spec["desc"]).split(), "", rect.y + 256
            for wd in words:
                if self.f_small.size(line + " " + wd)[0] > cw - 40:
                    text(scr, self.f_small, line, cx, y, C_DIM, "midtop")
                    line, y = wd, y + 16
                else:
                    line = (line + " " + wd).strip()
            text(scr, self.f_small, line, cx, y, C_DIM, "midtop")
            # barras de características (se llenan con una pequeña animación)
            for j, (label, f) in enumerate(self.STAT_ROWS):
                by = rect.y + 330 + j * 20
                val = f(stats[sid], SHIPS[sid]) / (tops[j] * 1.12)
                fill = self.anim(("stat", sid, j), val, 6)
                text(scr, self.f_small, label, rect.x + 18, by - 2, C_TEXT, shadow=False)
                bx, bw = rect.x + 100, rect.w - 116
                scr.alpha_rect((255, 255, 255, 30), (bx, by + 2, bw, 9), radius=4)
                col = self.SHIP_COLORS.get(sid, (120, 200, 255))
                scr.rect(col, (bx, by + 2, max(4, bw * fill), 9), radius=4)
            self.add_hot(rect, ("ship", i))
        self.button("Despegar", UI_W // 2, 516, True)
        self.add_hot(pygame.Rect(UI_W // 2 - 95, 516 - 17, 190, 34), ("launch",))

    def draw_name(self):
        scr = self.screen
        w = self.world
        self.logo(110, 0.8)
        self.panel(pygame.Rect(170, 200, 460, 220))
        text(scr, self.f_big, "¡NUEVO RÉCORD!", UI_W / 2, 230, C_GOLD, "center")
        text(scr, self.f, f"Puntuación: {w.score:,}".replace(",", "."), UI_W / 2, 275, C_TEXT, "center")
        text(scr, self.f, "Escribe tu nombre y pulsa ENTER", UI_W / 2, 310, C_DIM, "center")
        cursor = "_" if int(self.t * 2) % 2 else " "
        text(scr, self.f_big, self.name + cursor, UI_W / 2, 365, C_ACCENT, "center")

    def draw_pause(self):
        scr = self.screen
        self.panel(pygame.Rect(UI_W // 2 - 150, 195, 300, 210), 200)
        text(scr, self.f_big, "PAUSA", UI_W / 2, 230, C_TEXT, "center")
        items = list(self.PAUSE_ITEMS)
        if self.world.sandbox:
            items[2] = "Salir"
        for i, label in enumerate(items):
            self.button(label, UI_W // 2, 285 + i * 42, i == self.pause_i)
            self.add_hot(pygame.Rect(UI_W // 2 - 95, 285 + i * 42 - 17, 190, 34), ("pause", i))

    def draw_tally(self):
        A, scr = self.A, self.screen
        w = self.world
        if w.endless:
            self.draw_endless_tally()
        elif w.state == "won":
            tw = A.sprite("Interface/Tally Win")
            if tw:
                tw.blit_topleft(scr, 0, 30)
            # zona negra interior: x 139..660, y 79..537
            text(scr, self.f_big, "NIVEL COMPLETADO", UI_W / 2, 120, C_ACCENT, "center")
            text(scr, self.f, w.level.name, UI_W / 2, 155, C_DIM, "center")
            t = w.tally
            rows = [("Enemigos eliminados", t.get("kills", 0)), ("EZT recuperados", t.get("ezt", 0)),
                    ("Tiempo", f"{int(t.get('time', 0)) // 60}:{int(t.get('time', 0)) % 60:02d}"),
                    ("Bonus de tiempo", t.get("time_bonus", 0)), ("Puntuación", t.get("score", w.score))]
            shown = min(len(rows), int(w.end_timer * 2.5))
            for i, (k, v) in enumerate(rows[:shown]):
                y = 215 + i * 44
                text(scr, self.f_mid, k, 190, y, C_TEXT)
                text(scr, self.f_mid, f"{v:,}".replace(",", ".") if isinstance(v, int) else str(v), 610, y,
                     C_GOLD, "topright")
        else:
            go = A.sprite("Interface/Game Over")
            self.panel(pygame.Rect(UI_W // 2 - 190, 200, 380, 170), 200)
            if go:
                src = go.frames[0][0]
                scr.image(src, UI_W / 2, 245, min(320 / src.get_width(), 50 / src.get_height()))
            text(scr, self.f_mid, f"Puntuación final: {w.score:,}".replace(",", "."), UI_W / 2, 300, C_TEXT, "center")
            text(scr, self.f, f"Llegaste al nivel {w.level.number}", UI_W / 2, 330, C_DIM, "center")
        if w.end_timer > 1.0:
            text(scr, self.f_small, "ENTER o clic para continuar", UI_W / 2, 505, C_DIM, "center")
            self.add_hot(pygame.Rect(0, 0, UI_W, UI_H), ("continue",))

    def draw_footer(self):
        hints = {
            "menu": "↑ ↓ elegir · ENTER aceptar · F11 pantalla completa · ESC salir",
            "levels": "Flechas o clic · ENTER: jugar · ← → en los extremos: página · ESC: volver",
            "hangar": "← → elegir nave · ENTER despegar · ESC volver",
            "lan": "↑ ↓ elegir · ENTER aceptar · ← → cambiar de nave · ESC volver",
            "browse": "↑ ↓ elegir sala · ENTER unirse · ESC volver",
            "options": "↑ ↓ elegir · ← → cambiar · ESC volver",
            "controls": "ENTER: cambiar tecla · ESC: volver",
            "scores": "ESC: volver", "help": "← → o clic: páginas · ESC: volver", "credits": "ESC: volver",
        }
        h = hints.get(self.scene)
        if h:
            r = text(self.screen, self.f_small, h, UI_W / 2, UI_H - 18, C_DIM, "center")
            if self.scene != "menu":
                self.add_hot(r.inflate(20, 10), ("back",))
        if self.scene == "credits":
            self.add_hot(pygame.Rect(0, 0, UI_W, UI_H), ("back",))
