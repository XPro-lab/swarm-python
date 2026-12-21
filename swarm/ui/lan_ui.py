"""Pantallas y bucle del modo oleadas infinitas: solo o multijugador en red local (LAN).

Es una parte de la clase Game (game.py), separada para que cada archivo sea manejable:

    lan      menú: jugar solo, crear partida, buscar partidas, conectar a una IP, nombre y nave
    browse   salas encontradas en la red local
    entry    escribir un texto (IP, código de sala, nombre)
    lobby    sala de espera: jugadores conectados, código de sala, empezar

Durante la partida, el anfitrión simula el mundo con las teclas de todos y envía instantáneas;
el cliente solo manda sus teclas y dibuja lo que recibe (ver net.py).
"""
from __future__ import annotations

import socket
import time

import pygame

from ..lan import net
from ..core.level import endless_level
from .render import C_ACCENT, C_DIM, C_GOLD, C_TEXT, C_WARN, text
from ..core.sim import SHIP_ORDER, SHIPS, Input, World

LAN_ITEMS = [("solo", "Jugar solo"), ("host", "Crear partida LAN"), ("browse", "Buscar partidas en la red"),
             ("ip", "Conectar a una IP..."), ("name", None), ("ship", None), ("back", "Volver")]
UI_W, UI_H = 800, 600
SIM_DT = 1 / 120
MAX_STEPS = 12
PLAYER_COLORS = [(110, 200, 255), (255, 150, 90), (140, 255, 140), (230, 140, 255)]


def strip_oneshots(inp: Input) -> Input:
    """La misma entrada sin las pulsaciones únicas (cambiar de arma...), para los pasos siguientes."""
    return Input(inp.left, inp.right, inp.thrust, inp.fire, inp.missile, inp.mine, inp.aim)


class LanScreens:
    # ------------------------------------------------------------ estado
    def lan_init(self):
        self.mp = None                       # None / "solo" / "host" / "client"
        self.host = None
        self.client = None
        self.disc = None
        self.lan_i = 0
        self.browse_i = 0
        self.lobby_i = 0
        self.entry = None
        self.lan_msg = ""
        self._last_input_sent = 0.0

    def lan_close(self):
        for obj in (self.host, self.client, self.disc):
            if obj is not None:
                try:
                    obj.close()
                except OSError:
                    pass
        self.host = self.client = self.disc = None
        self.mp = None

    @property
    def my_ship(self) -> str:
        s = self.save.settings.get("ship", "t77")
        return s if s in SHIPS else "t77"

    def cycle_ship(self, step):
        i = SHIP_ORDER.index(self.my_ship) if self.my_ship in SHIP_ORDER else 0
        self.save.settings["ship"] = SHIP_ORDER[(i + step) % len(SHIP_ORDER)]
        self.save.save()
        self.A.play("Button Switch")
        if self.host:
            self.host.set_ship(self.my_ship)
        if self.client:
            self.client.set_ship(self.my_ship)

    # ------------------------------------------------------------ menú LAN
    def lan_label(self, key, label):
        if key == "name":
            return "Nombre: " + self.save.settings.get("player_name", "Piloto")
        if key == "ship":
            return "Nave: " + SHIPS[self.my_ship]["name"]
        return label

    def lan_key(self, up, down, left, right, ok, back):
        n = len(LAN_ITEMS)
        if up or down:
            self.lan_i = (self.lan_i + (1 if down else -1)) % n
            self.A.play("Button Switch")
            return
        if back:
            self.lan_msg = ""
            self.go("menu")
            return
        key = LAN_ITEMS[self.lan_i][0]
        if key == "ship" and (left or right or ok):
            self.cycle_ship(-1 if left else 1)
        elif not ok:
            return
        elif key == "solo":
            self.A.play("Button Action")
            self.start_endless(None)
        elif key == "host":
            self.A.play("Button Action")
            try:
                self.host = net.Host(self.save.settings.get("player_name", "Piloto"), self.my_ship)
            except OSError as e:
                self.lan_msg = f"No se puede crear la sala (¿otra abierta en este ordenador?): {e}"
                return
            self.mp = "host"
            self.lobby_i = 0
            self.go("lobby")
        elif key == "browse":
            self.A.play("Button Action")
            try:
                self.disc = net.Discovery()
            except OSError as e:
                self.lan_msg = f"No se puede buscar partidas: {e}"
                return
            if self.disc.error:
                self.lan_msg = "No se puede escuchar en la red (puerto ocupado). Usa Conectar a una IP."
            self.browse_i = 0
            self.go("browse")
        elif key == "ip":
            self.open_entry("IP del anfitrión", self.save.settings.get("last_ip", ""), 15, "0123456789.",
                            self._ip_done, "lan")
        elif key == "name":
            self.open_entry("Tu nombre", self.save.settings.get("player_name", "Piloto"), 16, None,
                            self._name_done, "lan")
        elif key == "back":
            self.go("menu")

    def _name_done(self, value):
        self.save.settings["player_name"] = net.clean_name(value)
        self.save.save()
        self.go("lan")

    def _ip_done(self, value):
        try:
            socket.inet_aton(value)
            if value.count(".") != 3:
                raise OSError
        except OSError:
            self.lan_msg = "IP no válida (ejemplo: 192.168.1.20)"
            self.go("lan")
            return
        self.save.settings["last_ip"] = value
        self.save.save()
        self.ask_code(value, net.TCP_PORT, value)

    def ask_code(self, ip, port, label):
        self.open_entry(f"Código de la sala de {label}", "", net.CODE_LEN,
                        net.CODE_ALPHABET + net.CODE_ALPHABET.lower(),
                        lambda code: self.join(ip, port, code), "lan")

    def join(self, ip, port, code):
        if self.disc:
            self.disc.close()
            self.disc = None
        self.client = net.Client(ip, port, self.save.settings.get("player_name", "Piloto"), self.my_ship, code)
        self.mp = "client"
        self.lobby_i = 0
        self.go("lobby")

    # ------------------------------------------------------------ escribir texto
    def open_entry(self, title, value, maxlen, chars, done, back):
        self.entry = {"title": title, "value": value, "max": maxlen, "chars": chars, "done": done, "back": back}
        self.go("entry")

    def entry_key(self, key, uni):
        e = self.entry
        if key == pygame.K_ESCAPE:
            self.go(e["back"])
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if e["value"]:
                self.A.play("Button Action")
                e["done"](e["value"])
        elif key == pygame.K_BACKSPACE:
            e["value"] = e["value"][:-1]
        elif uni and uni.isprintable() and len(e["value"]) < e["max"]:
            if e["chars"] is None or uni in e["chars"]:
                e["value"] += uni

    def draw_entry(self):
        scr, e = self.screen, self.entry
        self.panel(pygame.Rect(170, 200, 460, 190))
        text(scr, self.f_mid, e["title"], UI_W / 2, 238, C_TEXT, "center")
        cursor = "_" if int(self.t * 2) % 2 else " "
        text(scr, self.f_big, e["value"] + cursor, UI_W / 2, 300, C_GOLD, "center")
        text(scr, self.f_small, "ENTER aceptar · ESC volver", UI_W / 2, 360, C_DIM, "center")

    # ------------------------------------------------------------ dibujo de los menús
    def draw_lan(self):
        scr = self.screen
        text(scr, self.f_big, "OLEADAS INFINITAS", UI_W / 2, 52, C_TEXT, "center")
        text(scr, self.f_small, "Resiste oleadas cada vez más duras, solo o con hasta 4 jugadores en tu red local",
             UI_W / 2, 84, C_ACCENT, "center")
        self.panel(pygame.Rect(UI_W // 2 - 170, 112, 340, 40 + len(LAN_ITEMS) * 44), 140)
        for i, (key, label) in enumerate(LAN_ITEMS):
            y = 140 + i * 44
            self.button(self.lan_label(key, label), UI_W // 2, y, i == self.lan_i, width=300)
            self.add_hot(pygame.Rect(UI_W // 2 - 150, y - 17, 300, 34), ("lan", i))
        if self.lan_msg:
            text(scr, self.f_small, self.lan_msg, UI_W / 2, 470, C_WARN, "center")
        self.ship_preview(self.my_ship, 680, 300, 1.4, (self.t * 50) % 360, thrust=True)

    def browse_key(self, up, down, ok, back):
        hosts = self.disc.poll() if self.disc else []
        if back:
            if self.disc:
                self.disc.close()
                self.disc = None
            self.go("lan")
        elif hosts and (up or down):
            self.browse_i = (self.browse_i + (1 if down else -1)) % len(hosts)
            self.A.play("Button Switch")
        elif ok and hosts:
            h = hosts[min(self.browse_i, len(hosts) - 1)]
            if not h["same_version"]:
                self.lan_msg = "Esa sala usa otra versión del juego"
            elif h["state"] != "lobby":
                self.lan_msg = "Esa partida ya ha empezado"
            else:
                self.ask_code(h["ip"], h["port"], h["name"])

    def draw_browse(self):
        scr = self.screen
        hosts = self.disc.poll() if self.disc else []
        text(scr, self.f_big, "PARTIDAS EN LA RED", UI_W / 2, 52, C_TEXT, "center")
        self.panel(pygame.Rect(120, 100, 560, 360))
        if not hosts:
            dots = "." * (1 + int(self.t * 2) % 3)
            text(scr, self.f, "Buscando salas" + dots, UI_W / 2, 250, C_DIM, "center")
            text(scr, self.f_small, "El anfitrión debe pulsar Crear partida LAN en un ordenador de la misma red.",
                 UI_W / 2, 285, C_DIM, "center")
        for i, h in enumerate(hosts[:8]):
            y = 130 + i * 40
            sel = i == self.browse_i
            if sel:
                scr.alpha_rect((90, 150, 255, 50), (136, y - 6, 528, 34), radius=8)
            text(scr, self.f_mid if sel else self.f, h["name"], 150, y, C_GOLD if sel else C_TEXT)
            state = "en partida" if h["state"] != "lobby" else f"{h['n']}/{h['max']} jugadores"
            text(scr, self.f_small, f"{h['ip']}  ·  {state}", 650, y + 4, C_DIM, "topright")
            self.add_hot(pygame.Rect(136, y - 6, 528, 34), ("browse", i))
        if self.lan_msg:
            text(scr, self.f_small, self.lan_msg, UI_W / 2, 480, C_WARN, "center")

    # ------------------------------------------------------------ sala de espera
    def lobby_players(self):
        if self.host:
            return self.host.lobby()
        return self.client.players if self.client else []

    def lobby_key(self, left, right, ok, back):
        if back:
            self.lan_close()
            self.go("lan")
        elif left or right:
            self.cycle_ship(-1 if left else 1)
        elif ok and self.host:
            self.start_endless(self.host)

    def update_lobby(self):
        if self.host:
            self.host.poll()
            del self.host.messages[:-3]
        elif self.client:
            self.client.poll()
            if self.client.state == "playing":
                self.start_client_game()
            elif self.client.state == "closed":
                self.lan_msg = "No se ha podido entrar: " + self.client.reason
                self.lan_close()
                self.go("lan")

    def draw_lobby(self):
        scr = self.screen
        host = self.host is not None
        text(scr, self.f_big, "SALA", UI_W / 2, 48, C_TEXT, "center")
        if host:
            text(scr, self.f, "Código de sala", UI_W / 2, 86, C_DIM, "center")
            text(scr, self.f_big, self.host.code, UI_W / 2, 118, C_GOLD, "center")
            text(scr, self.f_small, f"IP de este ordenador: {net.local_ip()}  ·  puerto {self.host.port}",
                 UI_W / 2, 148, C_ACCENT, "center")
        else:
            c = self.client
            status = {"connecting": "Conectando...", "lobby": f"Sala de {c.host_name}"}.get(c.state, c.state)
            text(scr, self.f_mid, status, UI_W / 2, 100, C_GOLD, "center")
            text(scr, self.f_small, "Esperando a que el anfitrión empiece la partida", UI_W / 2, 132, C_DIM,
                 "center")
        self.panel(pygame.Rect(140, 170, 520, 250))
        players = self.lobby_players()
        me = 0 if host else (self.client.pid if self.client else None)
        for i, p in enumerate(players):
            y = 200 + i * 52
            col = PLAYER_COLORS[p["pid"] % 4]
            self.ship_preview(p["ship"], 190, y + 10, 0.8, (self.t * 40 + i * 90) % 360, thrust=False)
            label = p["name"] + ("  (tú)" if p["pid"] == me else "") + ("  ·  anfitrión" if p["pid"] == 0 else "")
            text(scr, self.f_mid, label, 230, y, col)
            text(scr, self.f_small, SHIPS[p["ship"]]["name"], 630, y + 6, C_DIM, "topright")
        for i in range(len(players), 4):
            text(scr, self.f, "· libre ·", 230, 200 + i * 52, (70, 80, 110))
        msgs = self.host.messages[-2:] if host else []
        for i, m in enumerate(msgs):
            text(scr, self.f_small, m, UI_W / 2, 430 + i * 16, C_ACCENT, "center")
        if host:
            self.button("Empezar", UI_W // 2 - 110, 490, True)
            self.add_hot(pygame.Rect(UI_W // 2 - 205, 473, 190, 34), ("lobby_start",))
        self.button("Cerrar sala" if host else "Salir", UI_W // 2 + (110 if host else 0), 490, False)
        self.add_hot(pygame.Rect(UI_W // 2 + (110 if host else 0) - 95, 473, 190, 34), ("back",))
        text(scr, self.f_small, "← → cambiar de nave", UI_W / 2, 528, C_DIM, "center")

    # ------------------------------------------------------------ partida
    def start_endless(self, host):
        st = self.save.settings
        if host is None:
            self.mp = "solo"
            players = [{"pid": 0, "name": st.get("player_name", "Piloto"), "ship": self.my_ship}]
        else:
            players = host.lobby()
        seed = int(time.time() * 1000) % (2 ** 31)
        self.world = World(endless_level(), seed=seed,
                           options={"difficulty": st["difficulty"], "players": players})
        if host:
            host.start(seed)
        self._begin_endless()

    def start_client_game(self):
        c = self.client
        w = World(endless_level(), seed=c.seed, options={"players": c.players})
        for lst in (w.debris, w.goodies, w.enemies, w.ezts, w.helpers, w.shots, w.fx):
            lst.clear()                     # todo llega en las instantáneas del anfitrión
        w.me = w.cur = next((p for p in w.pilots if p.pid == c.pid), w.pilots[0])
        self.world = w
        self._begin_endless()

    def _begin_endless(self):
        self.paused = False
        self.acc = 0.0
        self.go("play")
        self.A.music(choices=["Fight", "Rock", "Bond"])
        self.A.play("GateShipOut")

    def update_mp_play(self, dt):
        """Un frame de partida en modo oleadas (solo, anfitrión o cliente)."""
        w = self.world
        local = Input() if self.paused else self.controls.read(self.view.px(*self.R.ship_screen(w)))
        if self.mp == "client":
            c = self.client
            c.poll()
            if c.state == "closed":
                self.lan_msg = "Conexión perdida: " + c.reason
                self.lan_close()
                self.world = None
                self.go("lan")
                return
            now = time.monotonic()
            if now - self._last_input_sent >= 1 / 60 or local.select or local.cycle_gun or local.cycle_mine:
                self._last_input_sent = now
                c.send_input(local)
            snap = c.take_snapshot()
            if snap is not None:
                sounds, vfx = net.apply_snapshot(w, snap, c.pid)
                self.play_sounds(sounds)
                if vfx:
                    self.R.on_vfx(w, vfx)
            self.R.alpha = max(0.0, min(1.0, (now - c.snap_time) / max(0.02, c.snap_interval)))
        else:
            inputs = {}
            if self.mp == "host":
                self.host.poll()
                for p in [p for p in w.pilots if p.pid != 0 and not self.host.connected(p.pid)]:
                    w.pilots.remove(p)       # jugador desconectado: su nave desaparece
                inputs = self.host.take_inputs()
            inputs[w.me.pid] = local
            self.acc += dt
            steps, sounds, vfx = 0, [], []
            while self.acc >= SIM_DT and steps < MAX_STEPS:
                w.update_multi(SIM_DT, inputs)
                sounds += w.sounds
                vfx += w.vfx
                inputs = {pid: strip_oneshots(i) for pid, i in inputs.items()}
                self.acc -= SIM_DT
                steps += 1
            if steps == MAX_STEPS:
                self.acc = 0.0
            self.R.alpha = max(0.0, min(1.0, self.acc / SIM_DT))
            self.play_sounds(sounds)
            if vfx:
                self.R.on_vfx(w, vfx)
            if self.mp == "host":
                self.host.queue_events(sounds, vfx)
                self.host.send_snapshot(w)
        self.engine_and_alarm(dt)
        if w.state != "playing" and w.end_timer > 10:
            self.end_endless()

    def end_endless(self):
        solo = self.mp == "solo"
        self.lan_close()
        self.world = None
        self.go("menu" if solo else "lan")

    def draw_endless_tally(self):
        scr, w = self.screen, self.world
        self.panel(pygame.Rect(140, 130, 520, 320), 210)
        text(scr, self.f_big, "FIN DE LA PARTIDA", UI_W / 2, 165, C_WARN, "center")
        text(scr, self.f_mid, f"Oleada alcanzada: {w.wave}", UI_W / 2, 205, C_GOLD, "center")
        text(scr, self.f, f"Puntuación del equipo: {w.score:,}".replace(",", "."), UI_W / 2, 235, C_TEXT,
             "center")
        for i, p in enumerate(sorted(w.pilots, key=lambda q: -q.score)):
            y = 275 + i * 34
            text(scr, self.f_mid, p.name or "Piloto", 180, y, PLAYER_COLORS[p.pid % 4])
            text(scr, self.f_small, SHIPS[p.ship_type]["name"], 380, y + 5, C_DIM)
            text(scr, self.f_small, f"{p.kills} bajas", 500, y + 5, C_DIM, "topright")
            text(scr, self.f_mid, f"{p.score:,}".replace(",", "."), 630, y, C_TEXT, "topright")

