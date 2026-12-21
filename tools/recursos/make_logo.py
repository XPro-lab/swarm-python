"""Genera el logo "SWARM / PYTHON" a partir del logo original de Swarm.

La palabra PYTHON se dibuja con trazos geométricos que imitan las letras de
SWARM (trazo grueso, esquinas redondeadas, textura metálica, bisel y contorno)
con los colores de Python: azul #3776AB que pasa a amarillo #FFD43B.

Uso: python make_logo.py <Swarm-Logo.png> <salida.png> [escala]
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

BLUE = np.array([0x37, 0x76, 0xAB], float)
YELLOW = np.array([0xFF, 0xD4, 0x3B], float)

# Letras en una caja de 1.25 x 1 (x hacia la derecha, y hacia abajo).
# Cada letra es una lista de polilíneas; R = radio de las esquinas redondeadas.
W, R = 1.25, 0.32
LETTERS = {
    "P": [[(0, 1), (0, 0), (W - R, 0), ("arc", W - R, R, R, -90, 0), (W, 0.55 - R),
           ("arc", W - R, 0.55 - R, R, 0, 90), (0, 0.55)]],
    "Y": [[(0, 0), (0, 0.55 - R), ("arc", R, 0.55 - R, R, 180, 90), (W, 0.55)],
          [(W, 0), (W, 1 - R), ("arc", W - R, 1 - R, R, 0, 90), (0.1, 1)]],
    "T": [[(-0.05, 0), (W + 0.05, 0)], [(W / 2, 0), (W / 2, 1)]],
    "H": [[(0, 0), (0, 1)], [(W, 0), (W, 1)], [(0, 0.5), (W, 0.5)]],
    "O": [[(R, 0), (W - R, 0), ("arc", W - R, R, R, -90, 0), (W, 1 - R), ("arc", W - R, 1 - R, R, 0, 90),
           (R, 1), ("arc", R, 1 - R, R, 90, 180), (0, R), ("arc", R, R, R, 180, 270)]],
    "N": [[(0, 1), (0, 0), (W, 1), (W, 0)]],
}


def _expand(poly):
    pts = []
    for p in poly:
        if p[0] == "arc":
            _, cx, cy, r, a0, a1 = p
            for t in np.linspace(a0, a1, 14):
                pts.append((cx + r * np.cos(np.radians(t)), cy + r * np.sin(np.radians(t))))
        else:
            pts.append(p)
    return pts


def render_word(word, height, stroke_ratio=0.2, gap=0.42):
    """Devuelve (máscara de letras, ancho) a 4x de resolución para suavizar bordes."""
    ss = 4
    h = height * ss
    sw = max(2, int(h * stroke_ratio))
    pad = sw
    unit = h - sw                      # alto útil (el trazo sobresale medio grosor)
    width = int(len(word) * (W * unit) + (len(word) - 1) * gap * unit + 2 * pad)
    mask = Image.new("L", (width, h + 2 * pad), 0)
    d = ImageDraw.Draw(mask)
    x0 = pad
    for ch in word:
        for poly in LETTERS[ch]:
            pts = [(x0 + x * unit, pad + sw / 2 + y * unit) for x, y in _expand(poly)]
            d.line(pts, fill=255, width=sw, joint="curve")
        x0 += (W + gap) * unit
    return mask, ss


def style(mask, ss, rng):
    """Aplica el acabado del logo original: textura, degradado, bisel, contorno y sombra."""
    w, h = mask.size
    m = np.array(mask, float) / 255
    # textura metálica jaspeada (ruido suavizado a dos escalas)
    n1 = np.array(Image.fromarray((rng.random((h // 6 + 1, w // 6 + 1)) * 255).astype(np.uint8))
                  .resize((w, h), Image.BICUBIC), float) / 255
    n2 = np.array(Image.fromarray((rng.random((h // 3 + 1, w // 3 + 1)) * 255).astype(np.uint8))
                  .resize((w, h), Image.BICUBIC), float) / 255
    tex = 0.78 + 0.4 * (n1 - 0.5) + 0.08 * (n2 - 0.5)
    # color: azul a la izquierda, amarillo a la derecha (transición suave en el centro)
    xs = np.linspace(0, 1, w)
    t = np.clip((xs - 0.3) / 0.4, 0, 1)
    t = t * t * (3 - 2 * t)
    base = BLUE[None, :] * (1 - t[:, None]) + YELLOW[None, :] * t[:, None]       # (w, 3)
    ys = np.linspace(0, 1, h)
    shade = 1.25 - 0.7 * ys                                                     # claro arriba
    rgb = base[None, :, :] * shade[:, None, None] * tex[:, :, None]
    # bisel: luz en el borde superior, sombra en el inferior
    blur = np.array(mask.filter(ImageFilter.GaussianBlur(ss * 1.2)), float) / 255
    gy = np.zeros_like(blur)
    gy[1:-1] = blur[2:] - blur[:-2]
    rgb += (np.clip(gy, 0, None) * 380)[:, :, None]
    rgb -= (np.clip(-gy, 0, None) * 260)[:, :, None]
    rgb = np.clip(rgb, 0, 255)
    letters = Image.fromarray(np.dstack([rgb, m * 255]).astype(np.uint8), "RGBA")
    # contorno oscuro como el original
    outline = mask.filter(ImageFilter.MaxFilter(ss * 2 + 1))
    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    out.paste((38, 36, 40, 255), mask=outline)
    out.alpha_composite(letters)
    out = out.resize((w // ss, h // ss), Image.LANCZOS)
    # sombra
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 150), mask=out.getchannel("A").filter(ImageFilter.GaussianBlur(2)))
    final = Image.new("RGBA", (out.width + 3, out.height + 3), (0, 0, 0, 0))
    final.alpha_composite(sh, (3, 3))
    final.alpha_composite(out, (0, 0))
    return final


def make_logo(swarm_png, scale=1.0, seed=3):
    rng = np.random.default_rng(seed)
    swarm = Image.open(swarm_png).convert("RGBA")
    swarm = swarm.resize((round(swarm.width * scale), round(swarm.height * scale)), Image.LANCZOS)
    mask, ss = render_word("PYTHON", round(24 * scale))
    python = style(mask, ss, rng)
    # PYTHON un poco más estrecho que SWARM, centrado debajo (como "GOLD" en Swarm Gold)
    target_w = int(swarm.width * 0.78)
    if python.width > target_w:
        python = python.resize((target_w, round(python.height * target_w / python.width)), Image.LANCZOS)
    W_, H_ = max(swarm.width, python.width), swarm.height + python.height - round(4 * scale)
    out = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    out.alpha_composite(python, ((W_ - python.width) // 2, swarm.height - round(4 * scale)))
    out.alpha_composite(swarm, ((W_ - swarm.width) // 2, 0))
    return out


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    make_logo(src, scale).save(dst)
    print("logo guardado en", dst)
