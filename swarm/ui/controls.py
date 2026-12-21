"""Controles: teclado configurable, ratón (como en el original) y mando -> sim.Input.

Esquemas del juego original (cadenas extraídas de la DLL):
  * Ratón: "Las T-77 se pueden pilotar con el ratón moviéndolo en la dirección en
    la que quieres volar y pulsando la barra espaciadora." Botón izquierdo dispara,
    "Pulsa el botón derecho del ratón para usar minas", la rueda cambia de arma.
  * Teclado: "Pulsa Mayúsculas izquierda para propulsar", "Pulsa la tecla Z para usar minas".
  * Opción "Always Thrust": la nave propulsa siempre.
"""
from __future__ import annotations

import math

import pygame

from ..core.sim import Input

ACTIONS = ["left", "right", "thrust", "fire", "missile", "mine", "next_weapon", "prev_weapon", "next_mine"]
ACTION_NAMES = {"left": "Girar izquierda", "right": "Girar derecha", "thrust": "Propulsor",
                "fire": "Disparar", "missile": "Misiles", "mine": "Minas",
                "next_weapon": "Arma siguiente", "prev_weapon": "Arma anterior", "next_mine": "Cambiar mina"}
# Teclas 1-9: elegir arma directamente (mismo orden que las casillas del selector original);
# la tecla 0, el cañón de riel (arma nueva del remake)
NUMBER_SLOTS = ["default", "red_laser", "quad_laser", "spread_gun", "red_missile", "blue_missile",
                "swarmer_missiles", "mine", "electro_mine", "railgun"]

# Mando estilo Xbox (números de botón de SDL2)
PAD_BUTTONS = {"fire": (0,), "mine": (1,), "missile": (2,), "thrust": (3, 5)}
PAD_NEXT = 4                          # LB: siguiente arma
PAD_PAUSE = 7
DEADZONE = 0.35
MOUSE_DEADZONE = 18                   # píxeles alrededor de la nave en los que el ratón no gira


def key_code(name: str):
    return getattr(pygame, "K_" + name, None)


def key_label(name: str) -> str:
    code = key_code(name)
    return pygame.key.name(code).upper() if code is not None else name


def name_for_code(code: int) -> str | None:
    for attr in dir(pygame):
        if attr.startswith("K_") and getattr(pygame, attr) == code:
            return attr[2:]
    return None


class Controls:
    def __init__(self, settings: dict):
        self.settings = settings
        self.pads = []
        self._pending = {"cycle_gun": 0, "cycle_mine": 0, "select": None}
        self.refresh_pads()

    @property
    def keymap(self) -> dict:
        return self.settings["keys"]

    @property
    def mouse_mode(self) -> bool:
        return self.settings.get("control_scheme") == "mouse"

    def refresh_pads(self):
        try:
            pygame.joystick.init()
            self.pads = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]
            for p in self.pads:
                if hasattr(p, "init"):
                    p.init()
        except pygame.error:
            self.pads = []

    # ------------------------------------------------------------ eventos sueltos
    def on_event(self, ev) -> bool:
        """Eventos de la partida que no son "mantener pulsado" (rueda, cambiar arma). True si se usó."""
        if ev.type == getattr(pygame, "MOUSEWHEEL", -1):
            self._pending["cycle_gun"] += -1 if ev.y > 0 else 1
            return True
        if ev.type == pygame.KEYDOWN:
            for i, slot in enumerate(NUMBER_SLOTS):
                if ev.key == getattr(pygame, f"K_{(i + 1) % 10}", None):
                    self._pending["select"] = slot
                    return True
            for action, field, step in (("next_weapon", "cycle_gun", 1), ("prev_weapon", "cycle_gun", -1),
                                        ("next_mine", "cycle_mine", 1)):
                if any(key_code(k) == ev.key for k in self.keymap.get(action, [])):
                    self._pending[field] += step
                    return True
        if ev.type == getattr(pygame, "JOYBUTTONDOWN", -1) and ev.button == PAD_NEXT:
            self._pending["cycle_gun"] += 1
            return True
        return False

    # ------------------------------------------------------------ estado continuo
    def _pad_state(self):
        st = dict.fromkeys(["left", "right", "thrust", "fire", "missile", "mine"], False)
        for p in self.pads:
            try:
                ax = p.get_axis(0) if p.get_numaxes() > 0 else 0.0
                ay = p.get_axis(1) if p.get_numaxes() > 1 else 0.0
                hx, hy = p.get_hat(0) if p.get_numhats() > 0 else (0, 0)
                st["left"] |= ax < -DEADZONE or hx < 0
                st["right"] |= ax > DEADZONE or hx > 0
                st["thrust"] |= ay < -0.6 or hy > 0
                if p.get_numaxes() > 5:
                    st["thrust"] |= p.get_axis(5) > 0.3     # gatillo derecho
                for action, buttons in PAD_BUTTONS.items():
                    for b in buttons:
                        if b < p.get_numbuttons() and p.get_button(b):
                            st[action] = True
            except pygame.error:
                continue
        return st

    def _key(self, keys, action):
        for name in self.keymap.get(action, []):
            code = key_code(name)
            if code is not None and keys[code]:
                return True
        return False

    def read(self, center=(400, 300)) -> Input:
        keys = pygame.key.get_pressed()
        pad = self._pad_state()
        inp = Input()
        for action in ("left", "right", "thrust", "fire", "missile", "mine"):
            setattr(inp, action, pad[action] or self._key(keys, action))
        if self.mouse_mode:
            mx, my = pygame.mouse.get_pos()
            dx, dy = mx - center[0], my - center[1]
            if math.hypot(dx, dy) > MOUSE_DEADZONE:
                inp.aim = math.degrees(math.atan2(dy, dx))
            buttons = pygame.mouse.get_pressed(3)
            # en modo ratón la barra espaciadora es el propulsor, como en el original
            space = keys[pygame.K_SPACE]
            inp.thrust |= space
            inp.fire = buttons[0] or pad["fire"] or (self._key(keys, "fire") and not space)
            inp.missile |= buttons[1]
            inp.mine |= buttons[2]
        if self.settings.get("always_thrust"):
            inp.thrust = True
        inp.cycle_gun = self._pending["cycle_gun"]
        inp.cycle_mine = self._pending["cycle_mine"]
        inp.select = self._pending["select"]
        self._pending = {"cycle_gun": 0, "cycle_mine": 0, "select": None}
        return inp

    # ------------------------------------------------------------ configuración
    def bind(self, action: str, code: int):
        """Asigna una tecla a una acción (pasa a ser la principal y se quita de otras acciones)."""
        name = name_for_code(code)
        if not name:
            return
        for a in ACTIONS:
            self.keymap[a] = [k for k in self.keymap.get(a, []) if k != name]
        self.keymap[action] = [name] + self.keymap.get(action, [])[:1]

    def label(self, action: str) -> str:
        return " / ".join(key_label(k) for k in self.keymap.get(action, [])) or "-"
