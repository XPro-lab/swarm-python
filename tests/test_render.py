"""Prueba de dibujo con pygame real sin ventana (SDL en modo 'dummy').

Se salta automáticamente si pygame no está instalado.
"""
import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from conftest import ASSETS  # noqa: E402


@pytest.fixture
def game(tmp_path):
    from swarm.ui.game import Game
    g = Game(ASSETS, save_path=str(tmp_path / "save.json"))
    yield g
    pygame.quit()


def test_todas_las_pantallas(game):
    for sc in ["splash", "menu", "levels", "scores", "help", "options", "controls", "credits", "hangar"]:
        game.go(sc)
        game.draw()


def test_partida(game):
    game.start_level(3)
    for _ in range(240):
        game.update(1 / 60)
        game.draw()
    game.world._win()
    game.world.end_timer = 3
    game.draw()


def test_nivel_con_maza(game, levels):
    num = next(n for n, l in levels.items() if l.has_mace)
    game.start_level(num - 1)
    for _ in range(60):
        game.update(1 / 60)
        game.draw()


def test_zona_de_pruebas_y_raton(game):
    game.save.settings["control_scheme"] = "mouse"
    game.start_sandbox()
    for action in ("give", "spawn", "next", "mace", "harmless", "clear"):
        game.sandbox_action(action)
    for _ in range(60):
        game.update(1 / 60)
        game.draw()


def test_menu_con_raton(game):
    game.go("menu")
    game.draw()
    assert game.hot, "el menú debe tener zonas clicables"
    rect, ident = game.hot[0]
    game.on_click(rect.center)


def test_formatos_de_pantalla(game):
    from swarm.ui import render
    for fmt, size in (("wide", (1066, 600)), ("classic", (800, 600))):
        game.save.settings["display_format"] = fmt
        game.create_display()
        # Si la ventana no cabe en la pantalla se reduce manteniendo la proporción: el ancho lógico
        # del panorámico puede salir 1066,67 (16:9 a 600 de alto) en vez de 1066.
        assert render.SCREEN_H == size[1] and abs(render.SCREEN_W - size[0]) <= 1, (render.SCREEN_W, render.SCREEN_H)
        game.go("menu")
        game.draw()
        game.start_level(0)
        for _ in range(30):
            game.update(1 / 60)
            game.draw()


def test_opciones_de_pantalla(game):
    game.go("options")
    game.opt_page = "video"
    for i in range(len(game.OPTIONS) - 1):
        game.opt_i = i
        game.on_key(pygame.K_RIGHT, "")
        game.draw()


def test_pausa_con_opciones_e_idioma(game):
    from swarm.core import i18n
    game.start_level(0)
    game.update(1 / 60)
    game.set_paused(True)
    game.pause_choice(1)                       # Opciones desde la pausa
    assert game.scene == "options"
    game.save.settings["language"] = "en"
    game.apply_settings()
    game.draw()
    game.on_key(pygame.K_ESCAPE, "")
    assert game.scene == "play" and game.paused
    game.save.settings["language"] = "es"
    game.apply_settings()
    assert i18n.LANG == "es"


def test_selector_de_nivel(game):
    game.save.unlock(30)
    game.go("levels")
    game.level_i = 12
    game.draw()
    assert any(ident[0] == "page" for _, ident in game.hot)



def test_hangar_elegir_nave(game):
    """Jugar -> hangar -> elegir la T66-X -> la partida usa esa nave."""
    game.go("menu")
    game.menu_i = 0
    game.on_key(pygame.K_RETURN, "")
    assert game.scene == "hangar"
    game.draw()
    game.on_key(pygame.K_RIGHT, "")
    game.draw()
    game.on_key(pygame.K_RETURN, "")
    assert game.scene == "play" and game.world.ship_type == game.save.settings["ship"] == "t66x"
    for _ in range(30):
        game.update(1 / 60)
        game.draw()


def test_oleadas_solo(game):
    """Menú -> Oleadas y LAN -> Jugar solo: la partida avanza y se dibuja el HUD de oleadas."""
    game.go("menu")
    game.menu_i = [k for k, _ in __import__("swarm.ui.game", fromlist=["MENU"]).MENU].index("lan")
    game.on_key(pygame.K_RETURN, "")
    assert game.scene == "lan"
    game.draw()
    game.lan_i = 0
    game.on_key(pygame.K_RETURN, "")
    assert game.scene == "play" and game.mp == "solo" and game.world.endless
    for _ in range(330):                          # pasa la cuenta atrás y empieza la oleada 1
        game.update(1 / 60)
    game.draw()
    assert game.world.wave == 1


def test_partida_lan_con_un_cliente(game):
    """El juego como anfitrión y un cliente de red real conectado por 127.0.0.1."""
    import time
    from swarm.lan import net
    from swarm.core.level import endless_level
    from swarm.core.sim import World, Input
    game.go("lan")
    game.lan_i = 1
    game.on_key(pygame.K_RETURN, "")
    if game.scene != "lobby":
        pytest.skip("no se puede abrir el puerto de red en este equipo: " + game.lan_msg)
    c = net.Client("127.0.0.1", game.host.port, "Bea", "t66x", game.host.code)
    end = time.monotonic() + 3
    while time.monotonic() < end and len(game.host.players) < 2:
        game.update(1 / 60)
        c.poll()
        time.sleep(0.005)
    game.draw()
    assert len(game.host.players) == 2
    game.on_key(pygame.K_RETURN, "")              # Empezar
    assert game.scene == "play" and game.mp == "host" and len(game.world.pilots) == 2
    cw = World(endless_level(), seed=1, options={"players": [{"pid": 1, "name": "Bea", "ship": "t66x"}]})
    got = False
    end = time.monotonic() + 3
    while time.monotonic() < end and not got:
        c.poll()
        c.send_input(Input(thrust=True))
        game.update(1 / 60)
        game.draw()
        snap = c.take_snapshot()
        if snap:
            net.apply_snapshot(cw, snap, c.pid)
            got = True
        time.sleep(0.01)
    assert got and len(cw.pilots) == 2 and cw.me.name == "Bea"
    c.close()
    end = time.monotonic() + 3
    while time.monotonic() < end and len(game.world.pilots) > 1:
        game.update(1 / 60)
        time.sleep(0.01)
    assert len(game.world.pilots) == 1              # el que se va desaparece de la partida
    game.pause_choice(2)                            # abandonar
    assert game.mp is None and game.host is None


def test_menu_dos_ventanas(game):
    """Menú con el anillo original: ← → saltan entre la ventana izquierda y la derecha."""
    game.go("menu")
    game.menu_i = 1
    game.on_key(pygame.K_RIGHT, "")
    assert game.menu_i == game.MENU_SPLIT + 1
    game.on_key(pygame.K_LEFT, "")
    assert game.menu_i == 1
    game.draw()
    assert len(game.hot) >= 9
