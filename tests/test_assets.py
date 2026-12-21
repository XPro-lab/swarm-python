"""Todo lo que usa el código existe en assets/."""
import os

from swarm.core.config import CFG
from conftest import ASSETS


def sprite_exists(folder, name):
    return os.path.exists(os.path.join(ASSETS, "sprites", folder, name + ".png"))


def test_sprites_de_enemigos():
    for e in CFG["enemies"].values():
        assert sprite_exists("Enemies", e["sprite"]), e["sprite"]
        if "shot" in e:
            assert sprite_exists("Enemies", e["shot"]), e["shot"]


def test_sprites_de_armas():
    for w in CFG["weapons"].values():
        for k in ("sprite", "flash", "impact"):
            assert sprite_exists("Player", w[k]), w[k]
    for m in CFG["missiles"].values():
        assert sprite_exists("Player", m["sprite"]) and sprite_exists("Player", m["thrust"])


def test_nave_nodriza_modelada():
    """La nave nodriza se modela en 3D (tools/recursos/model3d.py): 32 direcciones, sin reutilizar gráficos."""
    import json
    with open(os.path.join(ASSETS, "sprites", "Enemies", "Mothership.json")) as f:
        frames = json.load(f)["frames"]
    assert len(frames) == 32 and frames[0]["r"] - frames[0]["l"] >= 150


def test_sprites_de_naves():
    """Cada nave elegible tiene su nave, su llama (mismos frames que la T-77) y su icono de vida."""
    import json
    for sid, sh in CFG["ships"].items():
        assert sprite_exists("Player", sh["sprite"]) and sprite_exists("Player", sh["thrust"]), sid
        assert sprite_exists("Interface", sh["life_icon"]), sid
        for name, orig in ((sh["sprite"], "Ship"), (sh["thrust"], "Ship Thrust")):
            with open(os.path.join(ASSETS, "sprites", "Player", name + ".json")) as f, \
                    open(os.path.join(ASSETS, "sprites", "Player", orig + ".json")) as g:
                assert len(json.load(f)["frames"]) == len(json.load(g)["frames"])


def test_sonidos_de_configuracion():
    names = [w["sound"] for w in CFG["weapons"].values()] + [m["sound"] for m in CFG["missiles"].values()]
    names += [m["explode"] for m in CFG["missiles"].values()] + [m["sound"] for m in CFG["mines"].values()]
    for n in names:
        assert os.path.exists(os.path.join(ASSETS, "Sounds", n + ".ogg")), n


def test_todos_los_graficos_convertidos():
    pngs = sum(len([f for f in fs if f.endswith(".png")]) for _, _, fs in os.walk(os.path.join(ASSETS, "sprites")))
    assert pngs >= 222                               # 221 originales + logo


def test_fuente_original():
    assert os.path.exists(os.path.join(ASSETS, "fonts", "swarm.ttf"))


def test_iconos():
    for f in ("icon.png", "icon.ico"):
        assert os.path.exists(os.path.join(ASSETS, f)), f


def test_color_de_la_t66x_igual_en_todas_las_direcciones():
    """El casco rojo de la T66-X debe tener el mismo tono y saturación en las 32 direcciones."""
    import json
    import pytest
    Image = pytest.importorskip("PIL.Image")
    np = pytest.importorskip("numpy")
    base = os.path.join(ASSETS, "sprites", "Player", "T66X")
    img = Image.open(base + ".png").convert("RGBA")
    with open(base + ".json") as f:
        frames = json.load(f)["frames"]
    sats = []
    for fr in frames:
        crop = img.crop((fr["l"], fr["t"], fr["r"], fr["b"]))
        a = np.asarray(crop)[..., 3] > 200
        hsv = np.asarray(crop.convert("RGB").convert("HSV")).astype(float) / 255
        h, s, v = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
        hull = a & (v > 0.15) & ((h > 330) | (h < 20))
        sats.append(s[hull].mean())
    assert max(sats) - min(sats) < 0.08, sats


def test_llamas_en_las_toberas():
    """Las llamas de las naves modeladas salen justo de sus toberas ("engines"), en todas las direcciones."""
    import json
    import math
    from PIL import Image
    for sid, sh in CFG["ships"].items():
        if "engines" not in sh:
            continue
        path = os.path.join(ASSETS, "sprites", "Player", sh["thrust"])
        img = Image.open(path + ".png").convert("RGBA")
        with open(path + ".json") as f:
            frames = json.load(f)["frames"]
        for d in range(0, 32, 4):
            fr = frames[d * 4]
            a = math.radians(d * 11.25)
            for ex, ey in sh["engines"]:
                # un poco por detrás de la tobera debe haber llama
                bx, by = ex - 4, ey
                x = bx * math.cos(a) - by * math.sin(a) - fr["ox"]
                y = bx * math.sin(a) + by * math.cos(a) - fr["oy"]
                near = [img.getpixel((fr["l"] + int(x) + i, fr["t"] + int(y) + j))[3]
                        for i in range(-2, 3) for j in range(-2, 3)
                        if 0 <= int(x) + i < fr["r"] - fr["l"] and 0 <= int(y) + j < fr["b"] - fr["t"]]
                assert near and max(near) > 60, (sid, d, ex, ey)


def test_objetos_nuevos():
    """Los 5 objetos nuevos tienen su gráfico animado (32 frames) y su icono."""
    import json
    for name in ("Railgun Goody", "Nova Bomb", "Afterburner", "Reflector", "Magnet"):
        assert sprite_exists("Goodies", name) and sprite_exists("Goodies", name + " Icon"), name
        with open(os.path.join(ASSETS, "sprites", "Goodies", name + ".json")) as f:
            assert len(json.load(f)["frames"]) == 32
    assert sprite_exists("Interface", "Railgun Select Icon") and sprite_exists("Player", "Rail Shot")
