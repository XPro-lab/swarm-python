"""Conversor de los gráficos de Swarm Gold (.Sequence / .Frame) a PNG + JSON.

Formato (deducido por ingeniería inversa):
  .Sequence:  [01][csize u32][rsize u32][zlib: texto con FPS y lista de frames]
              [01 01][csize u32][rsize u32][zlib: imagen]
  .Frame:     [x i32][y i32][01 01][csize u32][rsize u32][zlib: imagen][ancho u32][alto u32]
  imagen:     4 planos (R, G, B, A) uno detrás de otro; cada plano codificado
              como diferencias (delta) acumuladas byte a byte sobre todo el plano.
"""
import json, os, re, struct, sys, zlib
import numpy as np
from PIL import Image


def _block(d, p, tag):
    if d[p:p + len(tag)] != tag:
        raise ValueError(f"cabecera inesperada {d[p:p+4].hex()} en {p}")
    p += len(tag)
    csize, rsize = struct.unpack_from("<II", d, p)
    p += 8
    raw = zlib.decompress(d[p:p + csize])
    if len(raw) != rsize:
        raise ValueError("tamaño descomprimido incorrecto")
    return raw, p + csize


def decode_planes(raw, w, h):
    pl = np.cumsum(np.frombuffer(raw, np.uint8).reshape(4, -1), axis=1, dtype=np.uint64).astype(np.uint8)
    return Image.fromarray(pl.reshape(4, h, w).transpose(1, 2, 0).copy(), "RGBA")


def load(path):
    d = open(path, "rb").read()
    if path.endswith(".Frame"):                     # imagen suelta
        x, y = struct.unpack_from("<ii", d, 0)
        raw, p = _block(d, 8, b"\x01\x01")
        w, h = struct.unpack_from("<II", d, p)
        # ox/oy: anclaje centrado (como los sprites); pos: posición original en pantalla
        return decode_planes(raw, w, h), {"fps": 15, "pos": [x, y],
                                          "frames": [dict(l=0, t=0, r=w, b=h, ox=-(w // 2), oy=-(h // 2))]}
    txt, p = _block(d, 0, b"\x01")
    t = txt.decode("latin1")
    frames = [dict(zip(("l", "t", "r", "b", "ox", "oy"), map(int, m))) for m in re.findall(
        r"Left=(-?\d+)\s+Top=(-?\d+)\s+Right=(-?\d+)\s+Bottom=(-?\d+)\s+"
        r"UpperLeftXOffset=(-?\d+)\s+UpperLeftYOffset=(-?\d+)", t)]
    m = re.search(r"Frames Per Second=(\d+)", t) or re.search(r"FPS=(\d+)", t)
    fps = int(m.group(1)) if m else 15
    raw, p = _block(d, p, b"\x01\x01")
    W, H = max(f["r"] for f in frames), max(f["b"] for f in frames)
    if W * H * 4 != len(raw):
        if p + 8 <= len(d):
            W, H = struct.unpack_from("<II", d, p)
        if W * H * 4 != len(raw):
            raise ValueError(f"dimensiones {W}x{H} no cuadran con {len(raw)} bytes")
    return decode_planes(raw, W, H), {"fps": fps, "frames": frames}


def convert(path, outdir):
    im, meta = load(path)
    name = os.path.splitext(os.path.basename(path))[0]
    os.makedirs(outdir, exist_ok=True)
    im.save(os.path.join(outdir, name + ".png"))
    json.dump(meta, open(os.path.join(outdir, name + ".json"), "w"))


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    ok, bad = 0, []
    for root, _, fs in os.walk(src):
        for f in fs:
            if f.endswith((".Sequence", ".Frame")):
                try:
                    convert(os.path.join(root, f), os.path.join(dst, os.path.relpath(root, src)))
                    ok += 1
                except Exception as e:
                    bad.append((os.path.join(os.path.relpath(root, src), f), str(e)))
    print(ok, "convertidos de", ok + len(bad))
    for b in bad:
        print("  FALLO", *b)
