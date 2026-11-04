# Swarm Python: estado de las mejoras

✅ hecho · 🟡 hecho con limitaciones · ⬜ pendiente

## 1. Respecto al original

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 1.1 | Probar con pygame real | 🟡 | Probado con un sustituto de pygame (capturas de todas las pantallas) y con `tests/test_render.py`, que usa pygame real sin ventana en vuestros equipos y en GitHub Actions. Falta una partida a mano. |
| 1.2 | Ajustar la dificultad | 🟡 | Comportamientos corregidos con las descripciones originales extraídas de la DLL. Los valores numéricos siguen siendo estimaciones, ahora en `swarm/data/gameplay.json`. |
| 1.3 | La maza | ✅ | Cadena con física de Verlet, longitud según `MACE LENGTH`, daño según la velocidad de la bola, sonidos originales. |
| 1.4 | Escudo como energía | ✅ | Barra de escudo original; al vaciarse explota la nave. Opción "nave indestructible" del original. |
| 1.5 | Fuentes, menús y pantallas originales | ✅ | 221/221 gráficos convertidos. Fuente TrueType original. Interfaz, menús, radar, puntuación, Game Over y ayuda con los gráficos originales. |
| 1.6 | Sprite del misil azul | ✅ | Recuperado. |
| 1.7 | Créditos | ✅ | `Credits.txt` original con logos, más los créditos del remake. Se muestran al terminar el juego y desde el menú. |
| 1.8 | Destellos e impactos de disparo | ✅ | |
| 1.9 | Estelas de misiles y marcadores | ✅ | Círculo azul hacia el EZT/portal y barra roja hacia el enemigo, como en el original. |
| 1.10 | Asteroides que se parten | ✅ | Cada tipo se divide en piezas más pequeñas (configurable). |

## 2. Técnicas

| # | Tarea | Estado | Notas |
|---|---|---|---|
| 2.1 | Parámetros en JSON | ✅ | `swarm/data/gameplay.json` |
| 2.2 | Pruebas con pytest | ✅ | 106 pruebas en `tests/` |
| 2.3 | Rejilla espacial | ✅ | `swarm/spatial.py`; simulación más de dos veces más rápida |
| 2.4 | Paso de simulación fijo | ✅ | 120 Hz, independiente de los FPS |
| 2.5 | Rotaciones precalculadas | ✅ | Caché de 64 ángulos por sprite |
| 2.6 | Guardado y récords | ✅ | Progreso, opciones y top 10 con nombre |
| 2.7 | Opciones | ✅ | Volumen de música y efectos, pantalla completa (F11), nave indestructible, indicadores, teclas configurables |
| 2.8 | Mando | ✅ | Juego y menús; conexión en caliente |
| 2.9 | Ejecutable | ✅ | `swarm_python.spec`, `build.sh` y `build.bat`, con icono propio; lanzadores `jugar.sh` / `jugar.bat` |
| 2.10 | Git e integración continua | ✅ | Repositorio en GitHub con ramas `main` (publicado) y `dev` (trabajo diario); pruebas en GitHub Actions (Linux y Windows) en cada push y *pull request*; Dependabot |

## 2b. Versión 2

| Tarea | Estado | Notas |
|---|---|---|
| Control con ratón como el original | ✅ | Apuntar con el ratón, Espacio propulsa, botones para disparar/minas, rueda para cambiar arma, cursores originales, menús con ratón |
| Teclado como el original | ✅ | Mayús izquierda propulsa, Z minas |
| Propulsión siempre (*Always Thrust*) | ✅ | Opción del original |
| Dificultad original | ✅ | Kids Mode, Normal, Hard, Insane |
| Disparo por los dos cañones | ✅ | Posiciones medidas en los destellos originales |
| Inventario y selector de armas | ✅ | Como el selector original de 8 casillas |
| Nivel −1: zona de pruebas | ✅ | Menú, selector de nivel y `--level -1` |
| Icono de la aplicación | ✅ | PNG, ICO y ICNS desde el sprite original |
| Estadísticas de carrera | ✅ | Como "Career Totals" del original |
| Capturas de pantalla (F12) | ✅ | |
| Acceso directo en Linux | ✅ | `tools/install_desktop.sh` |

## 2c. Modernización (fases 1 y 2)

| Tarea | Estado | Notas |
|---|---|---|
| Fallo: los planetas del fondo desaparecían | ✅ | Cámara "desenrollada" para el paralaje y recorte por tamaño real |
| Fondo por capas | ✅ | 3 capas de estrellas (algunas titilan), nebulosas y planetas originales, distinto en cada nivel |
| Ventana redimensionable y maximizable | ✅ | Conserva la proporción |
| Pantalla completa sin bordes | ✅ | F11 / Alt+Enter, sin cambiar la resolución del monitor |
| Recordar tamaño y posición de la ventana | ✅ | |
| Elegir monitor | ✅ | |
| Formato panorámico 16:9 | ✅ | Opcional; 800x600 por defecto |
| VSync, límite y contador de FPS | ✅ | Contador también con F10 |
| Brillos (mezcla aditiva) | ✅ | Disparos, explosiones, escudo, portal, EZT, mejoras, minas |
| Partículas | ✅ | Chispas, fuego, humo, restos, sangre alienígena, estela del motor |
| Sacudida de cámara y cámara con adelanto | ✅ | Se pueden desactivar |
| Destello de daño, viñeta, ondas expansivas | ✅ | |
| Puntos flotantes y avisos de mejoras | ✅ | "+150", "Láser cuádruple", "¡Portal de salida abierto!" |
| Calidad de efectos (altos / bajos / desactivados) | ✅ | Para ordenadores lentos |

## 2d. Modernización (fases 3 y 4)

| Tarea | Estado | Notas |
|---|---|---|
| Gráficos siempre nítidos | ✅ | En la versión 3, dibujo a resolución real (ver 2e) |
| Humo por los dos motores | ✅ | Posición de cada motor medida en las llamas originales, en las 32 direcciones |
| HUD más legible y tamaño de interfaz | ✅ | Puntuación grande con etiqueta, % de escudo, vidas "xN"; opción Normal / Grande |
| Transiciones | ✅ | Fundido desde negro al cambiar de pantalla |
| Opciones desde la pausa | ✅ | Continuar / Opciones / Abandonar |
| Selector de nivel con el camino original | ✅ | Espiral de Bézier de `LevelSelectButtonPositions`, 10 niveles por página |
| Idioma español / inglés | ✅ | Ayuda en inglés con los textos originales del juego |
| Volumen de voces separado | ✅ | |
| Sonido estéreo y por distancia | ✅ | Los sonidos llevan la posición donde ocurren |
| Sin saturación | ✅ | Intervalo mínimo y máximo de 3 copias por sonido |
| Música según el tipo de nivel con fundido | ✅ | |
| Sonido del motor en bucle | ✅ | `Thrust.ogg` original |
| Aviso de escudo bajo | ✅ | Pitido generado por código, desactivable |
| Pausa automática al cambiar de ventana | ✅ | |
| Sonido en el recuento final | ✅ | |

## 2e. Versión 3: gráficos modernos

| Tarea | Estado | Notas |
|---|---|---|
| Dibujo a resolución real | ✅ | `swarm/gfx.py`: sprites ampliados una vez con Scale2x + filtro suave, texto generado al tamaño real |
| Movimiento fluido | ✅ | Interpolación entre pasos de física y giro continuo entre las 32 direcciones originales |
| Sombras | ✅ | Bajo la nave, los enemigos y los asteroides |
| Halos de luz sin escalones | ✅ | Degradados calculados a resolución real |
| Fondo HD | ✅ | Estrellas de colores con halo, nebulosas y planetas a resolución real |
| Menús modernos | ✅ | Paneles de cristal desenfocado con esquinas redondeadas, botones animados, barra de selección |
| Ampliación con IA | ❌ | Descartada |

## 2f. Naves e interfaz

| Tarea | Estado | Notas |
|---|---|---|
| Nave nueva: T66-X (antes R-9 Raptor) | ✅ | Interceptor más rápido y ágil, dispara un 28 % más deprisa, escudo 70 en vez de 100. Modelada en 3D (ver 2i) |
| Hangar: elegir nave | ✅ | Antes de cada partida (Jugar o Elegir nivel). Nave girando, características animadas, se recuerda la elección |
| Naves configurables | ✅ | Sección `ships` de `gameplay.json`: se pueden ajustar o añadir más |
| HUD más claro | ✅ | Marcador que rueda hasta la puntuación, placas de cristal, el daño se queda marcado en la barra de escudo y esta late en rojo con el escudo bajo |
| Opciones con ratón | ✅ | Flechas ‹ › clicables en la opción elegida |

## 2g. Estándares, rendimiento y seguridad

| Tarea | Estado | Notas |
|---|---|---|
| Color de la nave roja igual en todas las direcciones | ✅ | Prueba automática |
| Documento de estándares y objetivos | ✅ | [ESTANDARES.md](ESTANDARES.md) |
| Guardado saneado y a prueba de manipulaciones | ✅ | Tipos, rangos, tamaño máximo; el ilegible se aparta como `.bad` |
| Validación de `gameplay.json` y límites en los niveles | ✅ | |
| Recursos que no salen de `assets/` | ✅ | `safe_name()` |
| Medidor de rendimiento | ✅ | `tools/bench.py`; F10 muestra también los ms por frame |
| Calidad en CI | ✅ | `ruff`, `bandit`, `pip-audit` y objetivos de rendimiento |
| Huellas SHA-256 del ejecutable | ✅ | `tools/checksums.py`, lo llama `build` |

## 2h. Oleadas infinitas y multijugador LAN

| Tarea | Estado | Notas |
|---|---|---|
| Modo oleadas infinitas | ✅ | Cada oleada más numerosa, resistente y rápida; pausa y bonus entre oleadas; mejoras de regalo |
| Naves enemigas (Renegade) | ✅ | Desde la oleada 3: rodean al jugador y disparan por dos cañones |
| Naves nodriza | ✅ | Cada 5 oleadas: enormes, disparan en anillo y sueltan cazas; barra de vida en pantalla |
| Multijugador LAN (hasta 4) | ✅ | Anfitrión con autoridad, instantáneas a 20 Hz, búsqueda automática de salas, código de sala |
| Seguridad de red | ✅ | Solo JSON, límites de tamaño y de mensajes, validación de todo lo recibido (ver ESTANDARES.md) |
| Probar en varios ordenadores reales | 🟡 | Probado con anfitrión y clientes en el mismo equipo (127.0.0.1) |
| Unirse a una partida empezada | ⬜ | De momento solo desde la sala |
| Código de sala seguro | ✅ | 6 caracteres sin confusiones, nunca viaja por la red (reto-respuesta HMAC-SHA256), bloqueo de 1 minuto tras 5 fallos (protocolo 2) |

## 2i. Naves modeladas y menú original

| Tarea | Estado | Notas |
|---|---|---|
| Modelador 3D propio | ✅ | `tools/model3d.py`: formas matemáticas (SDF) y trazado de rayos con numpy; 32 direcciones con la luz de los gráficos originales |
| Nave nodriza modelada desde cero | ✅ | Casco blindado, mandíbulas, puente con ventanas, hangares encendidos, torretas, púas y tres motores |
| T66-X modelada a partir de la T-77 | ✅ | Misma planta (cañones y motores en el mismo sitio), forma y colores propios; los guardados con la Raptor se actualizan solos |
| Menú principal con el anillo original | ✅ | `MenuBackground` con el espacio en movimiento por su ventana, las 6 gemas `MenuLights` encendiéndose y tu nave cruzando |
| Botones y ventanas originales | ✅ | `SimpleButton` / `Hover` / `Select` y `SimpleWindow` estirados por segmentos con los bordes del skin original |
| Presentación con la pantalla de título original | ✅ | `Splash` con "PYTHON" en lugar de "GOLD" |

## 2j. Nave T-88, texturas originales y objetos nuevos

| Tarea | Estado | Notas |
|---|---|---|
| Llamas de la T66-X en su sitio | ✅ | Las llamas ya no son las de la T-77 repintadas: `model3d.py` las dibuja en las toberas del modelo (`nozzles`), y el humo y la luz salen de `engines` en `gameplay.json` |
| T66-X con texturas fieles al original | ✅ | El detalle del metal (remaches, paneles, desgaste) se saca de la propia T-77 y de la textura de ventanas original (filtro paso alto) |
| Nueva nave **T-88 Titán** | ✅ | Pesada, de acero con franjas de peligro, 4 motores: lenta, 140 de escudo, recibe un 20 % menos de daño |
| **Cañón de riel** | ✅ | Arma nueva (tecla 0, casilla extra del selector): disparo muy rápido que atraviesa enemigos |
| **Bomba nova**, **posquemador**, **reflector**, **imán** | ✅ | Objetos nuevos modelados en 3D; los de tiempo se ven en el HUD y alrededor de la nave |
| Tabla de armas y objetos con imágenes | ✅ | En el README; imágenes generadas con `tools/make_doc_icons.py` |
| Multijugador | ✅ | Las mejoras activas y los objetos nuevos viajan por la red (validados) |

## 2k. Instalador, actualizaciones y seguridad

| Tarea | Estado | Notas |
|---|---|---|
| Versión única | ✅ | `__version__` en `swarm/__init__.py`; `python main.py --version` |
| Instalador de Windows | 🟡 | `installer/swarm.iss` (Inno Setup): por usuario, sin administrador, accesos directos, desinstalador, conserva las partidas. Se validará en la primera publicación |
| Publicación automática | 🟡 | `.github/workflows/release.yml`: al llegar a `main` una versión nueva publica el instalador y el manifiesto firmado en el repo privado de releases. Se validará en la primera publicación |
| Actualizaciones automáticas | ✅ | `swarm/updater.py`: firma Ed25519, SHA-256, solo versiones mayores, solo HTTPS y dominios de GitHub; aviso en el menú y tecla U. Probado con un GitHub simulado |
| Herramienta de firma | ✅ | `tools/release.py`: claves, manifiesto firmado y verificación |
| Seguridad del repositorio | ✅ | Sin datos personales ni rutas locales, correo privado en los commits, `SECURITY.md`, permisos mínimos en los workflows, releases públicas en un repo aparte (solo instaladores firmados) y código privado |
| Compilar con Nuitka | 🟡 | `tools/build_nuitka.py`: el ejecutable oficial se compila a C (sin bytecode de Python), mucho más difícil de descompilar. GitHub Actions compila y ejecuta la autoprueba del `.exe` (`main.py --self-test`). Se validará en la primera compilación |
| Firma de código de Windows | ⬜ | Quita el aviso de SmartScreen; necesita un certificado de pago |
| Actualizaciones por diferencias | ⬜ | Descargar solo los archivos que cambian |

## 3. Ideas para seguir

| # | Idea | Por qué mola | Esfuerzo |
|---|---|---|---|
| 3.1 | **Fantasma y repeticiones**: la física es determinista, así que basta guardar las teclas de cada paso para repetir una partida o correr contra tu mejor tiempo | Casi gratis con la arquitectura actual | Medio |
| 3.2 | **Desafío diario**: el mismo nivel con la misma semilla para todos ese día, con su tabla de récords | Rejugabilidad | Bajo |
| 3.3 | **Habilidad por nave**: la T66-X con un acelerón (*dash*) y la T-77 con un escudo reforzado unos segundos, con tiempo de recarga | Hace que elegir nave importe más | Bajo |
| 3.4 | **Taller de pintura**: elegir el color del casco (pygame-ce trae `transform.hsl`) | Personalización | Bajo |
| 3.5 | **Jefes cada 10 niveles**: una "Reina del enjambre" con fases, hecha con sprites originales ampliados y repintados | Momentos memorables | Alto |
| 3.6 | **Mejoras entre niveles**: gastar EZT en motor, escudo o cadencia (estilo *roguelite*) | Progresión | Medio |
| 3.7 | **Eventos en el nivel**: tormenta de iones (sin radar), lluvia de meteoritos, agujero negro que atrae naves y disparos | Variedad | Medio |
| 3.8 | **Mutadores**: enemigos dobles, munición infinita, asteroides gigantes, cámara lenta | Diversión | Bajo |
| 3.9 | **Logros y medallas**: "sin recibir daño", "solo con la maza", "pacifista" | Objetivos extra | Bajo |
| 3.10 | **Música dinámica**: más intensa cuantos más enemigos haya cerca | Ambiente | Medio |
| 3.11 | **Vibración del mando** en impactos y explosiones | Sensación | Bajo |
| 3.12 | **Modo foto**: pausa con cámara libre y sin HUD | Capturas bonitas | Bajo |
| 3.13 | **Accesibilidad**: modo para daltónicos, menos destellos, texto más grande | Inclusión | Bajo |
| 3.14 | Enjambre con *boids* completo (separación + alineación + cohesión) | El algoritmo que da nombre al juego | Medio |
| 3.15 | IA que aprende a jugar (aprendizaje por refuerzo sobre `sim.py`) | La simulación funciona sin ventana y es rápida | Alto |
| 3.16 | Editor de niveles compatible con los `.ini` | Contenido nuevo | Alto |
| 3.17 | Cooperativo local para dos jugadores | Jugar con amigos | Alto |

## Trabajar con el repositorio

Cada tarea en `dev` (o en una rama propia a partir de `dev`, por ejemplo
`git switch -c feature/boids dev`) y *pull request* a `main` cuando esté lista: GitHub Actions
pasa las pruebas. Si el merge sube la versión, se publica sola (ver
[ACTUALIZACIONES.md](ACTUALIZACIONES.md)).
