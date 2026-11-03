# Instalador, actualizaciones y publicación

Cómo se publica una versión y cómo la reciben los jugadores. Diseño y motivos: ver la propuesta
(documento "SWARM Python: mejoras, instalador, actualizaciones y seguridad").

```
tú (git push + etiqueta vX.Y.Z)
  -> GitHub Actions (entorno `release`, con aprobación): tests, PyInstaller, instalador, manifiesto firmado
  -> repositorio PRIVADO de releases (solo binarios)
  -> el juego del jugador: comprueba firma + SHA-256 + versión -> instala en silencio
```

## Preparación (una sola vez)

1. **Dos repositorios privados** en tu cuenta de GitHub:
   - `swarm-python`: este código.
   - `swarm-python-releases`: solo contendrá las *releases* (instalador + manifiesto). Vacío al crearlo.
2. **Cuenta**: activa passkey o 2FA. En `swarm-python`: *Settings → Code security*: *secret scanning* y
   *push protection*; *Settings → Branches*: protege `main`.
3. **Claves de firma** (en tu PC, una vez):
   ```
   python tools/release.py keygen --private-out clave_privada.txt
   ```
   - Pega la **pública** que imprime en `swarm/update_config.py` (`PUBLIC_KEY`) y escribe ahí
     `REPO = "TU_USUARIO/swarm-python-releases"`.
   - Copia el contenido de `clave_privada.txt` al secreto `SWARM_SIGNING_KEY` y **borra el archivo**.
     La clave privada no debe existir en ningún otro sitio.
4. **Entorno `release`** en `swarm-python` (*Settings → Environments → New environment*):
   - *Required reviewers*: tú mismo (cada publicación pide tu aprobación).
   - Secreto `SWARM_SIGNING_KEY` (la clave privada).
   - Secreto `RELEASES_REPO_TOKEN`: token de GitHub *fine-grained*, limitado **solo** a
     `swarm-python-releases`, permiso *Contents: Read and write*, con caducidad.
   - Variable `RELEASES_REPO` = `TU_USUARIO/swarm-python-releases`.

## Publicar una versión

1. Sube `__version__` en `swarm/__init__.py` (por ejemplo `1.1.0`) y haz commit.
2. `git tag v1.1.0` y `git push origin main v1.1.0`.
3. Aprueba el workflow *release* en GitHub. Al terminar, la release `v1.1.0` aparece en
   `swarm-python-releases` con `SwarmPython-Setup-1.1.0.exe`, `manifest.json` y `manifest.sig`.

Para probar el instalador en tu PC sin GitHub: `build.bat` (necesita Inno Setup 6) deja
`dist\SwarmPython-Setup-X.Y.Z.exe`.

## Dar acceso a un jugador

1. En GitHub: *Settings → Developer settings → Fine-grained tokens*. Un token **por jugador**, solo sobre
   `swarm-python-releases`, permiso *Contents: Read-only*, con caducidad. Si alguien deja el grupo, revoca
   solo el suyo.
2. El jugador lo pega en el instalador (página "Token de acceso") o, después, guarda el texto en
   `%APPDATA%\SwarmRemake\update_token.txt`. En el siguiente arranque el juego lo guarda protegido con
   Windows (DPAPI) y borra el `.txt`.
3. Sin token el juego funciona igual; simplemente no busca actualizaciones.

## Qué hace el juego al arrancar

Solo en el juego instalado (ejecutable de Windows) y con `update_config.py` rellenado. En segundo plano:
pide la última release, comprueba la firma Ed25519 del manifiesto, rechaza versiones iguales o inferiores
y, si hay una nueva, muestra un aviso bajo el menú. **U** (o clic) descarga; cuando está lista, **U**
instala y reinicia. Una firma inválida muestra "Actualización rechazada" (puede ser una manipulación).
El token solo se envía a `api.github.com`; nunca a la descarga firmada.

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| No aparece ningún aviso | Sin token, sin red, `update_config.py` vacío, o ya tienes la última versión |
| "Actualización rechazada: la firma del manifiesto no es válida" | Clave pública distinta de la que firmó, o manifiesto alterado |
| El workflow falla en "La etiqueta coincide…" | La etiqueta `vX.Y.Z` no coincide con `__version__` |
| SmartScreen avisa al instalar | El instalador no tiene firma de código (Authenticode); opcional |

## Pendiente / limitaciones conocidas

- El instalador `.iss` y el workflow se han escrito pero **no se han ejecutado todavía**: la primera
  publicación de prueba (`v1.0.0`) los validará.
- La descarga es el instalador completo (~60–80 MB). Más adelante se puede pasar a diferencias por archivo.
- El token queda protegido por DPAPI en Windows; en otros sistemas, con permisos `0600`.
- Fijar las acciones de GitHub por hash de commit (Dependabot propondrá las versiones).
