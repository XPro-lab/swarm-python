# Instalador, actualizaciones y publicación

Cada vez que llega a `main` una **versión nueva** (`__version__` en `swarm/__init__.py`), GitHub
Actions publica el instalador firmado en el repositorio de releases. Todos los juegos instalados lo
detectan, comprueban la firma y ofrecen actualizar. Los jugadores no necesitan cuenta ni token.

```
dev  --pull request-->  main (versión nueva)
                          -> GitHub Actions: pruebas, ejecutable compilado con Nuitka + autoprueba, instalador, manifiesto FIRMADO
                          -> release vX.Y.Z en XPro-lab/swarm-python-releases (público, solo binarios)
                          -> prueba real del actualizador contra esa release
                          -> etiqueta vX.Y.Z en este repositorio (marca la versión como publicada)
                          -> el juego de cada jugador: firma + SHA-256 + versión mayor -> aviso -> U -> instala
```

| Repositorio | Contiene | Visibilidad |
|---|---|---|
| `swarm-python` | El código | Privado: solo tú |
| `swarm-python-releases` | Solo los instaladores firmados | Público: cualquiera puede descargar y actualizar |

Que las releases sean públicas no permite colar nada: el juego solo instala lo que lleva tu
**firma Ed25519**, y la clave privada solo existe como secreto de GitHub Actions. Aunque alguien
robara tu cuenta, no podría publicar una versión que los juegos acepten.

Ten en cuenta que el instalador incluye los recursos del juego original (`assets/`, de Reflexive
Entertainment): cualquiera con el enlace puede descargarlo.

## Preparación (una sola vez)

### 1. Claves de firma

En tu ordenador, desde la carpeta del proyecto (guárdala fuera de OneDrive o de cualquier carpeta
que se sincronice):

```
python tools/release.py keygen --private-out C:\Temp\clave_privada.txt
```

- La **pública** va en `swarm/update_config.py` (`PUBLIC_KEY = "..."`). Si ya no la tienes en
  pantalla: `python tools/release.py pubkey --private-file C:\Temp\clave_privada.txt`.
- La **privada** va al secreto `SWARM_SIGNING_KEY` del paso 3. Después, **borra el archivo**.

La publicación comprueba sola que la clave privada corresponde a `PUBLIC_KEY`; si no, no publica.

### 2. Repositorio de releases

`XPro-lab/swarm-python-releases`: **público**, creado con *Add a README file* (GitHub necesita al
menos un commit para crear releases).

### 3. Entorno `release` en `swarm-python`

*Settings → Environments → release*:

| Qué | Valor |
|---|---|
| Secreto `SWARM_SIGNING_KEY` | La clave privada |
| Secreto `RELEASES_REPO_TOKEN` | Token *fine-grained* para publicar en el repo de releases (ver abajo) |
| *Deployment branches* | Solo `main` |
| *Required reviewers* (opcional) | Tú, para aprobar cada publicación |

**Token para publicar** (`RELEASES_REPO_TOKEN`): *Settings → Developer settings → Personal access
tokens → Fine-grained tokens → Generate new token*:
- *Resource owner*: `XPro-lab`.
- *Repository access*: *Only select repositories* → `swarm-python-releases`.
- *Permissions → Repository → Contents*: **Read and write**.
- Con caducidad (por ejemplo, 1 año). Cuando caduque, regenéralo y sustituye el secreto.

Es el único token que hace falta, y solo lo usa GitHub Actions.

### 4. Protección de `main` y seguridad

En `swarm-python`, *Settings*:
- *Branches*: regla para `main` con *Require a pull request before merging* y *Require status
  checks* (`tests`).
- *Code security*: *Secret scanning*, *Push protection* (si tu plan los ofrece en repos privados)
  y *Dependabot alerts*.

## Publicar una versión

1. En `dev`, sube la versión en `swarm/__init__.py` (por ejemplo, de `1.0.1` a `1.1.0`).
2. Abre un *pull request* de `dev` a `main`. Cuando las pruebas estén en verde, haz merge.
3. GitHub Actions (workflow *release*) ve que la etiqueta `v1.1.0` no existe. Entonces:
   - comprueba que la clave del secreto corresponde a `PUBLIC_KEY` y firma el manifiesto;
   - publica la release en `swarm-python-releases` (con reintentos si GitHub falla);
   - **prueba la actualización de verdad** (`tools/probar_actualizacion.py`): el actualizador del
     juego, como si fuera un jugador con una versión antigua, lee la release, comprueba la firma
     y descarga y verifica el instalador;
   - solo si todo cuadra, crea la etiqueta `v1.1.0` aquí.
4. Los jugadores ven el aviso la próxima vez que abran el juego.

Si la versión no cambia, el merge no publica nada. También se puede lanzar a mano desde
*Actions → release → Run workflow*, o relanzar un intento fallido con *Re-run failed jobs*.

Para probar el instalador en tu PC sin publicar nada: `build.bat` (necesita Inno Setup 6) deja
`dist\SwarmPython-Setup-X.Y.Z.exe`.

## Qué hace el juego al arrancar

Solo en el juego instalado (ejecutable de Windows). En segundo plano:

1. Pregunta a GitHub por la última release (una consulta a la API; GitHub permite 60 por hora y
   por IP sin cuenta, de sobra para un aula).
2. Descarga `manifest.json` y `manifest.sig` y comprueba la firma con la clave pública.
3. Rechaza versiones iguales o inferiores a la instalada.
4. Muestra el aviso. **U** descarga el instalador y comprueba su SHA-256; **U** otra vez lo
   ejecuta en silencio y el juego se reinicia con la versión nueva.

Las partidas guardadas (`%APPDATA%\SwarmRemake`) no se tocan.

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| No aparece ningún aviso | Sin Internet, ya tienes la última versión, o se agotaron las 60 consultas por hora de tu red (se vuelve a intentar al abrir el juego más tarde) |
| "Actualización rechazada: la firma del manifiesto no es válida" | La release no la firmó tu clave: alguien la ha manipulado. No se instala nada |
| El workflow falla en "Manifiesto firmado" | Falta el secreto `SWARM_SIGNING_KEY`, o no corresponde a `PUBLIC_KEY` (genera un par nuevo y cambia los dos) |
| El workflow falla en "Publicar en el repositorio de releases" | Falta `RELEASES_REPO_TOKEN`, ha caducado o no tiene *Contents: Read and write*; o GitHub tiene una incidencia (mira githubstatus.com y relanza con *Re-run failed jobs*) |
| El workflow falla en "Probar la actualización" | La release se publicó pero el juego no podría actualizarse; el mensaje dice por qué. No se crea la etiqueta |
| El merge a `main` no publica nada | La versión de `swarm/__init__.py` no ha cambiado (esa etiqueta ya existe) |
| SmartScreen avisa al instalar | El instalador no tiene firma de código de Windows (Authenticode); es opcional y de pago |

## Si el repositorio de releases volviera a ser privado

El juego también sabe leer releases privadas con un token de GitHub de solo lectura
(*fine-grained*, *Contents: Read-only*, solo ese repositorio). El jugador lo guarda como texto en
`%APPDATA%\SwarmRemake\update_token.txt` y, en el siguiente arranque, el juego lo protege con
Windows (DPAPI) y borra el `.txt`.

## Pendiente y limitaciones

- Cada actualización descarga el instalador completo (unos 45 MB).
- Fijar las acciones de GitHub por hash de commit y subirlas a versiones con Node.js 24.
