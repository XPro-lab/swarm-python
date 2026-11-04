# Estándares y objetivos de Swarm Python

Normas que sigue el proyecto, con **objetivos medibles**. Casi todas se comprueban
solas: con las pruebas (`python -m pytest`), con `tools/bench.py` y en GitHub
Actions cada vez que se sube un cambio.

| Área | Objetivo | Cómo se comprueba | Estado |
|---|---|---|---|
| Código | Sin errores de sintaxis ni nombres sin definir | `ruff check .` (CI, obligatorio) | ✅ |
| Código | Líneas de 120 caracteres como máximo | `tests/test_estandares.py` | ✅ |
| Código | Cada módulo explica qué hace | `tests/test_estandares.py` | ✅ |
| Arquitectura | La lógica (`sim`, `level`, `config`, `save`…) no usa pygame | `tests/test_estandares.py` | ✅ |
| Pruebas | Todas las pruebas pasan en Windows y Linux (Python 3.10 y 3.12) | GitHub Actions | ✅ |
| Rendimiento | Paso de física: p95 ≤ 2 ms | `tools/bench.py` (CI) | ✅ 0,47 ms |
| Rendimiento | Frame completo a 1080p con efectos altos: p95 ≤ 16,7 ms (60 FPS) | `tools/bench.py --render`, F10 en el juego | 🟡 medirlo en vuestros equipos |
| Rendimiento | Memoria de las cachés de imágenes ≤ 160 MB | Límites en `gfx.py` y `render.py` | ✅ |
| Seguridad | Ningún archivo editable puede colgar el juego | `tests/test_security.py` | ✅ |
| Seguridad | Ningún mensaje de red puede colgar el juego | `tests/test_red.py` | ✅ |
| Rendimiento | Oleadas con 4 jugadores: paso de física p95 ≤ 2 ms | `tools/bench.py` | 🟡 0,85 ms de media; p95 1,9 ms en un PC y 2,2 ms en GitHub Actions: al límite |
| Seguridad | El juego nunca lee fuera de su carpeta `assets/` | `tests/test_security.py` | ✅ |
| Seguridad | Sin `eval`, `exec`, `pickle` ni comandos del sistema | `tests/test_security.py` | ✅ |
| Seguridad | Sin vulnerabilidades conocidas en las dependencias | `pip-audit` (CI, de momento informativo) | 🟡 |
| Seguridad | El ejecutable se reparte con huellas SHA-256 | `tools/checksums.py` (lo llama `build`) | ✅ |
| Seguridad | Ejecutable firmado digitalmente | — | ⬜ requiere certificado |

---

## 1. Código

- **Estilo**: PEP 8, con líneas de hasta 120 caracteres. La configuración de `ruff`
  está en `pyproject.toml`. De momento solo son obligatorios los errores reales;
  el siguiente objetivo es activar también las reglas `F`, `E`, `W`, `I`, `B` y `UP`.
- **Idioma**: nombres de variables y funciones en inglés, como pygame; comentarios,
  documentación y textos del juego en español (con traducción en `i18n.py`).
- **Documentación**: cada módulo empieza con una explicación de qué hace. Las
  funciones que no son evidentes llevan una línea explicando el *porqué*, no el *qué*.
- **Tipos**: anotaciones de tipo en las funciones públicas nuevas.
- **Sin números mágicos de juego**: velocidades, vida, daño, naves… van en
  `swarm/data/gameplay.json`, que se valida al arrancar.
- **Arquitectura**: la simulación (`sim.py`) es Python puro: recibe una entrada
  (`Input`) y avanza el mundo. No dibuja ni suena: deja avisos (`vfx`, `sounds`)
  que interpretan `render.py` y `game.py`. Así se puede probar sin ventana.

## 2. Forma de trabajar

- **Ramas**: `main` siempre funciona. Cada cambio va en su rama (`feature/hangar`,
  `fix/color-raptor`) y entra con un *pull request* cuando GitHub Actions está en verde.
- **Mensajes de commit** en español e imperativo, con tipo:
  `feat: añadir la nave R-9 Raptor`, `fix: color de la Raptor en todas las direcciones`,
  `perf: caché de giros con límite de memoria`, `docs: …`, `test: …`.
- **Cada fallo arreglado lleva su prueba**, para que no vuelva.
- **Hecho = hecho**: un cambio está terminado cuando las pruebas pasan, se ha probado
  jugando, los textos nuevos tienen traducción y la documentación está al día.

## 3. Rendimiento

| Presupuesto | Valor | Por qué |
|---|---|---|
| Frame a 60 FPS | 16,7 ms | Lo que dura un frame a 60 Hz |
| Paso de física | p95 ≤ 2 ms | Se dan 2 pasos por frame (120 Hz): deja ~12 ms para dibujar |

En GitHub Actions (máquinas compartidas, más lentas y con tiempos muy variables) `tools/bench.py`
aplica un margen de ×1,5 y, si aun así se pasa, deja un **aviso** en la ejecución en vez de fallar.
El objetivo de la tabla se comprueba en un PC normal, donde sí falla. Pendiente: optimizar las
oleadas con 4 jugadores, que están al límite.
| Arranque | ≤ 3 s hasta el menú | Los recursos se cargan cuando se necesitan |
| Cachés de imágenes | 64 MB giros + 96 MB asteroides | A 4K una imagen girada ocupa mucho |

Normas:

1. **Medir antes de optimizar.** `python tools/bench.py --render`, o en el juego
   F10, que muestra los FPS y los **ms de trabajo** por frame. Para buscar dónde
   se va el tiempo: `python -m cProfile -s cumtime main.py --level 45`.
2. **Nada caro dentro del bucle de cada frame**: ampliar, girar o crear superficies
   se hace una vez y se guarda en caché.
3. **Toda caché tiene límite** de memoria o de número de elementos y descarta lo
   menos usado.
4. **Colisiones con rejilla espacial** (`spatial.py`): nunca "todos contra todos".
5. **Física a paso fijo** (1/120 s) independiente de los FPS, con un máximo de pasos
   por frame para que un ordenador lento no se bloquee.
6. Si un cambio empeora `tools/bench.py`, se justifica en el *pull request*.

## 4. Seguridad

Swarm Python se conecta a Internet solo para buscar actualizaciones (releases de GitHub) y a la red local
para el multijugador. Lo demás que puede venir "de fuera" son **archivos**: el guardado, los
parámetros, los niveles y los recursos, que cualquiera puede editar o sustituir, y el
**ejecutable**, que se reparte. Cómo avisar de un fallo: [SECURITY.md](SECURITY.md).

| Riesgo | Medida |
|---|---|
| `save.json` dañado o editado a mano (tipos erróneos, valores absurdos, textos enormes) | `save.py` lo **sanea**: cada opción se comprueba (tipo, valores permitidos, rangos); lo inválido vuelve al valor por defecto; se descartan claves desconocidas; los nombres de récords se recortan y se limpian de caracteres de control |
| Guardado ilegible | Se aparta como `save.json.bad` (no se pierde ni se sobrescribe sin avisar) |
| Archivo gigante para bloquear el juego | No se cargan guardados de más de 1 MB |
| `gameplay.json` con valores imposibles (`NaN`, negativos, enormes) | `config.py` lo **valida** y dice exactamente qué clave arreglar |
| Nivel `.ini` manipulado (`MAX BAD GUYS=1000000`, `inf`, `nan`) | `level.py` rechaza números no finitos y aplica **límites** (`LIMITS`) |
| Nombres de recursos con `../` o rutas absolutas (p. ej. una voz en un `.ini`) | `safe_name()`: nunca se abre nada fuera de `assets/` |
| Mensajes de red de otros ordenadores (LAN) | `net.py`: solo JSON, mensajes de 512 KB como máximo, límite de mensajes por segundo, versión de protocolo, **código de sala** de 6 caracteres que nunca viaja por la red (reto-respuesta con HMAC-SHA256), bloqueo de 1 minuto tras 5 fallos desde una IP, 4 jugadores como máximo, 5 s para presentarse; todo lo recibido se valida (tipos, rangos, nombres de recursos) también en el cliente |
| Anuncios falsos de salas | Se ignoran los que no son del juego o pasan de 1 KB; nunca se conecta solo a una sala |
| Actualización falsa (cuenta de GitHub robada, red manipulada, versión antigua con fallos) | `updater.py`: el manifiesto debe estar **firmado con Ed25519** (la clave privada solo es un secreto de GitHub Actions; la pública va fijada en `update_config.py`), el instalador debe coincidir en SHA-256 y tamaño, la versión debe ser **mayor** que la instalada, solo HTTPS y solo dominios de GitHub, el instalador se vuelve a comprobar justo antes de ejecutarlo |
| Ejecutar código a partir de datos | Prohibido `eval`, `exec`, `pickle`, `os.system` en el juego; `subprocess` solo en `updater.py`, con una única llamada con lista de argumentos y sin shell (pruebas automáticas) |
| Datos personales o secretos en el repositorio | `.gitignore` excluye entornos, rutas locales, registros, claves y tokens; los commits usan el correo privado de GitHub |
| Repositorio de releases público | Solo contiene instaladores firmados; el código está en otro repositorio privado; el token de publicación solo puede escribir en el de releases y vive como secreto de GitHub Actions |
| Escritura a medias del guardado (corte de luz) | Se escribe en `save.json.tmp` y se renombra (operación atómica) |
| Dependencias con fallos conocidos | `requirements.txt` acota versiones (`pygame-ce>=2.4,<3`); `pip-audit` en CI |
| Código inseguro | `bandit` en CI |
| Extraer el código del ejecutable | El ejecutable oficial se compila a C con Nuitka (`tools/build_nuitka.py`): no lleva bytecode de Python. Dificulta mucho la extracción, aunque ningún programa que se reparte es imposible de analizar |
| Ejecutable modificado por el camino | `SHA256SUMS.txt` junto al ejecutable (`tools/checksums.py`) y manifiesto firmado en cada release |
| Publicación desde una rama sin revisar | Solo publica `main`; `dev` para el trabajo diario; workflows con permisos mínimos y el secreto de firma en el entorno `release` |

Pendiente:

- Firmar el ejecutable de Windows (necesita un certificado de firma de código).
  Sin firma, SmartScreen avisa la primera vez.
- Instalar dependencias con huellas fijas (`pip install --require-hashes`).
- Fijar las acciones de GitHub por hash de commit (Dependabot ya vigila sus versiones).
- `jugar.bat` descarga `get-pip.py` por HTTPS cuando el Python no trae `pip`
  (p. ej. Laragon): sería más seguro incluirlo en el proyecto.
- Hacer obligatorios `bandit` y `pip-audit` en CI cuando estén limpios.

## 5. Cómo comprobarlo todo

```bash
python -m pytest -v               # pruebas, incluidas estándares, seguridad y rendimiento
python tools/bench.py --render    # rendimiento detallado (simulación y dibujo a 1080p)
pip install ruff bandit pip-audit
ruff check .
bandit -c pyproject.toml -r swarm main.py -ll
pip-audit -r requirements.txt
```
