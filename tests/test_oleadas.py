"""Modo oleadas infinitas y varios jugadores en la misma simulación."""
from swarm.core.level import endless_level
from swarm.core.sim import ENEMIES, Input, World

DT = 1 / 120


def world(n=2, seed=3):
    players = [{"pid": i, "name": f"P{i}", "ship": "t66x" if i % 2 else "t77"} for i in range(n)]
    return World(endless_level(), seed=seed, options={"players": players})


def run(w, secs, inputs=None):
    for _ in range(int(secs / DT)):
        w.update_multi(DT, inputs or {})


def test_varios_pilotos_independientes():
    w = world(3)
    assert [p.pid for p in w.pilots] == [0, 1, 2]
    assert w.pilots[1].ship_type == "t66x" and w.pilots[1].shield == 70
    for p in w.pilots:
        p.invuln = 0
    w.cur = w.pilots[1]
    w.damage_player(30)
    assert w.pilots[1].shield == 40 and w.pilots[0].shield == 100
    # cada uno se mueve con su propia entrada
    run(w, 0.5, {0: Input(thrust=True), 2: Input(left=True)})
    assert abs(w.pilots[0].ship.vy) > 50 and abs(w.pilots[1].ship.vy) < 1
    assert w.pilots[2].ship.angle < -90


def test_puntos_para_quien_dispara():
    w = world(2)
    w.enemies.clear(); w.debris.clear()
    run(w, 0.1)
    w._spawn_enemy("scout", instant=True)
    e = w.enemies[-1]
    p1 = w.pilots[1].ship
    e.x, e.y, e.vx, e.vy = (p1.x + 120) % 2600, p1.y, 0, 0
    p1.angle = 0
    for _ in range(int(2 / DT)):
        e.vx = e.vy = 0
        w.update_multi(DT, {1: Input(fire=True)})
        if e.dead:
            break
    assert e.dead and w.pilots[1].kills == 1 and w.pilots[0].kills == 0
    assert w.pilots[1].score >= ENEMIES["scout"]["score"]


def test_las_oleadas_avanzan_y_crecen():
    w = world(1)
    run(w, 4.5)
    assert w.wave == 1 and w.wave_state == "fight"
    size1 = w.wave_size
    for _ in range(3):                       # se "gana" cada oleada quitando a los enemigos
        w.wave_to_spawn = 0
        w.enemies.clear()
        run(w, 0.1)
        assert w.wave_state == "pause"
        run(w, 8)
    assert w.wave == 4 and w.wave_size > size1


def test_nave_nodriza_y_naves_enemigas():
    w = world(2)
    w.wave = 4
    w.wave_state, w.wave_timer = "pause", 0.01
    run(w, 0.05)
    assert w.wave == 5
    mothers = [e for e in w.enemies if e.data["type"] == "mothership"]
    assert mothers, "cada 5 oleadas llega una nave nodriza"
    m = mothers[0]
    m.data["warp"] = 0
    m.data["launch_cd"] = 0.0
    for p in w.pilots:
        p.invuln = 99
    run(w, 1.0)
    assert any(e.data.get("parent") == m.id for e in w.enemies), "la nodriza suelta naves"
    # en oleadas altas aparecen naves enemigas (rogue)
    w.wave = 8
    kinds = {w._wave_kind() for _ in range(300)}
    assert "rogue" in kinds and "mothership" not in kinds


def test_caidos_vuelven_y_fin_cuando_caen_todos():
    w = world(2)
    run(w, 0.1)
    a, b = w.pilots
    for p in (a, b):
        p.invuln = 0
        p.lives = 0
    w.cur = a
    w.damage_player(500)
    assert a.out and w.state == "playing"          # queda el otro jugador
    w.wave_state, w.wave_to_spawn = "fight", 0
    w.enemies.clear()
    run(w, 0.1)                                    # oleada superada: el caído vuelve
    assert not a.out
    run(w, 2.0)
    for p in (a, b):
        p.invuln = 0
        p.respawn = 0
        p.lives = 0
        w.cur = p
        w.damage_player(500)
    assert w.state == "lost"
