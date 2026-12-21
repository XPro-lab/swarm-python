"""Multijugador en red local (LAN): descubrimiento, conexión y sincronización.

Modelo "anfitrión con autoridad": el anfitrión ejecuta la única simulación (sim.World); los
demás jugadores le mandan sus teclas (Input) y reciben ~20 veces por segundo una instantánea
del mundo, que dibujan interpolando entre una y otra.

    Descubrimiento   UDP 47801   el anfitrión anuncia su sala por difusión cada segundo
    Partida          TCP 47800   mensajes JSON con 4 bytes de longitud delante

Seguridad (ver docs/ESTANDARES.md): solo JSON (nunca objetos de Python ni código), tamaño máximo de mensaje y
de búfer, versión de protocolo, como mucho 4 jugadores, límite de mensajes por segundo, tiempo
máximo para presentarse y para responder, y todo lo recibido se valida (tipos, rangos, nombres de
recursos) antes de usarlo, también en el cliente.

Código de sala (protocolo 2): 6 caracteres de un alfabeto sin confusiones (~1000 millones de
combinaciones). El código NUNCA viaja por la red: el anfitrión manda un reto aleatorio y el
cliente responde con HMAC-SHA256(código, reto). Tras 5 fallos desde una IP en un minuto, esa IP
queda bloqueada un minuto. Límite: alguien que capture el tráfico de la wifi podría probar códigos
sin conexión contra un reto y su respuesta; para una partida en el aula es suficiente.

Este módulo no usa pygame: se prueba sin ventana.
"""
from __future__ import annotations

import errno
import hashlib
import hmac
import json
import math
import re
import secrets
import socket
import time

from ..core.config import safe_name
from ..core.sim import (ENEMIES, GUN_ORDER, MAX_PLAYERS, MINE_ORDER, MISSILE_ORDER, SHIPS, Entity, Input, Pilot,
                  DEBRIS, NEW_GOODIES, TIMED_POWERS, WEAPONS, MISSILES)

GAME_ID = "swarm-python"
PROTOCOL = 2                      # 2: código de 6 caracteres con reto-respuesta
TCP_PORT = 47800
DISCOVERY_PORT = 47801
MAX_MSG = 512 * 1024              # una instantánea normal ocupa 10-30 KB
MAX_OUT_BUFFER = 4 * 1024 * 1024  # un cliente que no lee: se le desconecta
MAX_DATAGRAM = 1024
SNAPSHOT_HZ = 20
HELLO_TIMEOUT = 5.0               # segundos para presentarse tras conectar
SILENCE_TIMEOUT = 6.0             # segundos sin noticias: conexión perdida
MAX_MSGS_PER_SEC = 240            # más que esto se ignora (y muy por encima, se expulsa)
MAX_ENTITIES = 3000
NAME_LEN = 16
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # sin I, O, 0 ni 1: no se confunden al leerlos
CODE_LEN = 6
MAX_FAILS = 5                     # intentos fallidos por IP...
FAIL_WINDOW = 60.0                # ...en este tiempo (s) -> bloqueo
BLOCK_TIME = 60.0
_NONCE_RE = re.compile(r"^[0-9a-f]{32}$")
SELECTABLE = set(GUN_ORDER) | set(MISSILE_ORDER) | set(MINE_ORDER)
VFX_KINDS = {"spark", "explode", "shock", "gore", "rocks", "hurt", "score", "ezt", "pickup", "warp", "gate",
             "wave", "wave_clear", "boss", "boss_down", "nova", "power"}


class ProtocolError(Exception):
    pass


# ---------------------------------------------------------------- utilidades


def clean_name(v, default="Piloto") -> str:
    """Nombre de jugador seguro: texto imprimible y corto."""
    if not isinstance(v, str):
        return default
    v = "".join(c for c in v if c.isprintable()).strip()[:NAME_LEN]
    return v or default


def _num(v, lo=-1e7, hi=1e7, default=0.0) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return default
    return max(lo, min(hi, v))


def _int(v, lo, hi, default=0) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        return default
    return max(lo, min(hi, v))


def _str(v, allowed=None, default=None):
    if not isinstance(v, str) or len(v) > 64:
        return default
    if allowed is not None and v not in allowed:
        return default
    return v


def new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))


def normalize_code(code) -> str:
    """Mayúsculas, sin espacios ni caracteres ajenos al alfabeto ("abc def" -> "ABCDEF")."""
    return "".join(c for c in str(code).upper() if c in CODE_ALPHABET)[:CODE_LEN]


def code_proof(code: str, nonce: str) -> str:
    """Respuesta al reto: demuestra conocer el código sin enviarlo."""
    return hmac.new(code.encode("ascii"), f"{GAME_ID}|join|{nonce}".encode("ascii"), hashlib.sha256).hexdigest()


def _r(x) -> float:
    return round(x, 1)


def encode(msg: dict) -> bytes:
    data = json.dumps(msg, separators=(",", ":"), allow_nan=False, ensure_ascii=False).encode("utf-8")
    if len(data) > MAX_MSG:
        raise ProtocolError("mensaje demasiado grande")
    return len(data).to_bytes(4, "big") + data


def local_ip() -> str:
    """IP de este ordenador en la red local (no envía nada: un socket UDP "conectado" no transmite)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.254.254.254", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ---------------------------------------------------------------- entradas


def input_to_wire(inp: Input) -> list:
    bits = (inp.left << 0) | (inp.right << 1) | (inp.thrust << 2) | (inp.fire << 3) | (inp.missile << 4) | \
           (inp.mine << 5)
    return [bits, None if inp.aim is None else _r(inp.aim), inp.select, inp.cycle_gun, inp.cycle_mine]


def input_from_wire(v) -> Input:
    """Teclas de un jugador remoto, validadas (cualquier cosa rara se ignora)."""
    if not isinstance(v, list) or len(v) != 5:
        return Input()
    bits = _int(v[0], 0, 63)
    aim = None if v[1] is None else _num(v[1], -1e5, 1e5, None)
    return Input(left=bool(bits & 1), right=bool(bits & 2), thrust=bool(bits & 4), fire=bool(bits & 8),
                 missile=bool(bits & 16), mine=bool(bits & 32), aim=None if aim is None else aim % 360,
                 select=_str(v[2], SELECTABLE), cycle_gun=_int(v[3], -1, 1), cycle_mine=_int(v[4], 0, 1))


# ---------------------------------------------------------------- conexión TCP


class Connection:
    """Socket TCP no bloqueante con mensajes JSON delimitados por longitud."""

    def __init__(self, sock: socket.socket, addr=None):
        self.sock = sock
        self.addr = addr
        self.nonce = ""                     # reto que el anfitrión ha mandado a esta conexión
        sock.setblocking(False)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        self.inbuf = bytearray()
        self.outbuf = bytearray()
        self.closed = False
        self.reason = ""
        self.last_heard = time.monotonic()
        self.born = time.monotonic()
        self._rate_t = time.monotonic()
        self._rate_n = 0

    def close(self, reason=""):
        if not self.closed:
            self.closed = True
            self.reason = self.reason or reason
            try:
                self.sock.close()
            except OSError:
                pass

    def send(self, msg: dict):
        if self.closed:
            return
        try:
            self.outbuf += encode(msg)
        except (ProtocolError, ValueError, TypeError):
            return
        if len(self.outbuf) > MAX_OUT_BUFFER:
            self.close("no recibe datos")
            return
        self.flush()

    def flush(self):
        while self.outbuf and not self.closed:
            try:
                n = self.sock.send(self.outbuf)
            except (BlockingIOError, InterruptedError):
                return
            except OSError as e:
                self.close(f"error de red: {e}")
                return
            if n <= 0:
                return
            del self.outbuf[:n]

    def receive(self) -> list[dict]:
        """Mensajes completos recibidos. Un mensaje mal formado cierra la conexión."""
        if self.closed:
            return []
        while True:
            try:
                chunk = self.sock.recv(65536)
            except (BlockingIOError, InterruptedError):
                break
            except OSError as e:
                self.close(f"error de red: {e}")
                return []
            if not chunk:
                self.close("conexión cerrada")
                break
            self.inbuf += chunk
            self.last_heard = time.monotonic()
            if len(self.inbuf) > MAX_MSG + 4 + 65536:
                break
        out = []
        while len(self.inbuf) >= 4:
            n = int.from_bytes(self.inbuf[:4], "big")
            if n <= 0 or n > MAX_MSG:
                self.close("mensaje no válido")
                return out
            if len(self.inbuf) < 4 + n:
                break
            raw = bytes(self.inbuf[4:4 + n])
            del self.inbuf[:4 + n]
            try:
                msg = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError):
                self.close("mensaje no válido")
                return out
            if not isinstance(msg, dict) or not isinstance(msg.get("t"), str):
                self.close("mensaje no válido")
                return out
            if not self._rate_ok():
                continue
            out.append(msg)
        return out

    def _rate_ok(self) -> bool:
        now = time.monotonic()
        if now - self._rate_t >= 1.0:
            self._rate_t, self._rate_n = now, 0
        self._rate_n += 1
        if self._rate_n > MAX_MSGS_PER_SEC * 5:
            self.close("demasiados mensajes")
            return False
        return self._rate_n <= MAX_MSGS_PER_SEC


# ---------------------------------------------------------------- instantáneas


def make_snapshot(world, seq: int, sounds: list, vfx: list) -> dict:
    """Estado del mundo para enviar a los clientes (solo lo necesario para dibujarlo)."""
    w = world
    pilots = []
    for p in w.pilots:
        s = p.ship
        pilots.append([p.pid, p.name, p.ship_type, _r(s.x), _r(s.y), _r(s.angle), _r(s.vx), _r(s.vy),
                       _r(p.shield), _r(p.invuln), _r(p.hit_flash), _r(p.respawn), int(p.thrusting), p.weapon,
                       [g for g in GUN_ORDER if g in p.guns], [p.missile_stock[m] for m in MISSILE_ORDER],
                       p.missile_kind, [p.mine_stock[m] for m in MINE_ORDER], p.mine_kind, p.lives, p.score,
                       p.kills, int(p.out), [_r(p.power[k]) for k in TIMED_POWERS]])
    enemies = []
    for e in w.enemies:
        d = e.data
        segs = [[_r(x), _r(y), _r(a), n == "Death Worm Tail"] for x, y, a, n in w.worm_segments(e)] \
            if d["type"] == "death_worm" else 0
        enemies.append([e.id, d["type"], _r(e.x), _r(e.y), _r(e.angle), _r(d["warp"]), int(d["stun"] > 0),
                        int(bool(d.get("carrying"))), int(bool(d.get("thrust"))),
                        round(max(0.0, e.hp) / max(0.01, d.get("maxhp", 1)), 3), segs, _r(e.age)])
    shots = [[o.id, o.kind, _r(o.x), _r(o.y), _r(o.angle), o.data.get("sprite", ""), o.data.get("thrust", ""),
              _r(o.age)] for o in w.shots]
    debris = [[o.id, o.data["name"], _r(o.x), _r(o.y), _r(o.angle)] for o in w.debris]
    goodies = [[o.id, o.data["type"], _r(o.x), _r(o.y)] for o in w.goodies]
    ezts = [[o.id, _r(o.x), _r(o.y)] for o in w.ezts]
    helpers = [[o.id, o.kind, o.data.get("sprite", ""), _r(o.x), _r(o.y), _r(o.angle), _r(o.age),
                o.data.get("kind", "")] for o in w.helpers]
    fx = [[o.id, o.kind, o.data.get("sprite", ""), o.data.get("seq", ""), _r(o.x), _r(o.y), _r(o.angle),
           round(o.age, 2), _r(o.life), int(bool(o.data.get("follow"))), o.data.get("pid", -1)] for o in w.fx]
    gate = [_r(w.gate.x), _r(w.gate.y), _r(w.gate.age)] if w.gate else None
    return {"t": "snap", "n": seq, "time": round(w.t, 3),
            "w": [w.score, w.kills, w.state, w.wave, w.wave_state, _r(w.wave_timer), w.wave_to_spawn,
                  _r(w.end_timer)],
            "p": pilots, "e": enemies, "s": shots, "d": debris, "g": goodies, "z": ezts, "h": helpers, "f": fx,
            "gate": gate,
            "snd": [[n, None if x is None else _r(x), None if y is None else _r(y)] for n, x, y in sounds[:64]],
            "vfx": [[k, _r(x), _r(y), ex if isinstance(ex, (int, float, str, type(None))) else None]
                    for k, x, y, ex in vfx[:256]]}


def _list(snap, key, cap=MAX_ENTITIES):
    v = snap.get(key)
    return v[:cap] if isinstance(v, list) else []


def _sync(old: list, rows, build) -> list:
    """Actualiza una lista de entidades por id; guarda la posición anterior para interpolar."""
    by_id = {o.id: o for o in old}
    out = []
    for row in rows:
        if not isinstance(row, list) or not row or isinstance(row[0], bool) or not isinstance(row[0], int):
            continue
        prev = by_id.get(row[0])
        e = build(row, prev)
        if e is None:
            continue
        e.id = row[0]
        if prev is not None:
            e.px, e.py = prev.x, prev.y
        else:
            e.px, e.py = e.x, e.y
        out.append(e)
    return out


def apply_snapshot(world, snap: dict, my_pid: int):
    """Copia una instantánea del anfitrión en el mundo del cliente (validándolo todo).

    Devuelve (sonidos, efectos) ocurridos desde la instantánea anterior.
    """
    w = world
    info = snap.get("w") if isinstance(snap.get("w"), list) and len(snap.get("w")) == 8 else None
    if info:
        w.score = _int(info[0], 0, 10 ** 12)
        w.kills = _int(info[1], 0, 10 ** 9)
        w.state = _str(info[2], {"playing", "won", "lost"}, "playing")
        w.wave = _int(info[3], 0, 10 ** 6)
        w.wave_state = _str(info[4], {"pause", "fight"}, "pause")
        w.wave_timer = _num(info[5], 0, 1000)
        w.wave_to_spawn = _int(info[6], 0, 10 ** 6)
        w.end_timer = _num(info[7], 0, 1e6)
    w.t = _num(snap.get("time"), 0, 1e9, w.t)

    # jugadores
    old = {p.pid: p for p in w.pilots}
    pilots = []
    for row in _list(snap, "p", MAX_PLAYERS):
        if not isinstance(row, list) or len(row) != 24:
            continue
        pid = _int(row[0], 0, 99)
        ship_type = _str(row[2], set(SHIPS), "t77")
        p = old.get(pid)
        if p is None or p.ship_type != ship_type:
            p = Pilot(pid, ship_type)
        p.name = clean_name(row[1])
        s = p.ship
        s.px, s.py, s.pangle = s.x, s.y, s.angle
        s.x, s.y, s.angle = _num(row[3]), _num(row[4]), _num(row[5])
        s.vx, s.vy = _num(row[6], -5000, 5000), _num(row[7], -5000, 5000)
        if p is not old.get(pid):
            s.px, s.py, s.pangle = s.x, s.y, s.angle
        p.shield = _num(row[8], 0, 10000)
        p.invuln, p.hit_flash, p.respawn = _num(row[9], 0, 1000), _num(row[10], 0, 10), _num(row[11], 0, 1000)
        p.thrusting = bool(row[12])
        p.weapon = _str(row[13], set(GUN_ORDER) | set(MISSILE_ORDER), "default")
        p.guns = {g for g in (row[14] if isinstance(row[14], list) else []) if g in GUN_ORDER} | {"default"}
        if isinstance(row[15], list) and len(row[15]) == len(MISSILE_ORDER):
            p.missile_stock = {m: _int(n, 0, 9999) for m, n in zip(MISSILE_ORDER, row[15])}
        p.missile_kind = _str(row[16], set(MISSILE_ORDER), None)
        if isinstance(row[17], list) and len(row[17]) == len(MINE_ORDER):
            p.mine_stock = {m: _int(n, 0, 9999) for m, n in zip(MINE_ORDER, row[17])}
        p.mine_kind = _str(row[18], set(MINE_ORDER), "mine")
        p.lives = _int(row[19], 0, 999)
        p.score = _int(row[20], 0, 10 ** 12)
        p.kills = _int(row[21], 0, 10 ** 9)
        p.out = bool(row[22])
        if isinstance(row[23], list) and len(row[23]) == len(TIMED_POWERS):
            p.power = {k: _num(v, 0, 1000) for k, v in zip(TIMED_POWERS, row[23])}
        pilots.append(p)
    if pilots:
        w.pilots = pilots
        w.me = next((p for p in pilots if p.pid == my_pid), pilots[0])
        w.cur = w.me

    def enemy(row, prev):
        if len(row) != 12 or _str(row[1], set(ENEMIES)) is None:
            return None
        kind = row[1]
        e = prev if prev is not None and prev.data.get("type") == kind else Entity(
            "enemy", 0, 0, radius=ENEMIES[kind]["radius"], team="enemy",
            data={"type": kind, "sprite": ENEMIES[kind]["sprite"], "maxhp": 1.0})
        e.x, e.y, e.angle = _num(row[2]), _num(row[3]), _num(row[4])
        d = e.data
        d["warp"], d["stun"] = _num(row[5], 0, 10), float(bool(row[6]))
        d["carrying"], d["thrust"] = bool(row[7]), bool(row[8])
        e.hp = _num(row[9], 0, 1, 1)
        if kind == "death_worm" and isinstance(row[10], list):
            d["segs"] = [(_num(q[0]), _num(q[1]), _num(q[2]), "Death Worm Tail" if q[3] else "Death Worm Segment")
                         for q in row[10][:64] if isinstance(q, list) and len(q) == 4]
        e.age = _num(row[11], 0, 1e6)
        return e

    def shot(row, prev):
        if len(row) != 8 or _str(row[1], {"pshot", "eshot", "missile"}) is None:
            return None
        sprite, thrust = _str(row[5], default=""), _str(row[6], default="")
        if not safe_name(sprite) or (thrust and not safe_name(thrust)):
            return None
        e = prev or Entity(row[1], 0, 0)
        e.kind = row[1]
        e.x, e.y, e.angle, e.age = _num(row[2]), _num(row[3]), _num(row[4]), _num(row[7], 0, 1e6)
        e.data = {"sprite": sprite, "thrust": thrust}
        return e

    def rock(row, prev):
        if len(row) != 5 or _str(row[1], set(DEBRIS)) is None:
            return None
        e = prev or Entity("debris", 0, 0, radius=DEBRIS[row[1]]["radius"])
        e.x, e.y, e.angle = _num(row[2]), _num(row[3]), _num(row[4])
        e.data = {"name": row[1], "sprite": DEBRIS[row[1]]["sprite"], "spin": 0}
        return e

    goodie_types = set(WEAPONS) | set(MISSILES) | set(MINE_ORDER) | {"shield", "extra_life", "companion_drone"} | \
        set(NEW_GOODIES["weights"])

    def goody(row, prev):
        if len(row) != 4 or _str(row[1], goodie_types) is None:
            return None
        e = prev or Entity("goody", 0, 0, radius=16)
        e.x, e.y = _num(row[2]), _num(row[3])
        e.data = {"type": row[1]}
        return e

    def ezt(row, prev):
        if len(row) != 3:
            return None
        e = prev or Entity("ezt", 0, 0, radius=14)
        e.x, e.y = _num(row[1]), _num(row[2])
        return e

    def helper(row, prev):
        if len(row) != 8 or _str(row[1], {"drone", "mine"}) is None or not safe_name(_str(row[2], default="")):
            return None
        e = prev or Entity(row[1], 0, 0)
        e.kind = row[1]
        e.x, e.y, e.angle, e.age = _num(row[3]), _num(row[4]), _num(row[5]), _num(row[6], 0, 1e6)
        e.data = {"sprite": row[2], "kind": _str(row[7], set(MINE_ORDER), "mine")}
        return e

    def effect(row, prev):
        if len(row) != 11 or _str(row[1], {"fx", "flash"}) is None:
            return None
        sprite, seq = _str(row[2], default=""), _str(row[3], default="")
        if not safe_name(sprite) or (seq and not safe_name(seq)):
            return None
        e = prev or Entity(row[1], 0, 0)
        e.kind = row[1]
        e.x, e.y, e.angle = _num(row[4]), _num(row[5]), _num(row[6])
        e.age, e.life = _num(row[7], 0, 1e6), _num(row[8], 0, 1e6)
        e.data = {"sprite": sprite, "seq": seq, "follow": bool(row[9]), "pid": _int(row[10], -1, 99, -1)}
        return e

    w.enemies = _sync(w.enemies, _list(snap, "e"), enemy)
    w.shots = _sync(w.shots, _list(snap, "s"), shot)
    w.debris = _sync(w.debris, _list(snap, "d"), rock)
    w.goodies = _sync(w.goodies, _list(snap, "g"), goody)
    w.ezts = _sync(w.ezts, _list(snap, "z"), ezt)
    w.helpers = _sync(w.helpers, _list(snap, "h"), helper)
    w.fx = _sync(w.fx, _list(snap, "f"), effect)
    gate = snap.get("gate")
    if isinstance(gate, list) and len(gate) == 3:
        if w.gate is None:
            w.gate = Entity("gate", 0, 0, radius=60)
        w.gate.x, w.gate.y, w.gate.age = _num(gate[0]), _num(gate[1]), _num(gate[2], 0, 1e6)
    else:
        w.gate = None

    sounds = []
    for row in _list(snap, "snd", 64):
        if isinstance(row, list) and len(row) == 3 and isinstance(row[0], str):
            name = row[0][3:] if row[0].startswith("VO:") else row[0]
            if safe_name(name):
                sounds.append((row[0], None if row[1] is None else _num(row[1]),
                               None if row[2] is None else _num(row[2])))
    vfx = []
    for row in _list(snap, "vfx", 256):
        if isinstance(row, list) and len(row) == 4 and row[0] in VFX_KINDS:
            extra = row[3] if isinstance(row[3], (int, float)) and not isinstance(row[3], bool) else (
                row[3][:32] if isinstance(row[3], str) else None)
            if isinstance(extra, float) and not math.isfinite(extra):
                extra = None
            vfx.append((row[0], _num(row[1]), _num(row[2]), extra))
    return sounds, vfx


# ---------------------------------------------------------------- anfitrión


class Host:
    """Crea la sala, acepta jugadores, recoge sus teclas y les envía el estado del mundo."""

    def __init__(self, name: str, ship: str, port: int = TCP_PORT, announce: bool = True,
                 discovery_port: int = DISCOVERY_PORT):
        self.name = clean_name(name)
        self.port = port
        self.code = new_code()                               # código de sala: evita intrusos en la LAN
        self._fails: dict[str, list[float]] = {}             # IP -> momentos de los intentos fallidos
        self._blocked: dict[str, float] = {}                 # IP -> hasta cuándo está bloqueada
        self.state = "lobby"
        self.players = {0: {"pid": 0, "name": self.name, "ship": ship if ship in SHIPS else "t77", "conn": None}}
        self.pending: list[Connection] = []
        self.inputs: dict[int, Input] = {}
        self._oneshots: dict[int, dict] = {}
        self.seq = 0
        self._last_snap = 0.0
        self._last_announce = 0.0
        self._sounds: list = []
        self._vfx: list = []
        self.messages: list[str] = []                       # avisos para la pantalla ("Ana se ha unido")
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("", port))
        self.listener.listen(8)
        self.listener.setblocking(False)
        self.port = self.listener.getsockname()[1]          # con port=0 el sistema elige uno libre
        self.discovery_port = discovery_port
        self.udp = None
        if announce:
            try:
                self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                self.udp.setblocking(False)
            except OSError:
                self.udp = None

    # -------------------------------------------------- red
    def poll(self):
        now = time.monotonic()
        self._accept()
        for c in list(self.pending):
            for msg in c.receive():
                self._hello(c, msg)
                break
            if c in self.pending and (c.closed or now - c.born > HELLO_TIMEOUT):
                c.close("no se ha presentado")
                self.pending.remove(c)
        for pid, pl in list(self.players.items()):
            c = pl["conn"]
            if c is None:
                continue
            for msg in c.receive():
                self._message(pid, msg)
            c.flush()
            if c.closed or now - c.last_heard > SILENCE_TIMEOUT:
                c.close("sin respuesta")
                self._drop(pid)
        if now - self._last_announce > 1.0:
            self._last_announce = now
            self._announce()

    def _accept(self):
        while True:
            try:
                sock, addr = self.listener.accept()
            except (BlockingIOError, InterruptedError):
                return
            except OSError:
                return
            ip = addr[0] if isinstance(addr, tuple) and addr else ""
            if len(self.pending) >= 8 or self.is_blocked(ip):
                sock.close()
                continue
            c = Connection(sock, addr)
            c.nonce = secrets.token_hex(16)                  # reto de un solo uso para esta conexión
            c.send({"t": "challenge", "g": GAME_ID, "v": PROTOCOL, "nonce": c.nonce})
            c.flush()
            self.pending.append(c)

    def is_blocked(self, ip: str) -> bool:
        until = self._blocked.get(ip)
        if until is None:
            return False
        if time.monotonic() >= until:
            del self._blocked[ip]
            return False
        return True

    def _failed(self, ip: str):
        now = time.monotonic()
        fails = [t for t in self._fails.get(ip, []) if now - t < FAIL_WINDOW] + [now]
        self._fails[ip] = fails
        if len(fails) >= MAX_FAILS:
            self._blocked[ip] = now + BLOCK_TIME
            self._fails.pop(ip, None)
            self.messages.append("Demasiados códigos erróneos desde otro equipo: bloqueado 1 minuto")
        if len(self._fails) > 256:                           # no crecer sin límite con IPs falsas
            self._fails.clear()

    def _hello(self, c: Connection, msg: dict):
        self.pending.remove(c)

        def reject(why):
            c.send({"t": "reject", "why": why})
            c.flush()
            c.close(why)

        if msg.get("t") != "hello" or msg.get("g") != GAME_ID:
            return reject("no es Swarm Python")
        if msg.get("v") != PROTOCOL:
            return reject("versión distinta del juego")
        expected = code_proof(self.code, getattr(c, "nonce", ""))
        if not hmac.compare_digest(str(msg.get("proof", ""))[:64], expected):
            ip = c.addr[0] if isinstance(c.addr, tuple) and c.addr else ""
            self._failed(ip)
            return reject("código de sala incorrecto")
        if self.state != "lobby":
            return reject("la partida ya ha empezado")
        free = [i for i in range(MAX_PLAYERS) if i not in self.players]
        if not free:
            return reject("la sala está llena")
        pid = free[0]
        ship = msg.get("ship") if msg.get("ship") in SHIPS else "t77"
        self.players[pid] = {"pid": pid, "name": clean_name(msg.get("name")), "ship": ship, "conn": c}
        c.send({"t": "welcome", "pid": pid, "host": self.name})
        self.messages.append(f"{self.players[pid]['name']} se ha unido")
        self.broadcast_lobby()

    def _message(self, pid: int, msg: dict):
        t = msg.get("t")
        if t == "in" and self.state == "playing":
            inp = input_from_wire(msg.get("i"))
            one = self._oneshots.setdefault(pid, {})
            if inp.select:
                one["select"] = inp.select
            if inp.cycle_gun:
                one["cycle_gun"] = inp.cycle_gun
            if inp.cycle_mine:
                one["cycle_mine"] = 1
            self.inputs[pid] = inp
        elif t == "ship" and self.state == "lobby" and msg.get("ship") in SHIPS:
            self.players[pid]["ship"] = msg["ship"]
            self.broadcast_lobby()
        elif t == "bye":
            self.players[pid]["conn"].close("ha salido")
            self._drop(pid)

    def _drop(self, pid: int):
        pl = self.players.pop(pid, None)
        self.inputs.pop(pid, None)
        if pl:
            self.messages.append(f"{pl['name']} se ha desconectado")
        if self.state == "lobby":
            self.broadcast_lobby()

    def _announce(self):
        if not self.udp:
            return
        data = json.dumps({"g": GAME_ID, "v": PROTOCOL, "name": self.name, "port": self.port,
                           "n": len(self.players), "max": MAX_PLAYERS, "state": self.state}).encode()
        for target in ("255.255.255.255", "127.0.0.1"):
            try:
                self.udp.sendto(data, (target, self.discovery_port))
            except OSError:
                pass

    def lobby(self) -> list[dict]:
        return [{"pid": p["pid"], "name": p["name"], "ship": p["ship"]} for p in sorted(self.players.values(),
                                                                                     key=lambda q: q["pid"])]

    def broadcast_lobby(self):
        self._send_all({"t": "lobby", "players": self.lobby()})

    def set_ship(self, ship: str):
        if ship in SHIPS:
            self.players[0]["ship"] = ship
            self.broadcast_lobby()

    def _send_all(self, msg: dict):
        for pl in self.players.values():
            if pl["conn"] is not None:
                pl["conn"].send(msg)

    def start(self, seed: int):
        self.state = "playing"
        self._send_all({"t": "start", "seed": seed, "players": self.lobby()})

    # -------------------------------------------------- partida
    def take_inputs(self) -> dict:
        """Teclas actuales de los jugadores remotos; las de una sola pulsación se entregan una vez."""
        out = {}
        for pid, inp in self.inputs.items():
            one = self._oneshots.pop(pid, {})
            out[pid] = Input(inp.left, inp.right, inp.thrust, inp.fire, inp.missile, inp.mine, inp.aim,
                             one.get("select"), one.get("cycle_gun", 0), one.get("cycle_mine", 0))
        return out

    def connected(self, pid: int) -> bool:
        return pid in self.players

    def queue_events(self, sounds: list, vfx: list):
        self._sounds += sounds
        self._vfx += vfx
        del self._sounds[:-64]
        del self._vfx[:-256]

    def send_snapshot(self, world, force=False):
        now = time.monotonic()
        if not force and now - self._last_snap < 1 / SNAPSHOT_HZ:
            return
        self._last_snap = now
        if not any(pl["conn"] for pl in self.players.values()):
            self._sounds, self._vfx = [], []
            return
        self.seq += 1
        snap = make_snapshot(world, self.seq, self._sounds, self._vfx)
        self._sounds, self._vfx = [], []
        self._send_all(snap)

    def close(self):
        self._send_all({"t": "bye"})
        for pl in self.players.values():
            if pl["conn"]:
                pl["conn"].flush()
                pl["conn"].close("sala cerrada")
        for c in self.pending:
            c.close()
        for s in (self.listener, self.udp):
            try:
                if s:
                    s.close()
            except OSError:
                pass


# ---------------------------------------------------------------- cliente


class Client:
    """Se une a una sala: manda sus teclas y recibe el estado del mundo."""

    def __init__(self, address: str, port: int, name: str, ship: str, code: str):
        self.address, self.port = address, port
        self.name = clean_name(name)
        self.ship = ship if ship in SHIPS else "t77"
        self.code = normalize_code(code)
        self._hello_sent = False
        self.state = "connecting"           # connecting / lobby / playing / closed
        self.reason = ""
        self.pid = None
        self.host_name = ""
        self.players: list[dict] = []
        self.seed = 0
        self.snapshot = None                # última instantánea recibida
        self.snap_time = 0.0
        self.snap_interval = 1 / SNAPSHOT_HZ
        self._started = time.monotonic()
        self._last_ping = 0.0
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setblocking(False)
        err = sock.connect_ex((address, port))
        self.conn = Connection(sock, (address, port))
        self._connected = err == 0
        # conexión en curso: EINPROGRESS (Linux, macOS) o WSAEWOULDBLOCK (Windows)
        if err not in (0, errno.EINPROGRESS, errno.EWOULDBLOCK, 10035):
            self.conn.close(f"no se puede conectar ({err})")
            self.state, self.reason = "closed", "no se puede conectar"

    def _check_connected(self):
        if self._connected or self.conn.closed:
            return
        err = self.conn.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
        if err:
            self.conn.close("no se puede conectar")
            return
        try:
            self.conn.sock.getpeername()
        except OSError:
            return                           # todavía conectando
        self._connected = True              # el saludo se manda al recibir el reto del anfitrión

    def poll(self) -> list[dict]:
        now = time.monotonic()
        if self.state == "closed":
            return []
        self._check_connected()
        if self.state == "connecting" and now - self._started > HELLO_TIMEOUT * 2:
            self.conn.close("no responde")
        msgs = self.conn.receive() if self._connected else []
        for msg in msgs:
            t = msg.get("t")
            if t == "challenge" and not self._hello_sent:
                if msg.get("v") != PROTOCOL:
                    self.reason = "versión distinta del juego"
                    self.conn.close(self.reason)
                    break
                nonce = msg.get("nonce")
                if not isinstance(nonce, str) or not _NONCE_RE.match(nonce):
                    self.conn.close("reto no válido")
                    break
                self._hello_sent = True
                self.conn.send({"t": "hello", "g": GAME_ID, "v": PROTOCOL, "name": self.name, "ship": self.ship,
                                "proof": code_proof(self.code, nonce)})
            elif t == "welcome":
                self.pid = _int(msg.get("pid"), 0, MAX_PLAYERS - 1)
                self.host_name = clean_name(msg.get("host"), "Anfitrión")
                self.state = "lobby"
            elif t == "lobby":
                self.players = self._players(msg.get("players"))
            elif t == "start" and self.state == "lobby":
                self.seed = _int(msg.get("seed"), 0, 2 ** 31)
                self.players = self._players(msg.get("players"))
                self.state = "playing"
            elif t == "snap" and self.state == "playing":
                if self.snapshot is not None:
                    self.snap_interval += (min(0.5, now - self.snap_time) - self.snap_interval) * 0.2
                self.snapshot = msg
                self.snap_time = now
            elif t == "reject":
                self.reason = _str(msg.get("why"), default="rechazado")
                self.conn.close(self.reason)
            elif t == "bye":
                self.reason = "el anfitrión ha cerrado la sala"
                self.conn.close(self.reason)
        if self._connected and now - self._last_ping > 1.0 and self.state == "lobby":
            self._last_ping = now
            self.conn.send({"t": "ping"})
        self.conn.flush()
        if self.state != "connecting" and now - self.conn.last_heard > SILENCE_TIMEOUT:
            self.conn.close("se ha perdido la conexión")
        if self.conn.closed:
            self.state = "closed"
            self.reason = self.reason or self.conn.reason or "conexión cerrada"
        return msgs

    @staticmethod
    def _players(v) -> list[dict]:
        out = []
        for p in v[:MAX_PLAYERS] if isinstance(v, list) else []:
            if isinstance(p, dict):
                out.append({"pid": _int(p.get("pid"), 0, MAX_PLAYERS - 1), "name": clean_name(p.get("name")),
                            "ship": p.get("ship") if p.get("ship") in SHIPS else "t77"})
        return out

    def take_snapshot(self):
        s, self.snapshot = self.snapshot, None
        return s

    def send_input(self, inp: Input):
        if self.state == "playing":
            self.conn.send({"t": "in", "i": input_to_wire(inp)})

    def set_ship(self, ship: str):
        if ship in SHIPS and self.state == "lobby":
            self.ship = ship
            self.conn.send({"t": "ship", "ship": ship})

    def close(self):
        if not self.conn.closed:
            self.conn.send({"t": "bye"})
            self.conn.flush()
            self.conn.close("has salido")
        self.state = "closed"


# ---------------------------------------------------------------- descubrimiento


class Discovery:
    """Escucha los anuncios de salas en la red local."""

    def __init__(self, port: int = DISCOVERY_PORT):
        self.hosts: dict = {}               # (ip, puerto) -> info
        self.error = ""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        try:
            self.sock.bind(("", port))
        except OSError as e:
            self.error = str(e)
        self.sock.setblocking(False)

    def poll(self) -> list[dict]:
        now = time.monotonic()
        while not self.error:
            try:
                data, addr = self.sock.recvfrom(MAX_DATAGRAM + 1)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                break
            if len(data) > MAX_DATAGRAM:
                continue
            try:
                info = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError):
                continue
            if not isinstance(info, dict) or info.get("g") != GAME_ID:
                continue
            port = _int(info.get("port"), 1024, 65535, TCP_PORT)
            self.hosts[(addr[0], port)] = {
                "ip": addr[0], "port": port, "name": clean_name(info.get("name"), "Sala"),
                "n": _int(info.get("n"), 0, MAX_PLAYERS), "max": MAX_PLAYERS,
                "state": _str(info.get("state"), {"lobby", "playing"}, "lobby"),
                "same_version": info.get("v") == PROTOCOL, "seen": now}
        for k in [k for k, h in self.hosts.items() if now - h["seen"] > 4]:
            del self.hosts[k]
        # la misma sala en este ordenador llega dos veces (difusión y 127.0.0.1): se muestra una
        real = {(h["name"], h["port"]) for h in self.hosts.values() if h["ip"] != "127.0.0.1"}
        shown = [h for h in self.hosts.values() if h["ip"] != "127.0.0.1" or (h["name"], h["port"]) not in real]
        return sorted(shown, key=lambda h: (h["name"], h["ip"]))

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass
