"""Multijugador LAN: anfitrión y cliente reales por 127.0.0.1 (sin ventana)."""
import json
import socket
import time

import pytest

from swarm import net
from swarm.level import endless_level
from swarm.sim import Input, World


def pump(host, *clients, until=lambda: False, secs=3.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        host.poll()
        for c in clients:
            c.poll()
        if until():
            return True
        time.sleep(0.005)
    return until()


@pytest.fixture
def host():
    h = net.Host("Ana", "t77", port=0, announce=False)
    yield h
    h.close()


def test_unirse_jugar_y_sincronizar(host):
    c = net.Client("127.0.0.1", host.port, "Bea", "t66x", host.code)
    assert pump(host, c, until=lambda: c.state == "lobby" and len(c.players) == 2)
    assert c.pid == 1 and c.players[1] == {"pid": 1, "name": "Bea", "ship": "t66x"}
    c.set_ship("t77")
    assert pump(host, c, until=lambda: host.players[1]["ship"] == "t77")
    # empezar: el anfitrión simula con los dos jugadores
    host.start(seed=7)
    assert pump(host, c, until=lambda: c.state == "playing")
    w = World(endless_level(), seed=7, options={"players": host.lobby()})
    c.send_input(Input(thrust=True, fire=True, select="red_laser"))
    assert pump(host, c, until=lambda: 1 in host.inputs)
    inputs = host.take_inputs()
    assert inputs[1].thrust and inputs[1].fire and inputs[1].select == "red_laser"
    assert host.take_inputs()[1].select is None              # una sola pulsación: se entrega una vez
    for _ in range(60):
        w.update_multi(1 / 120, inputs)
    host.queue_events(w.sounds, w.vfx)
    host.send_snapshot(w, force=True)
    assert pump(host, c, until=lambda: c.snapshot is not None)
    # el cliente reconstruye el mundo a partir de la instantánea
    cw = World(endless_level(), seed=1, options={"players": c.players})
    sounds, vfx = net.apply_snapshot(cw, c.take_snapshot(), c.pid)
    assert cw.me.pid == 1 and cw.me.name == "Bea" and len(cw.pilots) == 2
    assert abs(cw.me.ship.x - w.pilots[1].ship.x) < 0.2
    assert len(cw.debris) == len(w.debris) and len(cw.shots) == len(w.shots)
    c.close()


def test_codigo_incorrecto_rechazado(host):
    c = net.Client("127.0.0.1", host.port, "Intruso", "t77", "0000" if host.code != "0000" else "1111")
    assert pump(host, c, until=lambda: c.state == "closed")
    assert "código" in c.reason and len(host.players) == 1


def test_sala_llena_y_partida_empezada(host):
    clients = [net.Client("127.0.0.1", host.port, f"J{i}", "t77", host.code) for i in range(3)]
    assert pump(host, *clients, until=lambda: all(c.state == "lobby" for c in clients))
    extra = net.Client("127.0.0.1", host.port, "Quinto", "t77", host.code)
    assert pump(host, extra, *clients, until=lambda: extra.state == "closed")
    assert "llena" in extra.reason


def test_mensajes_maliciosos_cierran_la_conexion(host):
    s = socket.create_connection(("127.0.0.1", host.port))
    s.sendall((net.MAX_MSG + 1).to_bytes(4, "big") + b"x" * 100)        # mensaje gigante
    pump(host, secs=0.3)
    s2 = socket.create_connection(("127.0.0.1", host.port))
    s2.sendall((5).to_bytes(4, "big") + b"\xff\xfe{{{")                 # basura
    pump(host, secs=0.3)
    assert len(host.players) == 1 and not host.pending
    s.close(); s2.close()


def test_entradas_remotas_se_validan():
    assert net.input_from_wire("hola") == Input()
    inp = net.input_from_wire([255, float("inf"), "../../x", 99, "a"])
    assert inp.aim is None and inp.select is None and inp.cycle_gun == 1 and inp.cycle_mine == 0
    ok = net.input_from_wire(net.input_to_wire(Input(left=True, mine=True, aim=-30.0, cycle_gun=-1)))
    assert ok.left and ok.mine and ok.aim == 330.0 and ok.cycle_gun == -1


def test_instantanea_manipulada_no_rompe_el_cliente():
    w = World(endless_level(), seed=1, options={"players": [{"pid": 0, "name": "A", "ship": "t77"}]})
    bad = {"t": "snap", "time": "x", "w": [1, 2, "hack", 3, "?", float("nan"), -5, 0],
           "p": [[0, "A" * 500, "nave_falsa", 1e300, 5, 0, 0, 0, -9, 0, 0, 0, 0, "bomba", ["x"], [1, 2, 3],
                  "y", [1, 1], "z", -3, -1, 0, 0, [float("inf"), -4, "x"]]],
           "e": [[1, "dios", 0, 0, 0, 0, 0, 0, 0, 1, 0, 0], [2, "scout", 5, 5, 0, 0, 0, 0, 0, 0.5, 0, 0]],
           "s": [[3, "pshot", 0, 0, 0, "../../../etc/passwd", "", 0]],
           "snd": [["../secreto", 0, 0], ["FireOrig", 1, 2]], "vfx": [["borrar_todo", 0, 0, 0], ["spark", 1, 1, "x"]]}
    sounds, vfx = net.apply_snapshot(w, bad, 0)
    p = w.pilots[0]
    assert p.ship_type == "t77" and len(p.name) <= net.NAME_LEN and p.weapon == "default" and p.lives == 0
    assert abs(p.ship.x) <= 1e7 and w.state == "playing"
    assert all(0 <= v <= 1000 for v in p.power.values())
    assert [e.data["type"] for e in w.enemies] == ["scout"] and w.shots == []
    assert sounds == [("FireOrig", 1, 2)] and [v[0] for v in vfx] == ["spark"]


def test_descubrimiento_en_la_red_local():
    disc = net.Discovery(port=0)
    port = disc.sock.getsockname()[1]
    h = net.Host("Sala de Ana", "t77", port=0, discovery_port=port)
    try:
        found = []
        end = time.monotonic() + 3
        while time.monotonic() < end and not found:
            h.poll()
            found = disc.poll()
            time.sleep(0.02)
        assert found and found[0]["name"] == "Sala de Ana" and found[0]["port"] == h.port
        # un anuncio falso o enorme se ignora
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.sendto(json.dumps({"g": "otro-juego"}).encode(), ("127.0.0.1", port))
        s.sendto(b"x" * 5000, ("127.0.0.1", port))
        s.close()
        time.sleep(0.05)
        assert len(disc.poll()) == 1
    finally:
        h.close()
        disc.close()
