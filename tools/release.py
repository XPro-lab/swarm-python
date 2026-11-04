"""Herramientas de publicación: claves de firma, manifiesto firmado y verificación.

    python tools/release.py keygen --private-out clave_privada.txt
    python tools/release.py pubkey --private-file clave_privada.txt
    python tools/release.py manifest --installer dist/SwarmPython-Setup-1.2.0.exe --out dist
    python tools/release.py verify --manifest dist/manifest.json --sig dist/manifest.sig --public-key BASE64

La clave privada (SWARM_SIGNING_KEY) solo debe existir como secreto del entorno `release` de
GitHub Actions. Ver ACTUALIZACIONES.md.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from swarm import update_config, updater  # noqa: E402


def _crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError:
        print("Falta la librería cryptography. Instálala con:\n    pip install cryptography\n"
              "(o todo lo de desarrollo: pip install -r requirements-dev.txt)", file=sys.stderr)
        sys.exit(1)
    return serialization, Ed25519PrivateKey


def _public_b64(private_key) -> str:
    ser, _ = _crypto()
    raw = private_key.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def cmd_keygen(args) -> int:
    ser, Ed25519PrivateKey = _crypto()
    if os.path.exists(args.private_out):
        print(f"{args.private_out} ya existe: no se sobrescribe.", file=sys.stderr)
        return 1
    key = Ed25519PrivateKey.generate()
    seed = key.private_bytes(ser.Encoding.Raw, ser.PrivateFormat.Raw, ser.NoEncryption())
    fd = os.open(args.private_out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(base64.b64encode(seed).decode("ascii") + "\n")
    print(f"Clave PRIVADA guardada en {args.private_out}")
    print("  -> pega su contenido en el secreto SWARM_SIGNING_KEY (entorno `release` de GitHub) y BORRA el archivo.")
    print("Clave PÚBLICA (ponla en swarm/update_config.py -> PUBLIC_KEY):")
    print(_public_b64(key))
    return 0


def cmd_pubkey(args) -> int:
    """Vuelve a mostrar la clave pública a partir del archivo de la privada (no muestra la privada)."""
    _, Ed25519PrivateKey = _crypto()
    with open(args.private_file, encoding="ascii") as f:
        key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(f.read().strip(), validate=True))
    print(_public_b64(key))
    return 0


def cmd_manifest(args) -> int:
    _, Ed25519PrivateKey = _crypto()
    name = os.path.basename(args.installer)
    m = updater.INSTALLER_RE.match(name)
    if not m or not os.path.isfile(args.installer):
        print("El instalador debe existir y llamarse SwarmPython-Setup-X.Y.Z.exe", file=sys.stderr)
        return 1
    secret = os.environ.get("SWARM_SIGNING_KEY", "").strip()
    if not secret:
        print("Falta la variable de entorno SWARM_SIGNING_KEY (clave privada en base64).", file=sys.stderr)
        return 1
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(secret, validate=True))
    # La clave privada del secreto debe corresponder a la pública que lleva el juego: si no,
    # todos los juegos instalados rechazarían esta versión ("firma no válida").
    expected = args.public_key if args.public_key is not None else update_config.PUBLIC_KEY
    if not expected:
        print("PUBLIC_KEY está vacía en swarm/update_config.py: el juego no podría verificar nada.", file=sys.stderr)
        return 1
    if _public_b64(key) != expected.strip():
        print("La clave privada de SWARM_SIGNING_KEY no corresponde a PUBLIC_KEY de swarm/update_config.py.\n"
              "Genera un par nuevo (keygen) y actualiza los dos.", file=sys.stderr)
        return 1
    version = ".".join(m.groups())
    manifest = {
        "version": version,
        "installer": {"name": name, "sha256": updater.sha256_file(args.installer),
                      "size": os.path.getsize(args.installer)},
        "notes": args.notes[:300],
    }
    data = (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    sig = base64.b64encode(key.sign(data)).decode("ascii")
    # Comprobación propia antes de publicar: lo firmado se verifica con la clave pública derivada.
    if not updater.verify_signature(data, sig, _public_b64(key)):
        print("La firma generada no verifica: abortando.", file=sys.stderr)
        return 1
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "manifest.json"), "wb") as f:
        f.write(data)
    with open(os.path.join(args.out, "manifest.sig"), "w", encoding="ascii") as f:
        f.write(sig + "\n")
    print(f"manifest.json + manifest.sig -> {args.out} (versión {version}, {manifest['installer']['size']} bytes)")
    return 0


def cmd_verify(args) -> int:
    with open(args.manifest, "rb") as f:
        data = f.read()
    with open(args.sig, encoding="ascii") as f:
        sig = f.read()
    ok = updater.verify_signature(data, sig, args.public_key)
    print("Firma VÁLIDA" if ok else "Firma NO válida")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keygen", help="genera el par de claves Ed25519")
    k.add_argument("--private-out", required=True)
    k.set_defaults(fn=cmd_keygen)
    pk = sub.add_parser("pubkey", help="muestra la clave pública de un archivo de clave privada")
    pk.add_argument("--private-file", required=True)
    pk.set_defaults(fn=cmd_pubkey)
    m = sub.add_parser("manifest", help="crea y firma manifest.json")
    m.add_argument("--installer", required=True)
    m.add_argument("--notes", default="")
    m.add_argument("--out", default="dist")
    m.add_argument("--public-key", default=None, help="por defecto, PUBLIC_KEY de swarm/update_config.py")
    m.set_defaults(fn=cmd_manifest)
    v = sub.add_parser("verify", help="comprueba una firma")
    v.add_argument("--manifest", required=True)
    v.add_argument("--sig", required=True)
    v.add_argument("--public-key", required=True)
    v.set_defaults(fn=cmd_verify)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
