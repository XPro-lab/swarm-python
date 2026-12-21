# Instalación de Swarm Python

<p align="center"><img src="img/logo.png" width="420" alt="Swarm Python"></p>

Hay tres formas de jugar, de más fácil a más técnica:

| Forma | Necesita Python | Para quién |
|---|---|---|
| **A. Ejecutable** (`SwarmPython-X.Y.Z-windows.exe` / `SwarmPython-X.Y.Z-linux`) | No | Cualquiera: descargar y abrir |
| **B. Lanzador** (`jugar.sh` / `jugar.bat`) | Sí (se configura solo) | Quien tiene el código y Python instalado |
| **C. A mano** (entorno virtual + `python main.py`) | Sí | Para programar y depurar |

El juego **no se actualiza solo**: para tener una versión nueva, descarga otra vez el ejecutable
(tus partidas se conservan, ver [Dónde se guarda la partida](#dónde-se-guarda-la-partida)).

## A. Descargar el ejecutable

1. Entra en <https://github.com/XPro-lab/swarm-python/releases/latest>.
2. Descarga el archivo de tu sistema:
   - **Windows**: `SwarmPython-X.Y.Z-windows.exe`. Doble clic y a jugar. Windows SmartScreen puede
     avisar la primera vez porque el ejecutable no tiene firma de código (es de pago):
     *Más información → Ejecutar de todas formas*.
   - **Linux**: `SwarmPython-X.Y.Z-linux`. Dale permiso de ejecución una vez y ábrelo:
     ```bash
     chmod +x SwarmPython-*-linux
     ./SwarmPython-*-linux
     ```
     (o clic derecho → Propiedades → Permitir ejecutar).
3. No se instala nada: es un único archivo. Puedes guardarlo donde quieras o en un USB.

La primera vez tarda unos segundos en abrirse: el ejecutable lleva dentro Python, pygame y los
recursos, y los descomprime en una carpeta temporal.

Para comprobar que el archivo no se ha modificado, compara su huella con la del `.sha256` de la
release: `certutil -hashfile SwarmPython-X.Y.Z-windows.exe SHA256` (Windows) o
`sha256sum SwarmPython-X.Y.Z-linux` (Linux).

## Requisitos (formas B y C)

| | Mínimo |
|---|---|
| Python | 3.10 o superior (probado con 3.12 y 3.13) |
| Librería | `pygame-ce` 2.4+ (vale también `pygame` 2.5+) |
| Sistema | Linux, Windows o macOS |
| Espacio | ~45 MB (casi todo son los recursos del juego) |

Los recursos del juego (gráficos, sonidos, música, voces y niveles) ya vienen
en la carpeta `assets/`. No hace falta tener el juego original.

---

## B. Jugar con un clic: los lanzadores

**Linux / macOS**: doble clic en `jugar.sh` (o en la terminal `./jugar.sh`).
**Windows**: doble clic en `jugar.bat`. Busca Python solo: en el PATH, con
el lanzador `py`, en **Laragon** (`C:\laragon\bin\python\python-*`), en
las instalaciones normales de python.org y en Anaconda. Ignora el acceso
directo falso de la Microsoft Store. Si tu Python está en otro sitio, crea
junto al `.bat` un archivo `python_path.txt` con su ruta completa, por
ejemplo `C:\laragon\bin\python\python-3.13\python.exe`. Si ese Python no
trae `venv` ni `pip` (como algunos de Laragon), el lanzador instala pygame
dentro de la carpeta del juego (`.pylib`) sin tocar tu Python.
`jugar.bat consola` abre el juego mostrando los mensajes, útil si algo falla.

La primera vez tardan un poco: crean un entorno virtual en la carpeta `.venv`
e instalan pygame dentro. Las siguientes veces abren el juego directamente.
Si el ordenador no tiene el módulo de entornos virtuales (ordenadores del
aula), `jugar.sh` instala pygame solo para tu usuario.

**Acceso directo con icono (Linux)**: ejecuta una vez

```bash
./tools/install_desktop.sh
```

y aparecerá **Swarm Python**, con su icono, en el menú de aplicaciones y en
el escritorio. No necesita permisos de administrador.

---

## C. A mano

### Linux (Ubuntu, Debian, ordenadores del aula)

Ubuntu no deja instalar paquetes con `pip` en el Python del sistema
(error *externally-managed-environment*). La forma limpia es un **entorno
virtual** dentro de la carpeta del proyecto; no necesita permisos de
administrador.

```bash
cd swarm_remake                    # la carpeta donde lo hayas descomprimido o clonado
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Las siguientes veces basta con `source .venv/bin/activate` y `python main.py`.

**Si `python3 -m venv` falla** con un mensaje sobre `ensurepip` o
`python3-venv`, instala pygame solo para tu usuario:

```bash
python3 -m pip install --user --break-system-packages pygame-ce
python3 main.py
```

`--break-system-packages` junto con `--user` solo escribe en tu carpeta
personal (`~/.local`), no toca el sistema.

### Windows

1. Instala Python desde <https://www.python.org/downloads/> marcando
   **"Add python.exe to PATH"**.
2. En una terminal (PowerShell) en la carpeta del juego:

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Si PowerShell no deja activar el entorno, ejecuta una vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` o usa `cmd` y
`.venv\Scripts\activate.bat`.

### macOS

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

### VS Code

Si lanzas el juego con el botón ▶ y dice `No module named 'pygame'`, VS Code
está usando otro intérprete:

1. `Ctrl+Shift+P` → **Python: Select Interpreter**.
2. Elige el que termina en `.venv/bin/python` (Windows: `.venv\Scripts\python.exe`).

---

## Cómo se crea el ejecutable

### ¿Qué es?

Un juego en Python necesita tres cosas para funcionar: el **intérprete de Python**, las
**librerías** (pygame) y **nuestro código y recursos**. **PyInstaller** junta las tres en **un único
archivo**: el intérprete, pygame (con sus librerías SDL de gráficos y sonido), nuestro código ya
compilado a *bytecode*, la carpeta `assets/` y `swarm/core/data/`, y un pequeño programa de arranque.
Al abrirlo se descomprime en una carpeta temporal (`sys._MEIPASS`) y arranca; `main.py` sabe buscar
ahí los recursos.

- **Un ejecutable por sistema operativo.** PyInstaller empaqueta el Python del ordenador donde se
  ejecuta: el de Windows se crea en Windows y el de Linux en Linux. Las versiones publicadas las
  crea GitHub Actions en las dos máquinas a la vez (ver [PUBLICAR.md](PUBLICAR.md)).
- **Ocupa unos 20–40 MB** porque lleva Python dentro.
- **No es "compilar" de verdad**: el código sigue siendo Python; solo va empaquetado. Por eso
  funciona igual que con `python main.py`.

### Crearlo tú

```bash
pip install -r requirements-dev.txt
python -m pytest              # mejor comprobar antes que todo está bien
python tools/build_exe.py
```

El resultado queda en `dist/`: `SwarmPython-X.Y.Z-windows.exe` o `SwarmPython-X.Y.Z-linux`, con
un `.sha256` al lado. `tools/build_exe.py` le pasa a PyInstaller:

- `main.py` como punto de entrada y `--onefile` (un solo archivo);
- `assets/` y `swarm/core/data/` como datos;
- `--windowed`, para que no se abra una ventana de terminal;
- que deje fuera librerías que el juego no usa (numpy, Pillow, pytest, tkinter);
- el icono `assets/icon.ico` en Windows.

Para comprobar el resultado sin abrir el juego: `SwarmPython-X.Y.Z-linux --self-test informe.txt`
escribe en `informe.txt` si tiene la versión, los recursos, los datos de juego y pygame.

### El icono

`assets/icon.png` (ventana del juego), `assets/icon.ico` (Windows, de 16 a
256 px) y `assets/icon.icns` (macOS) se generan con:

```bash
python tools/recursos/make_icon.py assets
```

Es la nave T-77 original sobre una insignia con el anillo azul y amarillo
de Python, a juego con el logo.

---

## Opciones de arranque

```bash
python main.py                  # presentación y menú
python main.py --level 12       # desbloquea y selecciona el nivel 12
python main.py --level -1       # directo a la zona de pruebas
python main.py --fullscreen     # pantalla completa (F11 la alterna en el juego)
```

## Controles

Dos esquemas, como el juego original (Opciones → Control):

| Acción | Teclado | Ratón (original) | Mando |
|---|---|---|---|
| Girar | ← → / A D | La nave apunta hacia el cursor | Stick / cruceta |
| Propulsor | ↑ / W / Mayús izq. | Barra espaciadora | Y, RB o gatillo |
| Disparar | Espacio / Ctrl der. | Botón izquierdo | A |
| Misiles | X / Ctrl izq. | Botón central | X |
| Minas | Z / C | Botón derecho | B |
| Cambiar arma | E / Q, teclas 1–9 | Rueda | LB |
| Cambiar tipo de mina | Tab | Tab | |
| Pausa | P / Esc | Esc | Start |
| Pantalla completa | F11 / Alt+Enter | | |
| Captura / contador de FPS | F12 / F10 | | |

En **Opciones** también se elige el idioma (español / inglés), la dificultad y el volumen de música, efectos y voces.
Opción **Propulsión siempre** (*Always Thrust* del original): la nave acelera
sin pulsar nada. Las teclas se cambian en **Opciones → Controles**. Los
menús también se manejan con el ratón.

## Multijugador en red local (LAN)

Menú principal → **Oleadas y LAN**. Hasta 4 jugadores en la misma red (el
mismo wifi o router; no funciona por Internet).

1. **Anfitrión**: *Crear partida LAN*. Aparece un **código de sala** de 6
   caracteres (letras y números, sin I, O, 0 ni 1 para no confundirlos) y la IP
   de su ordenador. Da igual escribirlo en mayúsculas o minúsculas. Tras 5
   códigos erróneos desde un mismo equipo, ese equipo queda bloqueado un minuto.
2. **Los demás**: *Buscar partidas en la red*, eligen la sala y escriben el
   código. Si no aparece (algunas redes de centros bloquean la difusión),
   *Conectar a una IP...* con la IP que muestra el anfitrión.
3. Cada uno elige nave con ← → en la sala, y el anfitrión pulsa **Empezar**.

En la partida el que pierde todas sus vidas vuelve al empezar la siguiente
oleada; se acaba cuando caen todos a la vez. *Jugar solo* es el mismo modo
para un jugador.

**Cortafuegos**: la primera vez que se crea una sala, Windows pregunta si
deja a Python (o a `SwarmPython.exe`) usar la red: marca **Redes privadas** y
acepta. El juego usa el puerto **TCP 47800** (partida) y **UDP 47801**
(búsqueda de salas). En redes públicas o de centros educativos puede que
estén bloqueados.

## Dónde se guarda la partida

Opciones, progreso, récords, estadísticas y capturas (F12):

- Linux / macOS: `~/.swarm_remake/`
- Windows: `%APPDATA%\SwarmRemake\`

Borra `save.json` para empezar de cero.

---

## Ejecutar las pruebas

```bash
pip install pytest
python -m pytest -v
```

Las pruebas cubren niveles, simulación (inercia, cañones, escudo, enemigos, maza,
misiles, minas, dificultad, zona de pruebas…), guardado, recursos, iconos y
una partida automática en los 102 niveles, la autoprueba del ejecutable y la red LAN (código de sala, fuerza bruta). `tests/test_render.py` abre el
juego con pygame real sin ventana (se salta si pygame no está instalado).

## Reconstruir los recursos desde el juego original (opcional)

```bash
pip install pillow numpy
python tools/recursos/build_assets.py "ruta/a/Swarm Gold/Data.dat" assets
python tools/recursos/make_icon.py assets
python tools/recursos/make_ship.py assets      # llamas de la T66-X y nave Renegade
python tools/recursos/model3d.py assets        # modela en 3D la T66-X y la nave nodriza (unos minutos)
```

---

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| Windows: `"py" no se reconoce` o *"no se encontró Python; ejecutar sin argumentos para instalar desde Microsoft Store"* | Tu Python no está en el PATH (p. ej. el de Laragon). Usa la versión actual de `jugar.bat`, que lo busca solo, o crea `python_path.txt` con la ruta a tu `python.exe`. |
| El juego se cierra sin decir nada | Mira `swarm_error.log` en la carpeta del juego, o abre `jugar.bat consola`. |
| `ModuleNotFoundError: No module named 'pygame'` | pygame no está en el Python con el que ejecutas. Usa `jugar.sh`/`jugar.bat`, activa el entorno (`source .venv/bin/activate`) o elige el intérprete correcto en VS Code. |
| `error: externally-managed-environment` | Usa el entorno virtual o `pip install --user --break-system-packages pygame-ce`. |
| `jugar.sh` no se abre con doble clic | Clic derecho → Propiedades → Permitir ejecutar, o en la terminal `chmod +x jugar.sh && ./jugar.sh`. |
| `No encuentro los recursos en .../assets` | Falta la carpeta `assets/` junto a `main.py`. Descomprime el ZIP completo. |
| No hay sonido, o mensajes `ALSA lib ...` | El ordenador no tiene salida de audio o está ocupada. El juego funciona igual sin sonido. |
| La ventana se ve pequeña | Maximízala o pulsa F11: el juego se dibuja a la resolución real de la ventana, así que se ve nítido a cualquier tamaño. |
| LAN: no aparece ninguna sala | Prueba *Conectar a una IP...*; comprueba que estáis en la misma red y que el cortafuegos deja usar Python en redes privadas. |
| LAN: "código de sala incorrecto" | El código cambia cada vez que se crea una sala: usa el que se ve ahora en la pantalla del anfitrión. |
| Va lento en un monitor 4K | Opciones → Pantalla y gráficos → Efectos visuales: Bajos, o usa una ventana más pequeña. |
| Windows avisa al abrir el `.exe` | El ejecutable no está firmado: "Más información → Ejecutar de todas formas". |
| Linux: "Permiso denegado" al abrir el ejecutable | Falta el permiso de ejecución: `chmod +x SwarmPython-*-linux`. |
| `pip` no descarga nada (red del aula) | Pide que se permita `pypi.org` y `files.pythonhosted.org`, o usa el ejecutable (forma A). |
