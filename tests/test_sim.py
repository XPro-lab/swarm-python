"""Pruebas unitarias de la simulación (sin ventana)."""
import math

import pytest

from swarm.core.sim import (ENEMIES, Entity, Input, P, WORLD_H, WORLD_W, World, delta, dist, vec, wrap_delta)

DT = 1 / 120


def run(w, secs, inp=None):
    for _ in range(int(secs / DT)):
        w.update(DT, inp or Input())


def empty_world(make_world, number=1):
    """Mundo sin enemigos ni objetos para probar mecánicas aisladas."""
    w = make_world(number)
    w.enemies.clear(); w.debris.clear(); w.goodies.clear(); w.ezts.clear(); w.gate = None
    w.level.waves[0].guys_per_minute = 0
    w.invuln = 0
    return w


def test_wrap_delta():
    assert wrap_delta(10, 100) == 10
    assert wrap_delta(90, 100) == -10
    assert delta(5, 5, WORLD_W - 5, 5)[0] == -10


def test_inercia_y_rozamiento(make_world):
    w = empty_world(make_world)
    run(w, 0.5, Input(thrust=True))
    v1 = math.hypot(w.ship.vx, w.ship.vy)
    assert v1 > 100
    run(w, 1.0)
    v2 = math.hypot(w.ship.vx, w.ship.vy)
    assert 0 < v2 < v1                                # sigue moviéndose, pero frena poco a poco


def test_velocidad_maxima(make_world):
    w = empty_world(make_world)
    run(w, 5, Input(thrust=True))
    assert math.hypot(w.ship.vx, w.ship.vy) <= P["max_speed"] + 1e-6


def test_mundo_da_la_vuelta(make_world):
    w = empty_world(make_world)
    w.ship.x, w.ship.vx = WORLD_W - 1, 300
    run(w, 0.1)
    assert w.ship.x < 100


def test_escudo_absorbe_y_luego_muere(make_world):
    w = empty_world(make_world)
    lives = w.lives
    w.damage_player(40)
    assert w.shield == pytest.approx(P["shield_start"] - 40) and w.lives == lives
    w.damage_player(1000)
    assert w.lives == lives - 1 and w.respawn > 0
    run(w, P["respawn_time"] + 0.1)
    assert w.shield == P["shield_max"] and w.invuln > 0


def test_nave_indestructible(make_world):
    w = empty_world(make_world)
    w.options["indestructible"] = True
    w.damage_player(10_000)
    assert w.lives == P["lives"] and w.shield == 0 and w.respawn <= 0


def test_game_over(make_world):
    w = empty_world(make_world)
    w.lives = 0
    w.damage_player(10_000)
    assert w.state == "lost"


def test_disparo_destruye_enemigo(make_world):
    w = empty_world(make_world)
    w.ship.angle = 0
    w._spawn_enemy("scout", instant=True)
    e = w.enemies[0]
    e.x, e.y = w.ship.x + 120, w.ship.y
    ENEMIES["scout"]["speed"], old = 0, ENEMIES["scout"]["speed"]
    try:
        run(w, 1.0, Input(fire=True))
    finally:
        ENEMIES["scout"]["speed"] = old
    assert w.kills == 1 and w.score >= ENEMIES["scout"]["score"]


def test_asteroide_se_parte(make_world):
    w = empty_world(make_world)
    rock = w._add_debris("Rock 1", 100, 100, 0, 0)
    w._damage_debris(rock, 999)
    w.debris = [d for d in w.debris if not d.dead]
    assert sorted(d.data["name"] for d in w.debris) == ["Rock 4", "Rock 5"]


def test_harvester_roba_ezt_y_lo_suelta(make_world):
    w = empty_world(make_world)
    z = Entity("ezt", w.ship.x + 600, w.ship.y, radius=14)
    w.ezts.append(z)
    w._spawn_enemy("harvester", instant=True)
    h = w.enemies[0]
    h.x, h.y = z.x - 60, z.y
    run(w, 3)
    assert h.data.get("carrying") and not w.ezts
    w._damage_enemy(h, 999)
    assert len(w.ezts) == 1                           # al morir suelta el EZT


def test_seed_layer_no_se_mueve(make_world):
    w = empty_world(make_world)
    w._spawn_enemy("seed_layer", instant=True)
    e = w.enemies[0]
    x, y = e.x, e.y
    run(w, 2)
    assert dist(e, Entity("p", x, y)) < 1


def test_clag_bot_kamikaze(make_world):
    w = empty_world(make_world)
    w._spawn_enemy("clag_bot", instant=True)
    e = w.enemies[0]
    e.x, e.y = w.ship.x + 200, w.ship.y
    shield = w.shield
    run(w, 2)
    assert not w.enemies and w.shield < shield        # se estrella y explota


def test_recoger_ezt_abre_portal_y_ganar(make_world):
    w = make_world(1)
    w.enemies.clear()
    w.level.waves[0].guys_per_minute = 0
    for z in list(w.ezts):
        w.ship.x, w.ship.y = z.x, z.y
        w.update(DT, Input())
    w.update(DT, Input())
    assert w.ezt_collected == 4 and w.gate is not None
    w.ship.x, w.ship.y = w.gate.x, w.gate.y
    w.update(DT, Input())
    assert w.state == "won" and w.tally["ezt"] == 4


def test_misil_teledirigido(make_world):
    w = empty_world(make_world)
    w._pickup(Entity("goody", 0, 0, data={"type": "red_missile"}))
    w._spawn_enemy("clag_bot", instant=True)
    e = w.enemies[0]
    e.x, e.y = w.ship.x, w.ship.y - 300               # el misil sale hacia la derecha
    ENEMIES["clag_bot"]["speed"], old = 0, ENEMIES["clag_bot"]["speed"]
    try:
        w.ship.angle = 0
        w.update(DT, Input(missile=True))
        run(w, 2)
    finally:
        ENEMIES["clag_bot"]["speed"] = old
    assert e.hp < ENEMIES["clag_bot"]["hp"]


def test_mina_electrica_aturde(make_world):
    w = empty_world(make_world)
    w._pickup(Entity("goody", 0, 0, data={"type": "electro_mine"}))
    w.update(DT, Input(mine=True))
    mine = w.helpers[0]
    w._spawn_enemy("defense_drone", instant=True)
    e = w.enemies[0]
    e.x, e.y = mine.x + 5, mine.y
    mine.age = 1
    w.update(DT, Input())
    assert e.dead or e.data["stun"] > 0


def test_maza_mantiene_la_cadena(make_world, levels):
    num = next(n for n, l in levels.items() if l.has_mace)
    w = empty_world(make_world, num)
    assert w.mace is not None
    run(w, 3, Input(thrust=True, left=True))
    m = w.mace
    for i in range(m.n):
        assert math.dist(m.pts[i], m.pts[i + 1]) == pytest.approx(m.seg, rel=0.15)


def test_oleadas_generan_enemigos(make_world):
    w = make_world(3)
    w.enemies.clear()
    run(w, 5)
    assert 0 < len(w.enemies) <= w.level.wave_at(w.t).max_bad_guys


def test_indicadores(make_world):
    w = make_world(1)
    assert w.nearest_objective() in w.ezts


# ---------------------------------------------------------------- versión 2

def test_dispara_por_los_dos_canones(make_world):
    w = empty_world(make_world)
    w.ship.angle = -90                                # mirando hacia arriba
    w._fire()
    xs = sorted(round(wrap_delta(sh.x - w.ship.x, WORLD_W)) for sh in w.shots)
    assert len(w.shots) == 2 and xs == [-21, 21]      # un disparo por cada cañón, a ±21 px


def test_inventario_y_cambio_de_arma(make_world):
    w = empty_world(make_world)
    for t in ("red_laser", "spread_gun", "red_missile"):
        w._pickup(Entity("goody", 0, 0, data={"type": t}))
    assert w.guns == {"default", "red_laser", "spread_gun"}
    assert w.owned_weapons() == ["default", "red_laser", "spread_gun", "red_missile"]
    w.select("red_laser")
    assert w.weapon == "red_laser"
    w.cycle_gun(1)
    assert w.weapon == "spread_gun"
    w.cycle_gun(1)
    assert w.weapon == "red_missile" and w.current_gun == "spread_gun"
    w._fire()                                          # con un misil elegido, el disparo lanza misiles
    assert any(sh.kind == "missile" for sh in w.shots)


def test_se_pierden_las_armas_al_morir(make_world):
    w = empty_world(make_world)
    w._pickup(Entity("goody", 0, 0, data={"type": "quad_laser"}))
    w.damage_player(10_000)
    assert w.guns == {"default"} and w.weapon == "default"


def test_apuntar_con_raton(make_world):
    w = empty_world(make_world)
    w.ship.angle = 0
    run(w, 0.5, Input(aim=135))
    assert abs(((w.ship.angle - 135) + 180) % 360 - 180) < 1


def test_dificultad(make_world):
    from swarm.core.sim import DIFFICULTY
    easy = empty_world(make_world)
    hard = make_world(1, options={"difficulty": "insane"})
    hard.invuln = 0
    easy.damage_player(10)
    hard.damage_player(10)
    assert hard.shield < easy.shield
    hard._spawn_enemy("scout", instant=True)
    assert hard.enemies[-1].hp == pytest.approx(ENEMIES["scout"]["hp"] * DIFFICULTY["insane"]["hp"])


def test_kids_mode_nunca_explota(make_world):
    w = make_world(1, options={"difficulty": "kids"})
    w.invuln = 0
    w.damage_player(10_000)
    assert w.lives == P["lives"] and w.state == "playing"


def test_zona_de_pruebas():
    from swarm.core.level import sandbox_level
    w = World(sandbox_level(), seed=1)
    assert w.sandbox and w.level.number == -1 and w.level.kind == "sandbox"
    assert len(w.goodies) == len(World.SANDBOX_GOODIES)
    assert not w.enemies
    # recoger una mejora: reaparece a los pocos segundos
    g = w.goodies[0]
    w.ship.x, w.ship.y = g.x, g.y
    w.update(DT, Input())
    n = len(w.goodies)
    run(w, 5)
    assert len(w.goodies) == n                        # no reaparece encima de la nave
    w.ship.x += 300
    w.update(DT, Input())
    assert len(w.goodies) == n + 1
    # todas las armas, munición infinita
    w.sandbox_give_all()
    ammo = w.missile_stock["swarmer_missiles"]
    w.update(DT, Input(missile=True))
    assert w.missile_stock["swarmer_missiles"] == ammo
    # traer enemigos de cada tipo
    for _ in World.SANDBOX_ENEMIES:
        w.sandbox_spawn()
        w.sandbox_next_enemy()
    assert len({e.data["type"] for e in w.enemies}) == len(World.SANDBOX_ENEMIES)
    # la nave no explota y nunca se gana ni se pierde
    w.damage_player(10_000)
    run(w, 3)
    assert w.state == "playing" and w.lives == P["lives"]
    w.sandbox_toggle_mace()
    assert w.mace is not None
    w.sandbox_clear()
    assert not w.enemies


def test_avisos_visuales(make_world):
    w = empty_world(make_world)
    w._spawn_enemy("scout", instant=True)
    w._damage_enemy(w.enemies[0], 999)
    kinds = {v[0] for v in w.vfx}
    assert {"score", "gore"} <= kinds
    w.damage_player(10)
    assert any(v[0] == "hurt" for v in w.vfx)


def test_sonidos_con_posicion(make_world):
    w = empty_world(make_world)
    w._spawn_enemy("scout", instant=True)
    e = w.enemies[0]
    w._damage_enemy(e, 999)
    named = {n: (x, y) for n, x, y in w.sounds}
    assert named["EnemyDestroyed"] == (e.x, e.y)
    assert "EnemyDestroyed" in w.events                # compatibilidad con la lista de nombres


def test_naves_distintas(make_world):
    """La T66-X es más rápida, gira más y dispara más deprisa, pero tiene menos escudo."""
    from swarm.core.sim import SHIPS, ship_params
    assert set(SHIPS) >= {"t77", "t66x"}
    t77, t66x = ship_params("t77"), ship_params("t66x")
    assert t66x["max_speed"] > t77["max_speed"] and t66x["turn_speed"] > t77["turn_speed"]
    assert t66x["shield_max"] < t77["shield_max"]
    speeds, shots = {}, {}
    for ship in ("t77", "t66x"):
        w = make_world(1, options={"ship": ship})
        w.enemies.clear(); w.debris.clear(); w.level.waves[0].guys_per_minute = 0
        assert w.ship_type == ship and w.shield == ship_params(ship)["shield_start"]
        run(w, 5, Input(thrust=True))
        speeds[ship] = math.hypot(w.ship.vx, w.ship.vy)
        w.shots.clear()
        n = 0
        for _ in range(int(2 / DT)):
            before = len(w.shots)
            w.update(DT, Input(fire=True))
            n += max(0, len(w.shots) - before)
        shots[ship] = n
    assert speeds["t66x"] > speeds["t77"]
    assert shots["t66x"] > shots["t77"]
    assert make_world(1, options={"ship": "no_existe"}).ship_type == "t77"


def test_rendimiento_de_la_simulacion():
    """Objetivo de docs/ESTANDARES.md: un paso de física (1/120 s) muy por debajo de 2 ms.

    Aquí el límite es más holgado (5 ms) para que la prueba no falle en ordenadores lentos o
    en GitHub Actions; la medida precisa se hace con tools/bench.py.
    """
    import os
    import statistics
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import bench
    times = bench.bench_sim(levels=(45,), seconds=8.0)
    assert statistics.quantiles(times, n=20)[-1] < 5.0


# ---------------------------------------------------------------- nave y objetos nuevos
def test_t88_pesada(make_world):
    """La T-88 Titán es más lenta y menos ágil, pero tiene más escudo y recibe menos daño."""
    from swarm.core.sim import SHIPS, ship_params
    t77, t88 = ship_params("t77"), ship_params("t88")
    assert t88["max_speed"] < t77["max_speed"] and t88["turn_speed"] < t77["turn_speed"]
    assert t88["shield_max"] > t77["shield_max"] and SHIPS["t88"]["damage_taken"] < 1
    assert len(SHIPS["t88"]["engines"]) == 4
    w = make_world(1, options={"ship": "t88"})
    w.invuln = 0
    w.damage_player(50)
    assert w.shield == pytest.approx(140 - 50 * 0.8 * w.diff["damage"])


def give(w, kind):
    w._add_goody(kind, w.ship.x, w.ship.y)
    w.update(DT, Input())


def test_canon_de_riel_atraviesa(make_world):
    w = empty_world(make_world)
    w.ship.angle = 0
    give(w, "railgun")
    assert "railgun" in w.guns and w.weapon == "railgun"
    ENEMIES["scout"]["speed"], old = 0, ENEMIES["scout"]["speed"]
    try:
        for dx in (110, 190, 270):              # tres enemigos en fila
            w._spawn_enemy("scout", instant=True)
            e = w.enemies[-1]
            e.x, e.y, e.hp = (w.ship.x + dx) % WORLD_W, w.ship.y, 2.5
        w.update(DT, Input(fire=True))
        run(w, 0.4)
    finally:
        ENEMIES["scout"]["speed"] = old
    assert w.kills == 3                           # un solo disparo los atraviesa a los tres


def test_bomba_nova(make_world):
    w = empty_world(make_world)
    for dx in (150, -200):
        w._spawn_enemy("scout", instant=True)
        e = w.enemies[-1]
        e.x, e.y = (w.ship.x + dx) % WORLD_W, w.ship.y
    w._spawn_enemy("scout", instant=True)
    far = w.enemies[-1]
    far.x, far.y = (w.ship.x + 1000) % WORLD_W, w.ship.y
    w.shots.append(Entity("eshot", w.ship.x + 60, w.ship.y, team="enemy", data={"sprite": "Scout Shot"}))
    give(w, "nova_bomb")
    assert w.kills == 2 and not far.dead
    assert not [s for s in w.shots if s.team == "enemy"]
    assert any(v[0] == "nova" for v in w.vfx)


def test_posquemador(make_world):
    speeds = {}
    for boost in (False, True):
        w = empty_world(make_world)
        if boost:
            give(w, "afterburner")
            assert w.power["afterburner"] > 9
        run(w, 4, Input(thrust=True))
        speeds[boost] = math.hypot(w.ship.vx, w.ship.vy)
    assert speeds[True] > speeds[False] * 1.2
    run(w, 7)
    assert w.power["afterburner"] == 0           # se acaba con el tiempo


def test_reflector_devuelve_los_disparos(make_world):
    w = empty_world(make_world)
    give(w, "reflector")
    shield = w.shield
    sh = Entity("eshot", w.ship.x + 30, w.ship.y, vx=-400, team="enemy", damage=10, data={"sprite": "Scout Shot"})
    w.shots.append(sh)
    run(w, 0.1)
    assert sh.team == "player" and sh.vx > 0 and w.shield == shield
    w.damage_player(50)
    assert w.shield == shield                     # mientras dura, no recibe daño


def test_iman_atrae_mejoras(make_world):
    w = empty_world(make_world)
    give(w, "magnet")
    w._add_goody("shield", (w.ship.x + 300) % WORLD_W, w.ship.y)
    w.ezts.append(Entity("ezt", w.ship.x, (w.ship.y + 280) % WORLD_H, radius=14))
    run(w, 1.5)
    assert not w.goodies and w.ezt_collected == 1


def test_objetos_nuevos_aparecen():
    """Una parte de las mejoras que aparecen son los objetos nuevos."""
    from swarm.core.level import endless_level
    w = World(endless_level(), seed=5)
    got = {w._roll_goody() for _ in range(400)}
    assert {"railgun", "nova_bomb", "afterburner", "reflector", "magnet"} <= got
    assert "shield" in got
