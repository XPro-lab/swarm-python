<p align="center"><img src="docs/img/logo.png" width="480" alt="Swarm Python"></p>

<p align="center">
  <b>Remake de <i>Swarm Gold</i> (Reflexive Entertainment) en Python + pygame</b><br>
  con los gráficos, sonidos, música, voces y los 101 niveles originales
</p>

<p align="center">
  <a href="https://github.com/XPro-lab/swarm-python/releases/latest"><img alt="Última versión" src="https://img.shields.io/github/v/release/XPro-lab/swarm-python?label=versi%C3%B3n"></a>
  <a href="https://github.com/XPro-lab/swarm-python/actions/workflows/tests.yml"><img alt="Pruebas" src="https://github.com/XPro-lab/swarm-python/actions/workflows/tests.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="pygame-ce" src="https://img.shields.io/badge/pygame--ce-2.4%2B-FFD43B">
  <img alt="Plataformas" src="https://img.shields.io/badge/Windows%20%C2%B7%20Linux%20%C2%B7%20macOS-informational">
</p>

<p align="center">
  <img src="docs/img/partida.png" width="420" alt="Partida">
  <img src="docs/img/partida_maza.png" width="420" alt="Nivel con maza"><br>
  <img src="docs/img/menu.png" width="276" alt="Menú">
  <img src="docs/img/niveles.png" width="276" alt="Selector de niveles">
  <img src="docs/img/zona_pruebas.png" width="276" alt="Zona de pruebas">
</p>

## ✨ Qué tiene

- **Los 101 niveles originales**, leídos tal cual de sus archivos, con su interfaz, música y voces.
- **3 naves**: la T-77 original y dos nuevas modeladas en 3D (interceptor T66-X y T-88 Titán).
- **8 enemigos** con el comportamiento del original, más naves renegadas y naves nodriza.
- **Arsenal completo**: 5 armas, 3 misiles teledirigidos, 2 minas, maza con física de cadena,
  dron compañero y 4 objetos nuevos (bomba nova, posquemador, reflector e imán).
- **Oleadas infinitas** solo o **multijugador en red local** hasta 4 jugadores.
- **Zona de pruebas** con todas las armas y enemigos a mano.
- Gráficos a la **resolución real** de la pantalla, formato original 4:3 o panorámico, efectos
  modernos, sonido posicional, **español e inglés**, teclado, ratón y **mando**.
- **Un solo archivo** para Windows y para Linux: se descarga y se juega, sin instalar nada.

## 🎮 Descargar y jugar

Descarga el ejecutable de tu sistema de la
[**última versión**](https://github.com/XPro-lab/swarm-python/releases/latest). No hace falta
Python ni instalar nada:

| Sistema | Archivo | Cómo se abre |
|---|---|---|
| Windows | `SwarmPython-X.Y.Z-windows.exe` | Doble clic (si SmartScreen avisa: *Más información → Ejecutar de todas formas*) |
| Linux | `SwarmPython-X.Y.Z-linux` | `chmod +x SwarmPython-*-linux` y `./SwarmPython-*-linux` |

El juego no se actualiza solo: para una versión nueva, descárgala otra vez (las partidas se
conservan).

**Desde el código** (Windows, Linux o macOS, Python 3.10+):

```bash
git clone https://github.com/XPro-lab/swarm-python.git
cd swarm-python
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

O doble clic en `jugar.bat` / `jugar.sh`, que lo preparan todo la primera vez.

| Acción | Teclado | Ratón (como el original) | Mando |
|---|---|---|---|
| Girar | ← → / A D | La nave apunta al cursor | Stick |
| Propulsor | ↑ / W / Mayús izq. | Espacio | Y / RB |
| Disparar | Espacio | Botón izquierdo | A |
| Misiles / minas | X / Z | Botón central / derecho | X / B |
| Cambiar arma | Q E · 1–9, 0 | Rueda | LB |
| Pausa | P / Esc | Esc | Start |

## 📖 Documentación

| Documento | Para qué |
|---|---|
| [**Manual (PDF)**](docs/Manual_Swarm_Python.pdf) | **Manual completo**: cómo se juega, naves, armas, enemigos, modos, opciones, arquitectura y desarrollo |
| [INSTALACION.md](docs/INSTALACION.md) | Instalación detallada, cómo se crea el ejecutable, LAN y solución de problemas |
| [PUBLICAR.md](docs/PUBLICAR.md) | Cómo se publica una versión |
| [COMO_LO_HICIMOS.md](docs/COMO_LO_HICIMOS.md) | Ingeniería inversa de los archivos originales y decisiones técnicas |
| [MEJORAS.md](docs/MEJORAS.md) | Estado de las mejoras e ideas |
| [ESTANDARES.md](docs/ESTANDARES.md) · [SECURITY.md](SECURITY.md) | Normas de código, rendimiento y seguridad |

## 🛠️ Desarrollo

```bash
git switch dev
pip install -r requirements-dev.txt
python -m pytest -v        # ~110 pruebas: simulación, niveles, red, guardado, seguridad...
ruff check .
```

| Rama | Para qué |
|---|---|
| `dev` | Trabajo diario; cada push pasa las pruebas en Linux y Windows |
| `main` | Lo publicado; si un merge sube `__version__` en `swarm/__init__.py`, GitHub Actions crea los ejecutables y publica la versión |

```
main.py               punto de entrada (también: python -m swarm)
jugar.bat / jugar.sh  lanzadores de un clic desde el código
swarm/
  core/               lógica sin pygame: simulación, niveles, configuración, guardado, idiomas
    data/             gameplay.json: todos los parámetros ajustables
  ui/                 bucle del juego, pantallas, menú, HUD, dibujo, sonido y controles
  lan/                multijugador en red local
assets/               recursos del juego original (sprites, sonidos, música, voces, niveles)
docs/                 manual en PDF, documentación e imágenes
tests/                pruebas (pytest)
tools/                build_exe.py (ejecutable), bench.py (rendimiento)
  recursos/           extracción de los archivos originales, logo, icono, modelador 3D
.github/workflows/    tests.yml (pruebas) y release.yml (publicación)
```

## 🔒 Seguridad

El juego no se conecta a Internet ni ejecuta nada externo, y el repositorio no contiene tokens,
claves ni secretos: las versiones se publican con el token automático de GitHub Actions. Para
avisar de un fallo, consulta [SECURITY.md](SECURITY.md).

---

**Juego original:** *SWARM* / *Swarm Gold* © Reflexive Entertainment. Los gráficos, sonidos, música,
voces, textos y niveles de `assets/` pertenecen a sus autores. Este remake es un proyecto educativo
sin ánimo de lucro y no está afiliado a Reflexive Entertainment.
