# Cómo lo hicimos

Memoria técnica del remake: de un instalador de 1998 a un juego completo en
Python con los gráficos, sonidos y niveles originales.

<p align="center"><img src="docs/img/logo.png" width="420" alt="Swarm Python"></p>

---

## 1. Punto de partida: un instalador de la demo

Empezamos con los archivos de un CD antiguo: `SETUP.EXE`, `SETUP.INS`,
`_SETUP.DLL`, `_INST32I.EX_`… y un `_SETUP.1` de 38 MB.

- `SETUP.INI` decía `AppName=SWARM Demo` y `SETUP.ISS` instalaba en
  `c:\games\swarm demo`: era el instalador **InstallShield 3** de la demo de
  **SWARM** (Reflexive Entertainment, 1998).
- `SETUP.PKG` listaba el contenido real: `SwarmDmo.exe`, `SWARM.CFG`,
  `Readme.txt`… todo comprimido dentro de `_SETUP.1`.

Conclusión: los archivos del instalador no sirven para un remake; lo que
importa son los recursos del juego. Buscamos una versión mejor y
conseguimos la versión completa (*RIP*), que resultó ser **Swarm Gold**, el
remake de 2008 de la propia Reflexive, con mejores gráficos.

```
Swarm Gold/
├── Swarm Gold.exe   86 KB   lanzador
├── Data3.bin        2.2 MB  DLL con el código del juego (C++ compilado)
├── d3dx8d.dll               DirectX 8
└── Data.dat         26 MB   ← todos los recursos
```

## 2. Data.dat: un ZIP sin índice

Al mirar los primeros bytes de `Data.dat` apareció `PK\x03\x04`, la firma
de un archivo ZIP. Pero `unzip` se negaba a abrirlo:

```
unzip: cannot find zipfile directory
```

Un ZIP tiene dos partes: cada archivo con su **cabecera local** y, al final,
un **directorio central** (el índice). A este le faltaba el índice. La
solución fue recorrer el archivo buscando cada `PK\x03\x04`, leer su
cabecera (método de compresión, tamaño, nombre) y descomprimir el bloque
con `zlib` (deflate "crudo", `wbits=-15`).

```python
ver, flag, metodo, t, d, crc, csize, usize, nlen, elen = struct.unpack("<HHHHHIIIHH", cabecera)
datos = zlib.decompress(bloque, -15)
```

Resultado: **515 archivos** (`tools/extract.py`).

| Tipo | Cantidad | Qué es |
|---|---|---|
| `.Sequence` | 148 | Animaciones (sprites) |
| `.Frame` | 73 | Imágenes sueltas (interfaz, pantallas, fuentes) |
| `.ini` | 103 | **Niveles** en texto plano |
| `.ogg` | 92 | Música, efectos y voces |
| `.txt` | 90 | Metadatos y créditos |

Los niveles y el audio se podían usar directamente. Los gráficos no.

## 3. Ingeniería inversa del formato de los gráficos

### 3.1 La cabecera

Los primeros bytes de `Scout.Sequence`:

```
01 | 1b030000 | b2120000 | 78 da ...
```

`78 da` es el inicio típico de un bloque zlib. Delante hay un byte `01` y dos
enteros de 32 bits: el tamaño comprimido (`0x31b` = 795) y el descomprimido
(`0x12b2` = 4786). Al descomprimirlo salió **texto**:

```
CSequence
{
	Frames Per Second=15
	Blit Type=Transparent Mask
	...
}
CSequenceFrameInfoList
{
	Frame Info=CFrameInfo
	{
		Left=0  Top=0  Right=63  Bottom=42
		UpperLeftXOffset=-34  UpperLeftYOffset=-22
	}
	...
```

Es decir: una hoja de sprites (*sprite sheet*) con todos los frames en fila,
el rectángulo de cada uno y su punto de anclaje. Justo detrás venía un
segundo bloque: `01 01 | tamaño comprimido | 497840 | zlib…`.

### 3.2 El tamaño delata el formato de los píxeles

La hoja medía 1778 × 70 píxeles (el máximo de `Right` y `Bottom`):

```
1778 × 70 × 4 = 497 840 bytes   ← exactamente el tamaño descomprimido
```

4 bytes por píxel: **RGBA**. Pero al pintarlo directamente salió ruido de
colores. Mirando los bytes había muchos valores pequeños como `ff fe fd`
(−1, −2, −3): parecían **diferencias** entre píxeles. Probamos cuatro
hipótesis y las pintamos lado a lado:

| Hipótesis | Resultado |
|---|---|
| RGBA intercalado, diferencias por fila | ruido |
| 4 planos separados, sin diferencias | se intuían contornos |
| **4 planos separados, diferencias acumuladas por fila** | casi perfecto, con una línea mala |
| **4 planos separados, diferencias acumuladas sobre todo el plano** | **perfecto** |

El formato es: primero todos los valores de R, luego los de G, luego B y
luego A, y cada byte guarda la diferencia con el anterior (compresión
*delta*, que hace que zlib comprima mucho mejor). En código son tres líneas
con numpy:

```python
planos = np.frombuffer(raw, np.uint8).reshape(4, -1)
planos = np.cumsum(planos, axis=1, dtype=np.uint64).astype(np.uint8)   # deshacer el delta
imagen = planos.reshape(4, alto, ancho).transpose(1, 2, 0)            # RGBA
```

### 3.3 El fondo que se llamaba "azul sobre negro" y salía naranja

Las primeras imágenes parecían correctas, pero el fondo `Blue On Black`
salía naranja. El propio nombre del archivo nos dijo que teníamos el rojo y
el azul cambiados: el orden de los planos es **R, G, B, A**, no B, G, R, A.

### 3.4 Los archivos que fallaban

Con eso salían 143 de 221 gráficos. Los demás tenían dos problemas:

1. **Un fallo nuestro**: localizábamos el bloque zlib buscando el byte
   `0x78`, y en algunos archivos ese byte aparecía antes, dentro del campo de
   tamaño. Se arregló leyendo la cabecera de forma estricta (marca + dos
   tamaños) en lugar de buscar.
2. **Los `.Frame`** tienen otro formato: no llevan texto y empiezan por dos
   enteros con signo (posición X, Y; por ejemplo `c5ffffff` = −59), luego el
   bloque de imagen y al final el ancho y el alto.

Con ambos cambios: **221 de 221 gráficos convertidos** (`tools/seq2png.py`).

### 3.5 Especificación final

```
.Sequence
  [01][csize u32][rsize u32][zlib → texto: FPS y lista de frames]
  [01 01][csize u32][rsize u32][zlib → imagen]

.Frame
  [x i32][y i32][01 01][csize u32][rsize u32][zlib → imagen][ancho u32][alto u32]

imagen = plano R + plano G + plano B + plano A (ancho×alto bytes cada uno)
         cada plano codificado como diferencias acumuladas
```

Cada gráfico se guarda como PNG + un JSON con los frames, el anclaje y los
FPS.

### 3.6 ¿Hacia dónde apunta cada frame?

Las naves y enemigos tienen 32 frames, uno por dirección, pero no sabíamos
cuál era el 0 ni el sentido de giro. Lo resolvimos con la **llama del
motor** (`Ship Thrust`, 384 frames): su anclaje indica dónde está la llama
respecto al centro de la nave, y la nave apunta en sentido contrario.
Calculando el ángulo de cada frame salió que:

- son 3 animaciones × 32 direcciones × 4 subframes;
- el frame `k` apunta a `k · 11,25°`, empezando hacia la derecha y girando
  en sentido horario en pantalla.

## 4. Los niveles

Los 103 `.ini` son texto legible:

```ini
[START RULES]
LEVEL NAME = Testing The Neutral Zone
NUM EZT = 9
NUM BONUS SECONDS = 100
MIN NUM DEBRIS = 10
GOODY RED LASER FACTOR = 5

[WAVE 1 RULES]
MAX BAD GUYS = 10
GUYS PER MINUTE = 30
HARVESTER FACTOR = 20
SEED LAYER FACTOR = 10

[ADDITIONAL WAVE 2 RULES]
START TIME = 60
...
```

- Las oleadas `ADDITIONAL` **heredan** los valores de la anterior y solo
  cambian lo que indican.
- Los `FACTOR` son pesos relativos: con Harvester 20 y Seed Layer 10, dos de
  cada tres enemigos son Harvesters.
- El comentario de los archivos dice que los tiempos están "en minutos",
  pero valores como `START TIME = 300` solo tienen sentido en segundos.
- Hay tres tipos de nivel: recoger EZT, eliminarlos a todos y bonus.
- `Level Reference.ini` es la plantilla del editor de niveles y se excluye.

El juego lee los niveles originales tal cual (`swarm/level.py`).

## 5. Lo que nos contó el código compilado

Los parámetros de juego (velocidades, vida de cada enemigo…) están
compilados dentro de `Data3.bin` y no se pueden leer directamente. Pero
buscando las cadenas de texto de la DLL encontramos las **descripciones
originales de cada enemigo** y la ayuda del juego:

> *"Seed layers enjoy the warm radiance of EZT […]. They are non-mobile but
> will spit young seeds at unwary ships."*

> *"Harvesters aren't very smart and they don't care about you unless you
> get in their way."*

> *"Suicidal and very dangerous. Clag bots don't have much of a mind but they
> do hate you."*

> *"The blue circle that moves around your ship shows you where the closest
> EZT or exit gate is located."*

> *"Your ship will never blow up when you lose all your shields."*

Con ellas corregimos comportamientos que habíamos supuesto mal (los Seed
Layer no se mueven, los Harvester ignoran al jugador, los Clag Bot son
kamikazes), supimos que el escudo es una barra de energía, añadimos los
indicadores de dirección y la opción de nave indestructible, y los textos
traducidos forman la pantalla de **Ayuda**, que usa los paneles ilustrados
originales (`Help Panes`).

## 6. Arquitectura del juego

```
main.py                 punto de entrada
swarm/level.py          lector de los .ini originales
swarm/sim.py            simulación pura: física, IA, armas, oleadas, objetivos
swarm/spatial.py        rejilla espacial para colisiones
swarm/config.py         carga swarm/data/gameplay.json
swarm/data/gameplay.json  todos los parámetros ajustables
swarm/assets.py         carga de sprites, fuente, sonido y música
swarm/render.py         dibujo del mundo y del HUD original
swarm/controls.py       teclado configurable, ratón (como el original) y mando
swarm/save.py           opciones, progreso y récords
swarm/game.py           bucle principal y pantallas
tools/                  extracción y conversión de recursos
tests/                  51 pruebas con pytest
```

Decisiones importantes:

**Simulación separada del dibujo.** `sim.py` no importa pygame: recibe un
`Input` (qué teclas hay pulsadas) y actualiza el estado. Así se puede probar
sin ventana, jugar los 102 niveles en segundos con un piloto automático y,
en el futuro, entrenar una IA sobre ella.

**Mundo toroidal.** El mapa (2600 × 1950) da la vuelta por los bordes. Todas
las distancias usan `wrap_delta`, que calcula la diferencia más corta:

```python
def wrap_delta(d, size):
    return (d + size / 2) % size - size / 2
```

**Paso fijo de simulación.** La física avanza siempre en pasos de 1/120 s,
independientemente de los FPS. Si un frame tarda más, se hacen varios pasos.
El juego se comporta igual en un ordenador rápido que en uno lento.

**Rejilla espacial.** En lugar de comparar cada disparo con cada enemigo y
cada asteroide, cada objeto se guarda en la celda de 128 px que ocupa y
solo se comparan los de celdas vecinas. La simulación de los 102 niveles
pasó a ir más de dos veces más rápida.

**Parámetros en JSON.** Vida, velocidad, cadencia, daño, munición… están en
`swarm/data/gameplay.json`. Se puede ajustar la dificultad sin tocar código.

**La maza.** Una cadena de eslabones simulada con **integración de Verlet**:
cada punto guarda su posición actual y la anterior (la velocidad es la
diferencia), y después se corrigen las distancias entre eslabones varias
veces por paso. La bola pesa más que los eslabones, y el daño que hace
depende de su velocidad.

**Comportamientos.** Cada enemigo gira con velocidad limitada hacia un
ángulo objetivo que depende de su tipo: los Harvester buscan EZT, los EZT
Guard orbitan su cristal y solo atacan si te acercas, los Defense Drone te
rodean, el Death Worm apunta a donde vas a estar (predicción por
velocidad)… Además todos se separan entre sí para no amontonarse, lo que da
el efecto de enjambre.

## 7. La interfaz original

Con los 221 gráficos convertidos pudimos reconstruir la interfaz original a
800 × 600 (la resolución del juego; pygame la escala a la ventana):

- barra de escudo, selector de armas con sus iconos, contador de EZT y
  vidas;
- radar con su marco, la cuenta atrás del bonus y la pantalla de
  puntuación;
- fondos de menú y de selección de nivel, botones, Game Over y paneles de
  ayuda.

Medimos sobre las imágenes dónde estaban los huecos (por ejemplo, las ocho
casillas del selector de armas o la zona negra de la pantalla de
puntuación) para colocar encima los datos.

Las fuentes de mapa de bits del juego no traían tabla de anchos de letra,
pero su cabecera indicaba que se generaron a partir de
`True Types/!default.ttf`. Usamos directamente esa fuente TrueType.

## 8. El logo SWARM / PYTHON

El logo original es la palabra SWARM con letras anchas de trazo grueso,
esquinas redondeadas, textura metálica roja, bisel y contorno oscuro. Para
"PYTHON" (`tools/make_logo.py`):

1. Cada letra se define como trazos geométricos (rectas y arcos) en una caja
   de 1,25 × 1, imitando el diseño de SWARM.
2. Se dibujan a 4× de resolución con el mismo grosor relativo y se reducen
   para suavizar los bordes.
3. Se aplica el acabado: textura con ruido suavizado, degradado del **azul
   de Python (#3776AB)** al **amarillo (#FFD43B)**, como las dos serpientes
   del logo de Python, luz arriba y sombra abajo, bisel, contorno y sombra.
4. Se coloca debajo de SWARM, como "GOLD" en Swarm Gold.

## 9. Cómo lo probamos

- **Pruebas automáticas** (`pytest`): 51 pruebas de niveles, física,
  cañones, enemigos, armas, maza, dificultad, zona de pruebas, guardado,
  recursos y dibujo.
- **Partida automática**: un piloto que apunta y dispara juega 8 segundos de
  cada nivel; ningún nivel puede dar error.
- **Capturas sin pygame**: en el entorno de desarrollo no se podía instalar
  pygame, así que escribimos un sustituto mínimo basado en Pillow que
  implementa las funciones que usa el juego y guarda la pantalla como PNG.
  Así revisamos visualmente cada pantalla. `tests/test_render.py` hace la
  misma prueba con pygame real en modo sin ventana.
- **Integración continua**: `.github/workflows/tests.yml` ejecuta las
  pruebas en Linux y Windows con cada *push* al repositorio.
- **Reproducibilidad**: `tools/build_assets.py` reconstruye la carpeta
  `assets/` desde el `Data.dat` original y el resultado es idéntico byte a
  byte.

## 10. Versión 2: más fidelidad al original

### Los controles originales, sacados de la DLL

Buscando más cadenas en `Data3.bin` aparecieron los textos de ayuda y de
opciones del juego:

```
T-77's can be flown with the mouse by moving the mouse in the direction that
you want to fly and pressing the 'Space Bar'.
Press Space Bar To Thrust          Press Left Shift To Thrust
Press Right Mouse Button To Use Mines    Press Z Key To Use Mines
Always Thrust      Mouse Button    Wheel Up    Wheel Down
&Difficulty:  Kids Mode / Normal / Hard / Insane
```

Con eso reconstruimos los dos esquemas del original:

- **Ratón**: la nave gira (rápido, pero con velocidad limitada) hacia la
  dirección del cursor respecto al centro de la pantalla, la barra
  espaciadora propulsa, el botón izquierdo dispara, el derecho suelta
  minas y la rueda cambia de arma. En la partida se dibuja el cursor de
  dirección original (`DirCursor`) y en los menús la flecha original
  (`MouseCursor`). Los menús también se usan con el ratón: cada pantalla
  registra zonas clicables al dibujarse.
- **Teclado**: Mayús izquierda propulsa y Z suelta minas, como el original.
- **Always Thrust** y los cuatro **niveles de dificultad** (Kids Mode es el
  antiguo "la nave nunca explota").

### Los dos cañones

El destello de disparo original (`Default Shot Flash`) tiene 32 direcciones
× 4 frames. Al buscar las manchas de luz en cada frame salen **dos**, a unos
12 px por delante del centro y ±21 px a los lados, en todas las direcciones:
son los dos cañones de la T-77. Ahora cada arma dispara desde ellos:

| Arma | Disparos |
|---|---|
| Cañones de plasma | 1 por cañón |
| Láseres rojos | 1 por cañón |
| Láser cuádruple | 2 por cañón |
| Cañón de dispersión | 3 por cañón en abanico |

### El selector de armas

El selector original tiene 6 casillas cuadradas (3 armas + 3 misiles) y 2
redondas (minas), y existen los sonidos "Switch Guns" y "Switch Mine": las
armas recogidas se guardan y se cambia entre ellas. Lo implementamos así
(rueda, Q/E o teclas 1–9) y el HUD muestra los iconos de lo que tienes, lo
seleccionado resaltado y la munición.

### Nivel −1: zona de pruebas

Un nivel creado en código (`sandbox_level()`), no en un `.ini`: todas las
mejoras en círculo alrededor de la nave (reaparecen al alejarte), asteroides
que se regeneran y EZT de prueba. Con F1–F6 o con el ratón en su panel se
traen enemigos de cualquier tipo, se dan todas las armas con munición
infinita, se activa la maza, se quitan los enemigos o se vuelven
inofensivos. La nave no puede explotar. Sirve para probar y para enseñar el
juego en la presentación.

### Icono y ejecutable

`tools/make_icon.py` genera el icono a partir del sprite original de la nave
(con su llama), sobre una insignia con el anillo azul y amarillo de Python.
Se guarda en PNG (ventana del juego), ICO multi-tamaño (Windows) e ICNS
(macOS). La receta de PyInstaller lo asigna al ejecutable. `jugar.sh` /
`jugar.bat` preparan el entorno la primera vez y `tools/install_desktop.sh`
crea el acceso directo en Linux.

## 11. Modernización: pantalla y efectos

### El fallo de los planetas que desaparecían

El fondo se mueve más despacio que la nave (paralaje, al 60 %) para dar
profundidad. Pero las nebulosas se recolocaban con el tamaño del mundo
(2600 px): al cruzar el borde, la nave "salta" 2600 px y el fondo saltaba
2600 × 0,6 ≈ 1560 px, así que el planeta que tenías debajo desaparecía de
golpe. Además se recortaba mirando solo el centro de cada imagen con 260 px
de margen, y hay planetas de 480 px.

La solución es una **cámara desenrollada**: además de la posición de la
cámara en el mundo (que da la vuelta), se acumula cuánto se ha movido de
verdad (`ucx += wrap_delta(nueva - anterior)`), que nunca salta. El fondo usa
esa cámara, cada capa tiene su propio periodo de repetición y cada planeta se
recorta según su tamaño real.

### Ventana, pantalla completa y formato panorámico

En la primera versión, con `pygame.SCALED`, el juego se dibujaba a una
resolución lógica (800×600 o 1066×600) y SDL ampliaba la imagen final a la
ventana (en la versión 3 esto cambió: ver la sección 14). `RESIZABLE` permite redimensionar y maximizar, y la pantalla
completa es "de escritorio" (no cambia la resolución del monitor). En
panorámico, la partida y el HUD usan todo el ancho y los menús se dibujan
en un lienzo de 800×600 que se centra sobre el fondo escalado, así que las
pantallas originales sirven para los dos formatos.

### Efectos

La simulación sigue sin saber nada de gráficos: solo deja avisos
(`world.vfx`, por ejemplo `("explode", x, y, tamaño)`) y el renderizador los
convierte en partículas, ondas, sacudidas y textos. Los brillos son halos
radiales precalculados que se dibujan con **mezcla aditiva** (`BLEND_ADD`):
sumar luz sobre la imagen da el efecto de resplandor. La intensidad se
cuantiza en 8 niveles para poder guardarlos en caché.

## 12. Interfaz y sonido

**Gráficos nítidos.** SDL escala la imagen lógica a la ventana con un filtro;
el lineal emborrona. Se fuerza el de vecino más próximo
(`SDL_RENDER_SCALE_QUALITY=0`), que mantiene los píxeles definidos.

**Los dos motores.** Igual que con los cañones: en cada una de las 32
direcciones de la llama original (`Ship Thrust`) se separan las dos llamas
por su posición lateral y se calcula el centro de cada una. El humo y las
chispas salen de esos dos puntos.

**Selector de nivel.** `LevelSelectButtonPositions.Object.txt` define el
"Progress Path" del original: un punto inicial y 11 curvas de Bézier
cuadráticas (control y final). Se muestrea la curva, se calcula su longitud y
se reparten 10 niveles por página a distancias iguales.

**Idiomas.** Casi todo el texto pasa por una única función de dibujo, que
lo traduce: primero la frase completa y, si no está, por fragmentos (así
funcionan textos con números, como "Nivel 14: …"). La ayuda en inglés usa
los textos originales del juego.

**Sonido posicional.** La simulación ya no pide solo el nombre del sonido,
sino también dónde ocurre. El juego calcula su posición en pantalla
respecto a la nave: la horizontal decide el reparto izquierda/derecha (ley
de potencia constante, `cos`/`sin`) y la distancia baja el volumen. Para
que los disparos rápidos no saturen, cada sonido tiene un intervalo mínimo
y como mucho 3 copias a la vez. El aviso de escudo bajo es un pitido
generado por código (seno de 880 Hz con envolvente), porque el juego
original no trae ninguno.

## 13. Limitaciones conocidas

- Los valores numéricos de dificultad son estimaciones razonables basadas
  en las descripciones; los originales están compilados en la DLL.
- Los perfiles de jugador del original se sustituyen por una única tabla de
  récords con nombre.

## 14. Versión 3: gráficos a resolución real

### Dibujar a los píxeles reales (`swarm/gfx.py`)

Ampliar la imagen final de 800×600 a una pantalla de 1920×1080 multiplica
cada píxel por 1,8: con vecino más próximo salen dientes de sierra
irregulares (unas columnas se repiten y otras no) y con filtro lineal todo
se emborrona, también el texto. La solución fue no ampliar la imagen final,
sino **dibujar directamente a la resolución de la ventana**.

El juego sigue pensando en coordenadas "lógicas" de 600 de alto (la
simulación, el HUD y los menús no cambian), pero dibuja sobre una `View`:

```
píxel_real = desplazamiento + coordenada_lógica × k        (k = alto_ventana / 600)
```

- **Sprites**: cada uno se amplía *una sola vez* por tamaño de ventana, con
  Scale2x (amplía conservando los bordes) seguido de un ajuste suave al
  tamaño exacto, y se guarda en caché.
- **Texto**: la fuente se genera al tamaño real (16 × k puntos), así que las
  letras salen perfectas a cualquier resolución.
- **Halos de luz**: degradados radiales calculados al radio real con una
  curva suave, sin los escalones que salían al ampliar los pequeños.
- **Zonas clicables**: se guardan en píxeles reales y se comparan
  directamente con la posición del ratón.

En formato original (4:3) en un monitor panorámico aparecen bandas negras a
los lados; en panorámico se ve más mapa (hasta 21:9).

### Movimiento fluido

La simulación avanza en pasos fijos de 1/120 s, pero la pantalla puede ir a
60, 144 o lo que sea: sin más, los objetos se moverían "a saltos" de paso en
paso. Cada objeto guarda su posición del paso anterior y al dibujar se
**interpola**: `pos = anterior + (actual − anterior) × α`, con
`α = tiempo_sobrante / paso`.

Los sprites originales solo tienen 32 direcciones (cada 11,25°): girando
la nave se veía "a golpes". Ahora se elige el frame más cercano y se gira
el resto (como mucho ±5,6°) a resolución real, así que la rotación es
continua sin perder el sombreado original. Esos giros se guardan en una
caché con límite de memoria (se descartan los menos usados).

### Luz y sombras

Cada nave y enemigo proyecta una sombra suave: su silueta oscurecida
(`BLEND_RGBA_MULT`) y desplazada. Los asteroides también, girada con ellos.
Las estrellas tienen colores (blancas, azuladas, amarillentas, rojizas) y
las más cercanas, un pequeño halo.

### Menús modernos

Los paneles son de "cristal": se copia la parte del fondo que hay detrás, se
desenfoca (reduciéndola a 1/10 y volviéndola a ampliar con filtro suave, un
truco barato que funciona en cualquier versión de pygame), se tiñe y se
recorta con esquinas redondeadas. Los botones originales crecen y brillan
al elegirlos con una pequeña animación, y en las opciones una barra se
desliza hasta la fila elegida.

## 15. Una nave nueva: la R-9 Raptor (hoy T66-X)

El juego original solo tiene una nave, la T-77. Para añadir otra sin dibujarla
desde cero (son 32 direcciones, más 384 frames de llama), `tools/make_ship.py`
**repinta** la T-77: pasa cada píxel a HSV (tono, saturación, brillo) y
conserva el **brillo**, que es donde está el sombreado.

La primera versión cambiaba el tono y *escalaba* la saturación original. Fallaba:
la iluminación de la T-77 cambia con la orientación (en unas direcciones el bronce
sale casi gris), así que la Raptor salía de un rojo distinto según hacia dónde
mirase. Ahora el casco recibe un **tono y una saturación fijos** (solo baja en
los reflejos, y los metales grises reciben un tinte suave) y la cabina un dorado
también fijo. Una prueba comprueba que la saturación media del casco varía menos
de 0,08 entre las 32 direcciones. Como la forma es la misma, siguen valiendo las posiciones medidas
de los cañones y los motores.

Sus características están en `gameplay.json`, sección `ships`. Cada nave
cambia algunos valores del jugador (velocidad, giro, escudo…) y tiene un
multiplicador de cadencia de disparo. La simulación ya no lee los valores
globales del jugador, sino los de su nave (`World.P`).

Antes de despegar aparece el **hangar**: una tarjeta por nave con la nave
girando (ampliada con una vista de dibujo a escala mayor), su descripción y
barras con sus características, normalizadas respecto a la mejor de cada una.

## 16. Oleadas infinitas y multijugador en red local

### Varios jugadores en la misma simulación

`sim.py` se escribió para una sola nave: `self.ship`, `self.shield`,
`self.weapon`... aparecían en cientos de líneas. En vez de reescribirlas, lo
propio de cada jugador pasó a una clase `Pilot`, y `World` expone esos
atributos como **propiedades del piloto actual** (`self.cur`). El bucle hace
`self.cur = piloto` antes de mover cada nave, de cada choque y de cada enemigo
(que persigue al jugador vivo más cercano), y el código de siempre funciona sin
cambios. Los disparos llevan el `pid` de quien los hizo, para dar los puntos a
quien toca.

### Oleadas

La simulación genera las oleadas: cada una trae `base + per_wave × (n−1)`
enemigos (más si hay más jugadores) elegidos por pesos que crecen con la oleada
(`gameplay.json`, sección `endless`), con más vida y velocidad. Desde la
oleada 3 llegan **naves enemigas** (la T-77 repintada en verde, que gira
alrededor del jugador y dispara por dos cañones) y cada 5 oleadas una **nave
nodriza** (el EZT Guard ampliado 2,6 veces y repintado), que dispara en anillo
y suelta cazas por su hangar.

### Red: anfitrión con autoridad

Solo el anfitrión simula. Los demás le envían sus teclas (unos bytes, 60 veces
por segundo) y reciben 20 veces por segundo una **instantánea** del mundo
(7–30 KB en JSON). El cliente guarda la posición anterior de cada objeto y
dibuja entre una instantánea y la siguiente, así que se ve fluido aunque lleguen
"a saltos". Las pulsaciones únicas (cambiar de arma) se guardan aparte para que
no se pierdan ni se repitan.

Todo va por sockets **no bloqueantes** que se revisan una vez por frame: no
hacen falta hilos. La búsqueda de salas usa difusión UDP: el anfitrión anuncia
su sala cada segundo y los demás escuchan.

Como cualquiera en la red puede enviar datos, se aplicó lo de ESTANDARES.md:
solo JSON, tamaños y frecuencias limitados, código de sala y validación de
**todo** lo recibido (también en el cliente: un anfitrión malicioso no puede
hacer que el cliente abra archivos fuera de `assets/`). `tests/test_red.py`
prueba una partida real por 127.0.0.1 y mensajes manipulados.

## 17. Modelar naves sin reutilizar gráficos

La primera nave roja era la T-77 repintada, y la nave nodriza, el EZT Guard ampliado.
Para tener naves propias, `tools/model3d.py` es un pequeño **modelador 3D** sin
librerías gráficas, solo numpy:

- **Formas con funciones de distancia (SDF).** Cada pieza es una función que, para un
  punto del espacio, da la distancia a su superficie: esferas, elipsoides, cajas
  redondeadas, cápsulas y cilindros. Se combinan con unión suave (las piezas se
  funden), resta (huecos de los hangares, ranuras del blindaje) y simetría (se modela
  medio barco y se refleja). La nave nodriza son unas 20 piezas; la T66-X, unas 12.
- **Trazado de rayos.** Un rayo por píxel baja desde arriba y avanza la distancia que
  dice la SDF hasta tocar la superficie (*sphere tracing*). Ahí se calculan la normal,
  la luz desde arriba a la izquierda (como en los gráficos de 1998), un brillo
  especular, una sombra suave, oclusión ambiental y el material (metal con juntas de
  paneles y algo de ruido, cristal, luces que brillan solas). Se dibuja a 2-3 veces el
  tamaño y se reduce para suavizar los bordes.
- **32 direcciones.** Se gira la nave cada 11,25 grados (la luz no gira) y se guarda la
  hoja `.png` con su `.json`, igual que los gráficos extraídos del juego.

Hay tres naves modeladas: la nave nodriza, la T66-X y la **T-88 Titán** (pesada, con
cuatro motores y franjas de peligro amarillas y negras).

La **T66-X** se modeló sobre la planta de la T-77: cabina delante, alas en media luna
con góndolas de cañones a ±21 píxeles y 12 por delante, y motores detrás a ±9. Por eso
siguen sirviendo las posiciones medidas de los disparos y las armas.

### Texturas sacadas del original

Un modelo con colores lisos parecía de plástico al lado de los gráficos de 1998. Para que
la T66-X y la T-88 se vean del mismo juego, su superficie toma el detalle **de los propios
gráficos originales**:

1. Se carga el frame 0 de la T-77 (`Player/Ship`) y la textura de piedra/metal de las
   ventanas (`Window Texture`).
2. Se les quita el color y la forma general con un **filtro paso alto** (la imagen menos
   su versión desenfocada): queda solo el detalle fino (remaches, juntas, desgaste).
3. Al sombrear cada punto del modelo se suma ese detalle al color del material, como un
   *bump* sencillo. La T66-X usa sobre todo el de la T-77; la T-88, más el metálico.

### Llamas en las toberas

La T66-X usaba la llama de la T-77 repintada de azul, y como sus motores no están en el
mismo sitio, el fuego salía desplazado. Ahora cada modelo dice dónde están sus toberas
(`nozzles`) y `flame_sheet()` dibuja las 384 imágenes de llama (3 animaciones × 32
direcciones × 4 subframes) justo ahí, girándolas con la nave. Las mismas posiciones están
en `gameplay.json` (`engines`) para que el humo, las chispas y la luz del motor salgan del
mismo punto. Una prueba (`test_llamas_en_las_toberas`) comprueba que hay llama detrás de
cada tobera en todas las direcciones.

### Objetos nuevos

Los 5 objetos nuevos (cañón de riel, bomba nova, posquemador, reflector e imán) se modelan
igual, a 32 frames girando como los del original, con su icono dentro del marco verde de
los iconos originales (`Red Laser Icon`). Su lógica está en `sim.py` y es Python puro: el
riel guarda a quién ha atravesado ya cada disparo, la nova daña en un radio, el reflector
convierte el disparo enemigo en uno del jugador y el imán mueve mejoras y EZT hacia la
nave. Cada uno tiene su prueba.

## 18. El menú original

El juego original tiene su propio menú: un anillo de piedra (`MenuBackground`) con
seis gemas (`MenuLights`, cuyos frames traen su posición exacta sobre la imagen) y
un "skin" de ventanas (`Swarm.JWindowSkin`) que dice cómo estirar los gráficos de
ventana y botones: cuánto mide cada borde, que no se deforma, y qué gráfico usar al
pasar el ratón o al pulsar. Ahora el menú usa esas piezas:

- La ventana central del anillo se hace transparente y por ella se ve el espacio
  moviéndose despacio; de vez en cuando cruza tu nave.
- La imagen original usaba el negro como transparente: se coloca sobre negro opaco
  antes de recortar la ventana.
- Botones y ventanas se estiran "por segmentos" (*9-slice*): esquinas intactas,
  bordes estirados en una dirección y centro en las dos.

## 19. Instalador y actualizaciones que no se pueden falsificar

Para repartir el juego a gente sin Python ya teníamos el ejecutable de PyInstaller. Faltaban dos
cosas: instalarlo como cualquier programa de Windows y que se actualizara solo.

### El instalador

`installer/swarm.iss` es una receta de **Inno Setup**: mete la carpeta del ejecutable en un único
`SwarmPython-Setup-X.Y.Z.exe`. Se instala solo para el usuario (en `%LOCALAPPDATA%\Programs`), así
que no pide permisos de administrador y funciona en los ordenadores del aula. Un identificador
fijo (`AppId`) hace que una versión nueva sustituya a la anterior sin tocar las partidas.

### Publicar sin tocar nada

La versión vive en un solo sitio: `__version__` en `swarm/__init__.py`. Cuando llega a `main` un
commit con una versión que todavía no tiene etiqueta, el workflow `release.yml` pasa las pruebas,
crea el ejecutable y el instalador, escribe un `manifest.json` (versión, nombre, tamaño y SHA-256
del instalador), lo **firma** y lo publica todo como *release* en un segundo repositorio, público,
que solo contiene instaladores. Así cualquiera recibe las actualizaciones sin cuenta ni token,
y el código sigue en un repositorio privado.

### Por qué hace falta una firma

Descargar un `.exe` de Internet y ejecutarlo es justo lo que haría un virus. Con HTTPS sabemos
que hablamos con GitHub, pero no quién subió el archivo: si alguien consiguiera publicar en el
repositorio, todos los jugadores instalarían lo que quisiera. Por eso cada versión se firma con
**Ed25519**: la clave privada solo existe como secreto de GitHub Actions y la pública va dentro
del juego (`swarm/update_config.py`). El juego (`swarm/updater.py`) solo acepta un manifiesto si
la firma cuadra, si la versión es **mayor** que la instalada (así nadie puede "actualizar" a una
versión antigua con fallos) y si el instalador descargado tiene exactamente el tamaño y la huella
del manifiesto. Lo vuelve a comprobar justo antes de ejecutarlo.

Detalles que dieron guerra:

- Las descargas de GitHub redirigen a otro dominio. `urllib` reenvía las cabeceras en las
  redirecciones, así que las seguimos a mano: solo HTTPS, solo dominios de GitHub y sin reenviar
  credenciales.
- El juego tenía una prueba que prohíbe `subprocess`. El actualizador lo necesita para lanzar el
  instalador, así que la excepción es solo para `updater.py`, con una única llamada con lista de
  argumentos y sin shell, y otra prueba lo vigila.
- Todo ocurre en un hilo aparte: sin Internet, o si GitHub falla, el juego ni se entera.

Las pruebas (`tests/test_updater.py`) usan un GitHub simulado: manifiestos firmados con otra
clave, instaladores cambiados después de descargarlos, versiones antiguas bien firmadas,
direcciones de otros dominios...

### El código de sala, sin enviarlo

En la LAN, el código de sala de 4 cifras viajaba tal cual por la red y se podía adivinar probando
las 10 000 combinaciones. Ahora tiene 6 caracteres de un alfabeto sin letras que se confundan
(sin I, O, 0 ni 1), el anfitrión manda un número aleatorio (reto) y el cliente responde con un
HMAC-SHA256 del reto usando el código como clave: demuestra que lo sabe sin enviarlo. Cinco
fallos seguidos desde el mismo equipo lo bloquean un minuto.

## Créditos

- Juego original: **Swarm Gold** © Reflexive Entertainment.
- Remake en Python: proyecto de clase.
