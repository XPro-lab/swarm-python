"""Extrae los archivos de Data.dat de Swarm Gold.

Data.dat es un ZIP al que le falta el "directorio central" (el índice del
final), por eso `unzip` no lo abre. Pero cada archivo conserva su cabecera
local (PK\\x03\\x04), así que se recorren una a una y se descomprimen con zlib.

Uso: python extract.py Data.dat carpeta_salida
"""
import collections
import os
import struct
import sys
import zlib

LOCAL_HEADER = b"PK\x03\x04"


def extract(dat_path: str, out_dir: str):
    data = open(dat_path, "rb").read()
    i = ok = bad = 0
    kinds = collections.Counter()
    while True:
        i = data.find(LOCAL_HEADER, i)
        if i < 0:
            break
        (_ver, _flag, method, _t, _d, _crc, csize, _usize, name_len, extra_len) = \
            struct.unpack("<HHHHHIIIHH", data[i + 4:i + 30])
        name = data[i + 30:i + 30 + name_len].decode("latin1").replace("\\", "/")
        start = i + 30 + name_len + extra_len
        blob = data[start:start + csize]
        try:
            if method == 0:
                content = blob                              # sin comprimir
            elif method == 8:
                content = zlib.decompress(blob, -15)        # deflate "crudo"
            else:
                raise ValueError(f"método de compresión {method} no soportado")
            path = os.path.join(out_dir, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(content)
            ok += 1
            kinds[os.path.splitext(name)[1]] += 1
        except Exception as e:                              # noqa: BLE001
            bad += 1
            print("FALLO", name, e)
        i = start + csize if csize else i + 4
    print(f"{ok} archivos extraídos, {bad} fallos")
    for ext, n in kinds.most_common():
        print(f"  {ext or '(sin extensión)'}: {n}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    extract(sys.argv[1], sys.argv[2])
