"""Configuración de las actualizaciones automáticas (ver ACTUALIZACIONES.md).

Mientras estén vacías, el juego no busca actualizaciones. Aquí NO va ningún secreto:
- REPO: repositorio PRIVADO que solo contiene las versiones publicadas (binarios firmados),
  no el código. Formato "usuario/nombre".
- PUBLIC_KEY: clave pública Ed25519 (32 bytes en base64) con la que se comprueba la firma de
  cada versión. La privada solo existe como secreto de GitHub Actions. Se genera con
  `python tools/release.py keygen`.
"""

REPO = ""
PUBLIC_KEY = ""
