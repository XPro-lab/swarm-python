"""Gráficos derivados de los originales: la nave enemiga Renegade.

    python tools/recursos/make_ship.py [carpeta_assets]

Cambia el tono (H) de cada píxel y conserva el brillo (V), para no perder el sombreado:

- Enemies/Renegade (+ Thrust): la T-77 en verde tóxico con cabina roja (nave enemiga).

Las naves modeladas desde cero (T66-X, T-88, nave nodriza), sus llamas (colocadas en sus
toberas) y los objetos nuevos se generan con tools/recursos/model3d.py.
"""
from __future__ import annotations

import os
import shutil
import sys

import numpy as np
from PIL import Image


def _hsv(img):
    rgba = np.asarray(img.convert("RGBA")).copy()
    hsv = np.asarray(Image.fromarray(rgba[..., :3]).convert("HSV")).astype(np.float32)
    return rgba[..., 3].copy(), hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255


def _pack(alpha, h, s, v):
    hsv2 = np.stack([h / 360 * 255, s * 255, v * 255], -1).round().clip(0, 255).astype(np.uint8)
    rgb = np.asarray(Image.fromarray(hsv2, "HSV").convert("RGB"))
    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA")


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def colorize_hull(img: Image.Image, hull_hue=352, hull_sat=0.68, glass_hue=44) -> Image.Image:
    """Repinta el casco con un tono y una saturación FIJOS.

    El sombreado de la T-77 cambia la saturación del bronce según hacia dónde mire la nave
    (en unas direcciones el casco sale casi gris). Si la saturación nueva dependiera de la
    original, cada dirección saldría de un rojo distinto. Aquí todo el casco recibe la misma
    saturación y solo se conserva el brillo (V), que es donde está el sombreado: así el color
    es igual en las 32 direcciones. Los brillos muy fuertes pierden algo de color (reflejos) y
    los metales grises reciben un tinte suave en vez de quedarse grises.
    """
    alpha, h, s, v = _hsv(img)
    glass = (h > 160) & (h < 260) & (s > 0.2)                  # cabina cian
    hs, ss, vs = h.copy(), s.copy(), v.copy()
    # casco: tono y saturación fijos; los grises (trims) con menos color, sin saltos bruscos
    metal = _smooth(s, 0.05, 0.14)                              # 0 = gris, 1 = bronce
    target = hull_sat * (0.35 + 0.65 * metal)
    target *= 1 - 0.8 * _smooth(v, 0.80, 1.0)                   # reflejos casi blancos
    target *= _smooth(v, 0.02, 0.12)                            # negros: siguen negros
    hs[~glass] = hull_hue
    ss[~glass] = target[~glass]
    vs[~glass] = np.clip(v[~glass] * 0.95, 0, 1)
    # cabina: dorada, con saturación también fija
    hs[glass] = glass_hue
    ss[glass] = np.clip(0.85 * (1 - 0.5 * _smooth(v[glass], 0.85, 1.0)), 0, 1)
    vs[glass] = np.clip(v[glass] * 1.1, 0, 1)
    return _pack(alpha, hs, ss, vs)


def recolor(img: Image.Image, rules) -> Image.Image:
    """Cambio de tono por rangos (para la llama). rules: (h_min, h_max, s_min, nuevo_h, factor_s, suma_s, factor_v)."""
    alpha, h, s, v = _hsv(img)
    out_h, out_s, out_v = h.copy(), s.copy(), v.copy()
    done = np.zeros(h.shape, bool)
    for h0, h1, smin, nh, fs, ads, fv in rules:
        m = ~done & (s >= smin) & (((h >= h0) & (h <= h1)) if h0 <= h1 else ((h >= h0) | (h <= h1)))
        out_h[m] = nh
        out_s[m] = np.clip(s[m] * fs + ads, 0, 1)
        out_v[m] = np.clip(v[m] * fv, 0, 1)
        done |= m
    return _pack(alpha, out_h, out_s, out_v)


GREEN_FLAME = [(0, 75, 0.05, 105, 1.0, 0.0, 1.0), (300, 360, 0.05, 105, 1.0, 0.0, 1.0)]

# nave enemiga del modo oleadas
JOBS = [("Player/Ship", "Enemies/Renegade", lambda im: colorize_hull(im, hull_hue=96, hull_sat=0.62, glass_hue=2)),
        ("Player/Ship Thrust", "Enemies/Renegade Thrust", lambda im: recolor(im, GREEN_FLAME))]


def main(assets="assets"):
    root = os.path.join(assets, "sprites")
    for src, dst, paint in JOBS:
        img = Image.open(os.path.join(root, src + ".png"))
        paint(img).save(os.path.join(root, dst + ".png"), optimize=True)
        shutil.copy(os.path.join(root, src + ".json"), os.path.join(root, dst + ".json"))
        print("creado", dst)


if __name__ == "__main__":
    main(*sys.argv[1:])
