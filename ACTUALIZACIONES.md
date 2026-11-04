# Instalador, actualizaciones y publicación

Cada vez que llega a `main` una **versión nueva** (`__version__` en `swarm/__init__.py`), GitHub
Actions publica el instalador firmado en un repositorio **privado de releases**. Los juegos
instalados lo detectan, comprueban la firma y ofrecen actualizar.

```
dev  --pull request-->  main (versión nueva)
                          -> GitHub Actions: pruebas, ejecutable, instalador, manifiesto FIRMADO
                          -> release vX.Y.Z en XPro-lab/swarm-python-releases (privado, solo binarios)
                          -> etiqueta vX.Y.Z en este repositorio (marca la versión como publicada)
                          -> el juego del jugador (con su token de solo lectura):
                             firma + SHA-256 + versión mayor -> aviso -> U -> instala
```

Hay dos repositorios privados a propósito:

| Repositorio | Contiene | Quién lo lee |
|---|---|---|
| `swarm-python` | El código | Solo tú |
| `swarm-python-releases` | Solo los instaladores firmados | Los jugadores, cada uno con su token de solo lectura |

Así, el token de un jugador no da acceso al código. Además, solo se instala lo que lleva tu
**firma Ed25519**: la clave privada solo existe como secreto de GitHub Actions. Aunque alguien
robara un token o tu cuenta, no podría colar una versión.

## Preparación (una sola vez)

### 1. Claves de firma

En tu ordenador, desde la carpeta del proyecto:

```
python tools/release.py keygen --private-out ..\clave_privada.txt
```

- La **pública** va en `swarm/update_config.py` (`PUBLIC_KEY = "..."`). Si ya no la tienes en
  pantalla: `python tools/release.py pubkey --private-file ..\clave_privada.txt`.
- La **privada** va al secreto `SWARM_SIGNING_KEY` del paso 3. Después, **borra el archivo**.

### 2. Repositorio de releases

Crea `XPro-lab/swarm-python-releases`: **privado** y marcando *Add a README file* (GitHub necesita
al menos un commit para crear releases).

### 3. Entorno `release` en `swarm-python`

*Settings → Environments → release*:

| Qué | Valor |
|---|---|
| Secreto `SWARM_SIGNING_KEY` | La clave privada |
| Secreto `RELEASES_REPO_TOKEN` | Token *fine-grained* (ver abajo) para publicar en el repo de releases |
| *Deployment branches* (opcional) | Solo `main` |
| *Required reviewers* (opcional) | Tú, para aprobar cada publicación |

**Token para publicar** (`RELEASES_REPO_TOKEN`): en tu cuenta, *Settings → Developer settings →
Personal access tokens → Fine-grained tokens → Generate new token*:
- *Resource owner*: `XPro-lab`.
- *Repository access*: *Only select repositories* → `swarm-python-releases`.
- *Permissions → Repository → Contents*: **Read and write**.
- Con caducidad (por ejemplo, 1 año). Cuando caduque, crea otro y sustituye el secreto.

### 4. Protección de `main` y seguridad

En `swarm-python`, *Settings*:
- *Branches*: regla para `main` con *Require a pull request before merging* y *Require status
  checks* (`tests`).
- *Code security*: *Secret scanning* y *Push protection* (si tu plan los ofrece en repos
  privados) y *Dependabot alerts*.

## Dar acceso a un jugador

1. Crea un token *fine-grained* **por jugador**:
   - *Resource owner*: `XPro-lab`.
   - *Only select repositories* → `swarm-python-releases`.
   - *Contents*: **Read-only**.
   - Con caducidad.
2. Pásale el instalador y su token. El instalador tiene una página "Token de acceso" para pegarlo.
   También puede guardarlo después como texto en `%APPDATA%\SwarmRemake\update_token.txt`.
3. En el siguiente arranque, el juego guarda el token protegido con Windows (DPAPI) y borra el
   `.txt`.
4. Si alguien deja el grupo, revoca solo su token.

Sin token el juego funciona igual, pero no se actualiza solo.

## Publicar una versión

1. En `dev`, sube la versión en `swarm/__init__.py` (por ejemplo, de `1.0.0` a `1.1.0`).
2. Abre un *pull request* de `dev` a `main`. Cuando las pruebas estén en verde, haz merge.
3. GitHub Actions (workflow *release*) ve que la etiqueta `v1.1.0` no existe. Entonces:
   - publica la release en `swarm-python-releases`;
   - **prueba la actualización de verdad** (`tools/probar_actualizacion.py`): el actualizador del
     juego, como si fuera un jugador con una versión antigua, lee la release, comprueba la firma
     con `PUBLIC_KEY` y descarga y verifica el instalador;
   - solo si todo cuadra, crea la etiqueta `v1.1.0` aquí.

   Antes de firmar comprueba también que la clave del secreto corresponde a `PUBLIC_KEY`: si no,
   no publica nada. Si configuraste *Required
   reviewers*, te pedirá aprobarlo.
4. Los jugadores ven el aviso la próxima vez que abran el juego.

Si la versión no cambia, el merge no publica nada. También se puede lanzar a mano desde
*Actions → release → Run workflow*.

Para probar el instalador en tu PC sin publicar nada: `build.bat` (necesita Inno Setup 6) deja
`dist\SwarmPython-Setup-X.Y.Z.exe`.

## Qué hace el juego al arrancar

Solo en el juego instalado (ejecutable de Windows), con `PUBLIC_KEY` rellenada y con token. En
segundo plano:

1. Pregunta a GitHub por la última release del repo de releases. El token solo se envía a
   `api.github.com`.
2. Descarga `manifest.json` y `manifest.sig` y comprueba la firma con la clave pública.
3. Rechaza versiones iguales o inferiores a la instalada.
4. Muestra el aviso. **U** descarga el instalador y comprueba su SHA-256. **U** otra vez lo
   ejecuta en silencio y el juego se reinicia con la versión nueva.

Las partidas guardadas (`%APPDATA%\SwarmRemake`) no se tocan.

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| No aparece ningún aviso | Sin Internet, sin token, token caducado o revocado, `PUBLIC_KEY` vacía, o ya tienes la última versión |
| "Actualización rechazada: la firma del manifiesto no es válida" | La clave pública del juego no corresponde a la que firmó, o alguien manipuló la release |
| El workflow falla en "Manifiesto firmado" | Falta el secreto `SWARM_SIGNING_KEY`, o no corresponde a `PUBLIC_KEY` (genera un par nuevo y cambia los dos) |
| El workflow falla en "Probar la actualización" | La release se publicó pero el juego no podría actualizarse; el mensaje dice por qué. No se crea la etiqueta: arréglalo y vuelve a hacer push a `main` |
| El workflow falla en "Publicar en el repositorio de releases" | Falta `RELEASES_REPO_TOKEN`, ha caducado, o no tiene *Contents: Read and write* sobre `swarm-python-releases` |
| El merge a `main` no publica nada | La versión de `swarm/__init__.py` no ha cambiado (esa etiqueta ya existe) |
| SmartScreen avisa al instalar | El instalador no tiene firma de código de Windows (Authenticode); es opcional y de pago |

## Si algún día lo haces público

Si haces públicos los dos repos, los jugadores ya no necesitan token: el juego lee las releases
públicas sin él. Ten en cuenta que `assets/` contiene los recursos del juego original de
Reflexive Entertainment.

## Pendiente y limitaciones

- El instalador y el workflow *release* se validarán con la primera publicación real.
- Cada actualización descarga el instalador completo (unos 60–80 MB).
- Fijar las acciones de GitHub por hash de commit.
