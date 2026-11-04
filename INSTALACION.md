# Instalación de Swarm Python

<p align="center"><img src="docs/img/logo.png" width="420" alt="Swarm Python"></p>

Hay cuatro formas de jugar, de más fácil a más técnica:

| Forma | Necesita Python | Para quién |
|---|---|---|
| **Instalador** (`SwarmPython-Setup-X.Y.Z.exe`, Windows) | No | Cualquiera: se instala y **se actualiza solo** |
| **A. Ejecutable** (`SwarmPython.exe`, `SwarmPython`) | No | Cualquiera: doble clic y a jugar |
| **B. Lanzador** (`jugar.sh` / `jugar.bat`) | Sí (se configura solo) | Quien tiene el código y Python instalado |
| **C. A mano** (entorno virtual + `python main.py`) | Sí | Para programar y depurar |

## El instalador (Windows)

1. Descarga `SwarmPython-Setup-X.Y.Z.exe` de la última release en
   <https://github.com/XPro-lab/swarm-python-releases/releases/latest>.
2. Ejecútalo. Se instala solo para tu usuario (no pide permisos de administrador) y crea el
   acceso en el menú Inicio (y, si quieres, en el escritorio).
3. Para desinstalar: *Configuración → Aplicaciones → Swarm Python*. Tus partidas no se borran.

**Actualizaciones automáticas.** Al arrancar, el juego mira en segundo plano si hay una versión
nueva. Si la hay, aparece un aviso bajo el menú: **U** (o clic en el aviso) la descarga y, cuando
está lista, **U** otra vez la instala y reinicia el juego. Solo se instalan versiones **firmadas**
por el proyecto: si alguien manipula una, el juego la rechaza y lo dice. Sin Internet, el juego
funciona igual. Detalles en [ACTUALIZACIONES.md](ACTUALIZACIONES.md).

Windows SmartScreen puede avisar la primera vez porque el instalador no tiene firma de código de
Windows: *Más información → Ejecutar de todas formas*.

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

## A. El ejecutable: qué es y cómo se crea

### ¿Qué es?

Un juego en Python necesita tres cosas para funcionar: el **intérprete de
Python**, las **librerías** (pygame) y **nuestro código y recursos**.
Normalmente quien quiere jugar tiene que instalar las dos primeras.

**PyInstaller** junta las tres en una carpeta: copia el intérprete de
Python, pygame (con sus librerías SDL de gráficos y sonido), nuestro código
ya compilado a *bytecode* y la carpeta `assets/`, y añade un pequeño
programa de arranque (`SwarmPython.exe` en Windows) que pone todo en marcha.
Quien lo reciba no necesita instalar nada: doble clic y juega.

```
dist/SwarmPython/
├── SwarmPython.exe        ← arranque + nuestro código compilado, con nuestro icono
└── _internal/
    ├── python3XX.dll      ← el intérprete de Python
    ├── base_library.zip   ← la biblioteca estándar de Python
    ├── pygame/            ← la librería y sus DLL de SDL (gráficos y sonido)
    ├── swarm/data/        ← parámetros de juego
    └── assets/            ← gráficos, sonidos, niveles...
```

Cosas a tener en cuenta:

- **Un ejecutable por sistema operativo.** PyInstaller empaqueta el Python
  del ordenador donde se ejecuta, así que el `.exe` de Windows se crea en
  Windows y el de Linux en Linux. No se puede crear el de Windows desde
  Linux.
- **Ocupa más** (unos 60–80 MB) porque lleva Python dentro.
- **No es "compilar" de verdad**: el código sigue siendo Python; solo va
  empaquetado. Por eso funciona igual que con `python main.py`.
- Windows SmartScreen o algunos antivirus pueden avisar la primera vez
  porque el ejecutable no está firmado digitalmente: "Más información →
  Ejecutar de todas formas".

### Versión oficial: compilada con Nuitka

Las versiones que se publican no usan PyInstaller sino **Nuitka**, que traduce el código Python a
C y lo compila: el ejecutable no lleva el *bytecode* de Python, así que sacar el código es mucho más
difícil (y arranca algo más rápido). Lo hace GitHub Actions con `tools/build_nuitka.py`, que deja
el resultado en el mismo sitio (`dist/SwarmPython/`), y después ejecuta la autoprueba del `.exe`
(`SwarmPython.exe --self-test informe.txt`: recursos, clave pública, cryptography y pygame).

Para compilarlo tú: `pip install -r requirements-dev.txt` y `python tools/build_nuitka.py`. Tarda
10-20 minutos y necesita un compilador de C (Visual Studio; si no lo hay, Nuitka ofrece
descargar uno). Para una prueba rápida sigue sirviendo PyInstaller, como se explica a continuación.

### Cómo se crea

```bash
./build.sh          # Linux / macOS
build.bat           # Windows (doble clic)
```

El script instala lo necesario (`requirements-dev.txt`), **pasa las
pruebas** (si alguna falla, no genera nada) y ejecuta PyInstaller con la
receta `swarm_python.spec`. El resultado queda en `dist/SwarmPython/`.
En Windows, si tienes [Inno Setup 6](https://jrsoftware.org/isdl.php), `build.bat` crea además
el instalador `dist/SwarmPython-Setup-X.Y.Z.exe` (receta `installer/swarm.iss`).
Las versiones oficiales no se crean a mano: las publica GitHub Actions (ver
[ACTUALIZACIONES.md](ACTUALIZACIONES.md)).

La receta `swarm_python.spec` indica:

- `main.py` como punto de entrada;
- que se incluyan `assets/` y `swarm/data/`;
- que se excluyan librerías que el juego no usa (numpy, Pillow, pytest) para
  que pese menos;
- `console=False` para que no se abra una ventana de terminal;
- el icono `assets/icon.ico` (Windows) o `assets/icon.icns` (macOS, donde
  además crea `SwarmPython.app`).

`main.py` sabe si se está ejecutando empaquetado (`sys._MEIPASS`) para
encontrar los recursos dentro de `_internal/`.

**Un solo archivo**: con `pyinstaller --onefile --windowed --icon assets/icon.ico --add-data "assets:assets" --add-data "swarm/data:swarm/data" main.py`
(en Windows, `;` en lugar de `:`) se obtiene un único `.exe`, más cómodo de
enviar pero que tarda más en arrancar porque se descomprime cada vez.

### El icono

`assets/icon.png` (ventana del juego), `assets/icon.ico` (Windows, de 16 a
256 px) y `assets/icon.icns` (macOS) se generan con:

```bash
python tools/make_icon.py assets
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
una partida automática en los 102 niveles, el actualizador (firmas, manifiestos
manipulados, descargas, redirecciones) y la red LAN (código de sala, fuerza bruta). `tests/test_render.py` abre el
juego con pygame real sin ventana (se salta si pygame no está instalado).

## Reconstruir los recursos desde el juego original (opcional)

```bash
pip install pillow numpy
python tools/build_assets.py "ruta/a/Swarm Gold/Data.dat" assets
python tools/make_icon.py assets
python tools/make_ship.py assets      # llamas de la T66-X y nave Renegade
python tools/model3d.py assets        # modela en 3D la T66-X y la nave nodriza (unos minutos)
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
| `pip` no descarga nada (red del aula) | Pide que se permita `pypi.org` y `files.pythonhosted.org`, o usa el ejecutable (forma A). |
