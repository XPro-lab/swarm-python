"""Configuración de las actualizaciones automáticas (ver ACTUALIZACIONES.md).

Aquí NO va ningún secreto:
- REPO: repositorio PÚBLICO donde se publican las versiones ("usuario/nombre"). Solo contiene
  los instaladores firmados, no el código (el repositorio principal sigue siendo privado). Los
  jugadores no necesitan token. Cada vez que cambia la versión en `main`, GitHub Actions publica ahí.
- PUBLIC_KEY: clave pública Ed25519 (32 bytes en base64) con la que el juego comprueba que cada
  versión la has firmado tú. La privada solo existe como secreto de GitHub Actions.
  Se genera con `python tools/release.py keygen`. Mientras esté vacía, el juego no se actualiza.
"""

REPO = "XPro-lab/swarm-python-releases"
PUBLIC_KEY = "JO6A7BLSnl9uiaTS5IXAijf7fiWV/bJII01s+VGgpdI="
