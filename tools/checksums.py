"""Escribe SHA256SUMS.txt con la huella SHA-256 de cada archivo de una carpeta.

    python tools/checksums.py dist/SwarmPython

Quien reciba el juego puede comprobar que nadie lo ha modificado por el camino:
    Windows:      certutil -hashfile SwarmPython.exe SHA256
    Linux/macOS:  sha256sum -c SHA256SUMS.txt
"""
from __future__ import annotations

import hashlib
import os
import sys


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main(folder: str) -> str:
    out = os.path.join(folder, "SHA256SUMS.txt")
    lines = []
    for base, _, files in os.walk(folder):
        for name in sorted(files):
            path = os.path.join(base, name)
            if path != out:
                lines.append(f"{sha256(path)}  {os.path.relpath(path, folder).replace(os.sep, '/')}")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(lines, key=lambda l: l[66:])) + "\n")
    print(f"{len(lines)} archivos -> {out}")
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("dist", "SwarmPython"))
