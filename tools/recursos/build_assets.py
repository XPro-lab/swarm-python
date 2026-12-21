"""Reconstruye la carpeta assets/ a partir del juego original.

Uso:
    python tools/recursos/build_assets.py "ruta/a/Swarm Gold/Data.dat" assets

Pasos:
  1. Extrae Data.dat (ZIP sin directorio central)             -> extract.py
  2. Convierte los 221 gráficos .Sequence / .Frame a PNG+JSON -> seq2png.py
  3. Copia niveles, música, sonidos, voces, créditos y la fuente TrueType
  4. Genera el logo "SWARM / PYTHON"                          -> make_logo.py
  5. Nave enemiga Renegade (T-77 repintada)                   -> make_ship.py
  6. Modela en 3D T66-X, T-88, nave nodriza y objetos nuevos  -> model3d.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import extract      # noqa: E402
import make_logo    # noqa: E402
import make_ship    # noqa: E402
import model3d     # noqa: E402
import seq2png      # noqa: E402


def main(dat, out):
    tmp = tempfile.mkdtemp(prefix="swarm_")
    try:
        print("1/4 Extrayendo", dat)
        extract.extract(dat, tmp)

        print("2/4 Convirtiendo gráficos")
        src = os.path.join(tmp, "Cache", "Resources")
        for root, _, files in os.walk(src):
            for f in files:
                if f.endswith((".Sequence", ".Frame")):
                    seq2png.convert(os.path.join(root, f), os.path.join(out, "sprites", os.path.relpath(root, src)))

        print("3/4 Copiando niveles, audio y fuente")
        for folder in ("Levels", "Music", "Sounds", "VO"):
            dst = os.path.join(out, folder)
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(os.path.join(tmp, folder), dst)
        shutil.copy(os.path.join(tmp, "Credits.txt"), out)
        os.makedirs(os.path.join(out, "fonts"), exist_ok=True)
        shutil.copy(os.path.join(tmp, "Resources", "Fonts", "True Types", "!default.ttf"),
                    os.path.join(out, "fonts", "swarm.ttf"))

        print("4/4 Generando el logo SWARM / PYTHON")
        logo_dir = os.path.join(out, "sprites", "Logo")
        os.makedirs(logo_dir, exist_ok=True)
        img = make_logo.make_logo(os.path.join(out, "sprites", "Credits art", "Swarm-Logo.png"), 1.6)
        img.save(os.path.join(logo_dir, "Swarm Python.png"))
        w, h = img.size
        with open(os.path.join(logo_dir, "Swarm Python.json"), "w") as f:
            json.dump({"fps": 15, "frames": [dict(l=0, t=0, r=w, b=h, ox=-(w // 2), oy=-(h // 2))]}, f)
        make_ship.main(out)
        model3d.main(out)
        print("Listo:", out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
