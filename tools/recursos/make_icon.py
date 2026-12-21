"""Genera el icono de Swarm Python a partir del sprite original de la nave T-77.

Insignia circular oscura, anillo con el degradado azul -> amarillo de Python
(como el logo) y la nave en diagonal con su llama de propulsión.

Uso: python tools/recursos/make_icon.py assets
Crea assets/icon.png (256x256), assets/icon.ico (Windows, 16-256 px) y assets/icon.icns (macOS).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BLUE = np.array([0x37, 0x76, 0xAB], float)
YELLOW = np.array([0xFF, 0xD4, 0x3B], float)
SIZE = 1024                      # se dibuja grande y se reduce para suavizar


def frame(assets, sprite, index):
    folder = os.path.join(assets, "sprites", "Player")
    sheet = Image.open(os.path.join(folder, sprite + ".png")).convert("RGBA")
    info = json.load(open(os.path.join(folder, sprite + ".json")))["frames"][index]
    img = sheet.crop((info["l"], info["t"], info["r"], info["b"]))
    return img, info["ox"], info["oy"]


def make_icon(assets):
    S = SIZE
    yy, xx = np.mgrid[0:S, 0:S]
    cx = cy = S / 2
    r = np.hypot(xx - cx, yy - cy) / (S / 2)

    # fondo: círculo azul noche con un brillo arriba a la izquierda
    glow = np.clip(1 - np.hypot(xx - S * 0.38, yy - S * 0.32) / (S * 0.7), 0, 1)
    bg = np.dstack([8 + 40 * glow, 12 + 55 * glow, 32 + 95 * glow])
    # estrellas
    rng = np.random.default_rng(4)
    for _ in range(90):
        x, y = rng.integers(0, S, 2)
        bg[max(0, y - 2):y + 2, max(0, x - 2):x + 2] = 200 + rng.integers(0, 55)

    # anillo con el degradado de Python (azul arriba-izquierda, amarillo abajo-derecha)
    t = np.clip(((xx + yy) / (2 * S) - 0.25) / 0.5, 0, 1)
    t = t * t * (3 - 2 * t)
    ring_col = BLUE[None, None, :] * (1 - t[..., None]) + YELLOW[None, None, :] * t[..., None]
    ring = (r > 0.80) & (r <= 0.95)
    shade = 1.15 - 0.5 * np.clip((r - 0.80) / 0.15, 0, 1)            # bisel del anillo
    rgb = np.where(ring[..., None], ring_col * shade[..., None], bg)
    edge = (r > 0.95) & (r <= 0.985)
    rgb = np.where(edge[..., None], np.array([20, 22, 30], float), rgb)
    alpha = np.where(r <= 0.985, 255, 0)
    # antialias del borde exterior
    alpha = np.where((r > 0.975) & (r <= 0.985), (0.985 - r) / 0.01 * 255, alpha)
    img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")

    # nave apuntando hacia arriba a la derecha (frame 28 de 32 = 315 grados) con su llama
    d = 28
    ship, ox, oy = frame(assets, "Ship", d)
    thrust, tox, toy = frame(assets, "Ship Thrust", d * 4 + 1)
    scale = 11.0
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for img_part, px, py in ((thrust, tox, toy), (ship, ox, oy)):
        big = img_part.resize((int(img_part.width * scale), int(img_part.height * scale)), Image.LANCZOS)
        layer.alpha_composite(big, (int(cx + px * scale + 10), int(cy + py * scale + 25)))
    # halo de luz detrás de la nave para que destaque sobre el fondo oscuro
    halo = np.clip(1 - np.hypot(xx - cx, yy - cy) / (S * 0.36), 0, 1) ** 1.6
    halo_img = Image.fromarray(np.dstack([np.full((S, S), 150), np.full((S, S), 200), np.full((S, S), 255),
                                          halo * 150]).astype(np.uint8), "RGBA")
    img.alpha_composite(halo_img)
    # sombra suave bajo la nave
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 170), mask=layer.getchannel("A").filter(ImageFilter.GaussianBlur(18)))
    img.alpha_composite(shadow, (14, 20))
    img.alpha_composite(layer)
    # recortar lo que se salga del círculo interior
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse((S * 0.0075, S * 0.0075, S * 0.9925, S * 0.9925), fill=255)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(img, mask=mask)
    return out


def main(assets):
    icon = make_icon(assets)
    png = icon.resize((256, 256), Image.LANCZOS)
    png.save(os.path.join(assets, "icon.png"))
    png.save(os.path.join(assets, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                       (128, 128), (256, 256)])
    try:
        icon.resize((512, 512), Image.LANCZOS).save(os.path.join(assets, "icon.icns"))
    except (OSError, ValueError, KeyError):
        pass                      # algunas versiones de Pillow no escriben ICNS
    print("Iconos creados en", assets)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "assets")
