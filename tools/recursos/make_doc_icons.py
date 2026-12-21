"""Imágenes de la tabla de armas y objetos de la documentación (docs/img/armas/).

    python tools/recursos/make_doc_icons.py [carpeta_assets]

Usa los iconos originales del juego (Goodies/<x> Icon) y los de los objetos nuevos que
genera tools/recursos/model3d.py, ampliados x2 sin suavizar sobre un fondo oscuro, para que se vean
bien tanto en el tema claro como en el oscuro de GitHub.
"""
from __future__ import annotations

import json
import os
import sys

from PIL import Image, ImageDraw

SIZE = 84
ITEMS = {   # nombre del archivo -> (carpeta, sprite)
    "plasma": ("Player", "Ship"),            # el arma de serie: los cañones de la propia T-77
    "laser_rojo": ("Goodies", "Red Laser Icon"),
    "laser_cuadruple": ("Goodies", "Quad Laser Icon"), "dispersion": ("Goodies", "Spread Gun Icon"),
    "riel": ("Goodies", "Railgun Goody Icon"), "misil_rojo": ("Goodies", "Red Missile Icon"),
    "misil_azul": ("Goodies", "Blue Missile Icon"), "misil_enjambre": ("Goodies", "Swarmer Missiles Icon"),
    "mina": ("Goodies", "Mine Icon"), "mina_electrica": ("Goodies", "Electro Mine Icon"),
    "maza": ("Goodies", "Mace Ball Icon"), "dron": ("Goodies", "Companion Drone Icon"),
    "escudo": ("Goodies", "Shield Icon"), "vida": ("Goodies", "Extra Life Icon"),
    "nova": ("Goodies", "Nova Bomb Icon"), "posquemador": ("Goodies", "Afterburner Icon"),
    "reflector": ("Goodies", "Reflector Icon"), "iman": ("Goodies", "Magnet Icon"),
    "ezt": ("Goodies", "EZT Icon"),
}


def first_frame(root: str, folder: str, name: str) -> Image.Image:
    base = os.path.join(root, "sprites", folder, name)
    img = Image.open(base + ".png").convert("RGBA")
    with open(base + ".json") as f:
        frames = json.load(f)["frames"]
    fr = frames[24] if folder == "Player" and len(frames) == 32 else frames[0]   # naves: mirando arriba
    return img.crop((fr["l"], fr["t"], fr["r"], fr["b"]))


SHIPS = {"t77": "Ship", "t66x": "T66X", "t88": "T88"}      # docs/img/naves/


def tile(icon: Image.Image, size: int = SIZE) -> Image.Image:
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(out).rounded_rectangle((0, 0, size - 1, size - 1), 12, fill=(12, 16, 30, 255),
                                          outline=(60, 90, 140, 255), width=2)
    k = max(1, min(4, (size - 4) // max(icon.size)))
    big = icon.resize((icon.width * k, icon.height * k), Image.NEAREST)
    out.alpha_composite(big, ((size - big.width) // 2, (size - big.height) // 2))
    return out


def main(assets="assets", out="docs/img/armas"):
    os.makedirs(out, exist_ok=True)
    for slug, (folder, name) in ITEMS.items():
        tile(first_frame(assets, folder, name)).save(os.path.join(out, slug + ".png"), optimize=True)
    print(len(ITEMS), "imágenes en", out)
    ships = os.path.join(os.path.dirname(out), "naves")
    os.makedirs(ships, exist_ok=True)
    for slug, name in SHIPS.items():
        tile(first_frame(assets, "Player", name), 140).save(os.path.join(ships, slug + ".png"), optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
