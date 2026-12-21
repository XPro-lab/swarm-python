# Publicar una versión

Cada versión se publica como *release* de este repositorio con **dos ejecutables de un solo
archivo** y sus huellas:

| Archivo | Para |
|---|---|
| `SwarmPython-X.Y.Z-windows.exe` | Windows 10/11 (64 bits) |
| `SwarmPython-X.Y.Z-linux` | Linux de 64 bits |
| `*.sha256` | Huella SHA-256 de cada uno, para comprobar que no se ha modificado |

El juego **no se actualiza solo**: quien quiera la versión nueva la descarga otra vez. Las partidas
guardadas están en la carpeta del usuario y no se pierden.

No hace falta ningún token, clave ni secreto: GitHub Actions publica con su `GITHUB_TOKEN`
automático, que solo existe mientras dura el trabajo.

## Cómo se publica

```
dev  --pull request-->  main (versión nueva en swarm/__init__.py)
                          -> GitHub Actions (release.yml), en Windows y en Linux a la vez:
                             pruebas -> tools/build_exe.py -> autoprueba del ejecutable
                          -> release vX.Y.Z con los dos ejecutables y sus .sha256
```

1. En `dev`, sube la versión en `swarm/__init__.py` (por ejemplo, de `2.0.0` a `2.1.0`).
2. Abre un *pull request* de `dev` a `main`. Cuando las pruebas estén en verde, haz merge.
3. El workflow *release* ve que la etiqueta `v2.1.0` no existe y:
   - en una máquina Windows y otra Linux: instala dependencias, pasa las pruebas, crea el
     ejecutable con `tools/build_exe.py` y ejecuta su autoprueba (`--self-test`);
   - si los dos están bien, crea la release `v2.1.0` (con su etiqueta) y sube los cuatro archivos.

Si la versión no cambia, el merge no publica nada. También se puede lanzar a mano desde
*Actions → release → Run workflow*, o relanzar un intento fallido con *Re-run failed jobs*.

## Crear un ejecutable en tu PC (sin publicar)

```bash
pip install -r requirements-dev.txt
python tools/build_exe.py
```

Queda en `dist/`. Solo crea el del sistema en el que lo ejecutas: el de Windows en Windows y el de
Linux en Linux. Detalles en [INSTALACION.md](INSTALACION.md#cómo-se-crea-el-ejecutable).

## Ajustes del repositorio (una sola vez)

En *Settings*:

- *Branches* (o *Rules → Rulesets*): regla para `main` con *Require a pull request before merging*
  y *Require status checks* (`tests`).
- *Actions → General → Workflow permissions*: *Read repository contents* (los workflows piden más
  permiso solo donde hace falta).
- *Code security*: *Secret scanning*, *Push protection*, *Dependabot alerts* y *Private vulnerability
  reporting* (gratis en repositorios públicos).

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| El merge a `main` no publica nada | La versión de `swarm/__init__.py` no ha cambiado (esa etiqueta ya existe) |
| Falla "Autoprueba del ejecutable" | El ejecutable no encuentra `assets/` o `swarm/core/data/`, o pygame no arranca; el informe del paso dice qué |
| Falla "Publicar la release" | El workflow no tiene permiso de escritura, o GitHub tiene una incidencia (mira <https://www.githubstatus.com> y relanza con *Re-run failed jobs*) |
| SmartScreen avisa al abrir el `.exe` | No tiene firma de código de Windows (Authenticode); es opcional y de pago |
| Un antivirus marca el ejecutable | Pasa a veces con PyInstaller; se puede enviar como falso positivo al fabricante del antivirus |
