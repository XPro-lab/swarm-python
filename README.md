<p align="center"><img src="docs/img/logo.png" width="480" alt="Swarm Python"></p>

# Swarm Python

Remake jugable de **Swarm Gold** (Reflexive Entertainment) en Python + pygame,
con los **gráficos, sonidos, música, voces e interfaz originales** y los
**101 niveles originales**, leídos directamente de sus archivos.

<p align="center">
  <img src="docs/img/icono.png" width="96" alt="Icono"><br>
  <img src="docs/img/menu.png" width="400" alt="Menú">
  <img src="docs/img/partida.png" width="400" alt="Partida">
  <img src="docs/img/partida_maza.png" width="400" alt="Nivel con maza">
  <img src="docs/img/puntuacion.png" width="400" alt="Puntuación">
  <img src="docs/img/zona_pruebas.png" width="400" alt="Zona de pruebas">
  <img src="docs/img/opciones.png" width="400" alt="Opciones">
</p>

## Empezar

Doble clic en **`jugar.sh`** (Linux/macOS) o **`jugar.bat`** (Windows): la
primera vez prepara Python y pygame solo. O a mano:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Para repartirlo sin que haga falta Python: `./build.sh` o `build.bat` crean un
ejecutable con icono (ver [INSTALACION.md](INSTALACION.md#a-el-ejecutable-qué-es-y-cómo-se-crea)).

Instrucciones detalladas y solución de problemas: **[INSTALACION.md](INSTALACION.md)**.
Cómo se hizo (ingeniería inversa, arquitectura, pruebas): **[COMO_LO_HICIMOS.md](COMO_LO_HICIMOS.md)**.

## Cómo se juega

Pilotas la T-77 (o una de las dos naves nuevas, ver [Naves](#naves)), una nave con inercia en un sector del espacio que da la
vuelta por los bordes. Según el nivel:

- **EZT**: recoge todos los cristales EZT. Los Harvester intentan robarlos;
  si destruyes al ladrón, lo suelta. Después entra en el portal de salida.
- **Elimínalos a todos**: cuando terminan las oleadas y no queda nadie, se
  abre el portal.
- **Bonus**: recoge todo lo que puedas antes de salir.

El escudo es tu vida: si la barra se vacía, pierdes una nave. Cuanto antes
termines, más bonus de tiempo.

**Oleadas y LAN** (nuevo): oleadas infinitas cada vez más duras, solo o con
hasta 4 jugadores en la misma red local. Además de los bichos del original
aparecen **naves enemigas** pilotadas y, cada 5 oleadas, **naves nodriza**
que sueltan cazas. Ver [INSTALACION.md](INSTALACION.md#multijugador-en-red-local-lan).

| Acción | Teclado | Ratón (como el original) | Mando |
|---|---|---|---|
| Girar | ← → / A D | La nave apunta al cursor | Stick |
| Propulsor | ↑ / W / Mayús izq. | Espacio | Y / RB |
| Disparar | Espacio | Botón izquierdo | A |
| Misiles | X / Ctrl izq. | Botón central | X |
| Minas | Z / C | Botón derecho | B |
| Cambiar arma | E / Q / 1–9, 0 (riel) | Rueda | LB |
| Pausa | P / Esc | Esc | Start |

El esquema se elige en **Opciones → Control**, junto con la **dificultad**
original (Kids Mode, Normal, Hard, Insane) y la propulsión automática.

## Naves

| | Nave | Cómo es |
|---|---|---|
| <img src="docs/img/naves/t77.png" width="96" alt="T-77"> | **T-77** — nave de asalto | La original: equilibrada, resistente y fiable. Dos cañones y dos motores. |
| <img src="docs/img/naves/t66x.png" width="96" alt="T66-X"> | **T66-X** — interceptor *(nueva)* | Evolución de la T-77, modelada en 3D con las texturas originales: más rápida y ágil, dispara un 22 % más deprisa, pero tiene 70 de escudo. Plasma azul en los motores. |
| <img src="docs/img/naves/t88.png" width="96" alt="T-88"> | **T-88 Titán** — nave pesada *(nueva)* | Blindaje de acero y **cuatro motores**: lenta (400 de velocidad máxima) y poco ágil, dispara un poco más despacio, pero tiene 140 de escudo y recibe un 20 % menos de daño. |

Se elige en el hangar antes de despegar (también en las partidas LAN).

## Armas y objetos

Todo se recoge volando por encima del objeto. Las armas se guardan (se pierden al perder la
nave; los misiles y minas no) y se eligen con el selector de arriba a la izquierda o con las
teclas 1–9 y 0. Los valores exactos están en `swarm/data/gameplay.json`.

### Armas

| | Arma | Tecla | Descripción |
|---|---|---|---|
| <img src="docs/img/armas/plasma.png" width="56" alt="Plasma"> | **Cañones de plasma** | 1 | El arma de serie: un disparo por cada uno de los dos cañones. Cadencia media, daño 1. Siempre la tienes. |
| <img src="docs/img/armas/laser_rojo.png" width="56" alt="Láser rojo"> | **Láseres rojos** | 2 | Dos rayos rápidos (900) y más dañinos (1,5) con la mayor cadencia del juego. |
| <img src="docs/img/armas/laser_cuadruple.png" width="56" alt="Láser cuádruple"> | **Láser cuádruple** | 3 | Cuatro rayos verdes en paralelo: cubre una franja ancha delante de la nave. |
| <img src="docs/img/armas/dispersion.png" width="56" alt="Dispersión"> | **Cañón de dispersión** | 4 | Seis proyectiles en abanico: poco daño cada uno, ideal contra grupos y enemigos rápidos. |
| <img src="docs/img/armas/riel.png" width="56" alt="Riel"> | **Cañón de riel** *(nuevo)* | 0 | Un proyectil de energía muy rápido (1500) y potente (daño 3) que **atraviesa** a todos los enemigos que encuentra. Cadencia lenta. |
| <img src="docs/img/armas/misil_rojo.png" width="56" alt="Misil rojo"> | **Misiles rojos** | 5 | Misil teledirigido pesado: daño 6 y explosión grande (radio 90). 6 por recogida. |
| <img src="docs/img/armas/misil_azul.png" width="56" alt="Misil azul"> | **Misiles azules** | 6 | Más rápido y manejable que el rojo, explosión menor. 8 por recogida. |
| <img src="docs/img/armas/misil_enjambre.png" width="56" alt="Enjambre"> | **Misiles enjambre** | 7 | Salen de tres en tres, giran muy cerrado y persiguen al enemigo más cercano. 21 por recogida. |
| <img src="docs/img/armas/mina.png" width="56" alt="Mina"> | **Minas** | 8 | Se dejan detrás de la nave y estallan al paso de un enemigo (daño 8, radio 140). Duran 25 s. |
| <img src="docs/img/armas/mina_electrica.png" width="56" alt="Mina eléctrica"> | **Minas eléctricas** | 9 | Descarga que hace poco daño pero **aturde** 2,5 s a todo lo que alcanza. |
| <img src="docs/img/armas/maza.png" width="56" alt="Maza"> | **Maza** | — | En algunos niveles la nave arrastra una bola con cadena: golpea más fuerte cuanto más rápido va. |
| <img src="docs/img/armas/dron.png" width="56" alt="Dron"> | **Dron compañero** | — | Un dron orbita la nave y dispara solo al enemigo más cercano durante 40 s. |

### Objetos

| | Objeto | Descripción |
|---|---|---|
| <img src="docs/img/armas/escudo.png" width="56" alt="Escudo"> | **Escudo** | Recarga parte del escudo (la barra de arriba). |
| <img src="docs/img/armas/vida.png" width="56" alt="Vida extra"> | **Vida extra** | Una nave más. |
| <img src="docs/img/armas/ezt.png" width="56" alt="EZT"> | **EZT** | El cristal que hay que recuperar en los niveles EZT. |
| <img src="docs/img/armas/nova.png" width="56" alt="Bomba nova"> | **Bomba nova** *(nuevo)* | Al recogerla estalla una onda expansiva (radio 430) que daña a todos los enemigos cercanos (más a las naves nodriza) y borra sus disparos. |
| <img src="docs/img/armas/posquemador.png" width="56" alt="Posquemador"> | **Posquemador** *(nuevo)* | 10 s con un 60 % más de empuje, un 35 % más de velocidad máxima y giro más rápido. |
| <img src="docs/img/armas/reflector.png" width="56" alt="Reflector"> | **Reflector** *(nuevo)* | 8 s con una burbuja hexagonal: no recibes daño y los disparos enemigos rebotan y se convierten en tuyos. |
| <img src="docs/img/armas/iman.png" width="56" alt="Imán"> | **Imán** *(nuevo)* | 15 s atrayendo hacia la nave las mejoras y los EZT de alrededor (radio 480). |

Los objetos nuevos aparecen mezclados con los del original (un 30 % de las mejoras, ajustable
en `new_goodies`) en todos los niveles y oleadas, y se pueden probar en la zona de pruebas. Las
mejoras con tiempo se ven en el HUD con una barra que se vacía.

## Contenido

- 8 enemigos con el comportamiento descrito en el juego original: Harvester,
  Seed Layer, Clag Scout, EZT Guard, Clag Bot (kamikaze), Defense Drone,
  Electro Drone (aura eléctrica) y Death Worm (cuerpo segmentado).
- La T-77 dispara por **sus dos cañones**, como en el original.
- 5 armas (una nueva), 3 tipos de misiles teledirigidos, minas y minas eléctricas que
  aturden, dron compañero, escudo, vidas extra y 4 objetos nuevos (ver la tabla). Las armas recogidas se
  guardan y se cambia entre ellas con el selector original.
- **Nivel −1, zona de pruebas**: todas las mejoras a mano, enemigos de
  cualquier tipo a demanda, maza activable, enemigos inofensivos y munición
  infinita.
- **Maza** con física de cadena (Verlet) en los niveles que la usan.
- Asteroides que se parten en trozos.
- Destellos de disparo, impactos, estelas de misiles e indicadores de
  dirección al EZT/portal y al enemigo más cercano.
- Interfaz original a 800×600: barra de escudo, selector de armas, radar,
  contador de EZT, cuenta atrás, pantalla de puntuación, Game Over.
- Menú (también con ratón), selección de nivel con progreso guardado,
  récords y estadísticas, ayuda con los paneles originales, créditos,
  opciones (dificultad, esquema de control, volumen, pantalla completa,
  teclas configurables), soporte de mando y capturas con F12.
- Icono propio para la ventana y el ejecutable.
- **Gráficos modernizados**: fondo por capas con paralaje, brillos, partículas, sacudida de cámara,
  cámara con adelanto, destello de daño, puntos flotantes y avisos. Calidad ajustable.
- **Interfaz**: español e inglés, HUD de tamaño ajustable, transiciones, opciones desde la pausa,
  selector de nivel con el camino en espiral original.
- **Sonido**: estéreo según la posición, atenuación por distancia, motor en bucle, aviso de escudo
  bajo, música según el tipo de nivel con fundidos y volumen de voces aparte.
- **Pantalla**: gráficos siempre nítidos, ventana redimensionable, pantalla completa sin bordes (F11 / Alt+Enter), formato
  original 800x600 o panorámico 16:9, VSync, límite de FPS, monitor.

## Estructura

```
main.py                    punto de entrada
swarm/                     el juego
  sim.py                   simulación pura (sin pygame)
  level.py                 lector de niveles .ini originales
  data/gameplay.json       parámetros ajustables (vida, velocidad, daño...)
  gfx.py                   dibujo a resolución real (escala, texto, luz, cristal)
  render.py / game.py      dibujo, HUD y pantallas
  controls.py / save.py    controles, mando, guardado y récords
  net.py / lan_ui.py       multijugador LAN (red) y sus pantallas
  spatial.py / config.py   rejilla de colisiones y configuración
assets/                    recursos extraídos del juego original
tools/                     extracción de recursos, logo, icono, modelador 3D de naves y objetos,
                           imágenes de la documentación, acceso directo
jugar.sh / jugar.bat       lanzadores de un clic
build.sh / build.bat       crear el ejecutable (swarm_python.spec)
tests/                     pruebas (pytest)
docs/img/                  imágenes de la documentación (armas/, naves/)
```

## Desarrollo

```bash
pip install -r requirements-dev.txt
python -m pytest -v                 # 106 pruebas
./build.sh                          # ejecutable en dist/ (Windows: build.bat)
```

Para cambiar la dificultad, edita `swarm/data/gameplay.json`. Las pruebas se
ejecutan automáticamente en GitHub Actions al subir cambios (ver
`.github/workflows/tests.yml`).

Estado de las mejoras e ideas: [MEJORAS.md](MEJORAS.md). Normas, rendimiento y seguridad:
[ESTANDARES.md](ESTANDARES.md).

---

Juego original: Swarm Gold © Reflexive Entertainment. Este remake es un
proyecto educativo.
