"""Idiomas: español (por defecto) e inglés.

Casi todo el texto de la interfaz pasa por render.text(), que llama a T(). T() busca
primero la frase completa y, si no está, traduce por fragmentos ("Nivel 12: ..." ->
"Level 12: ..."), así sirven también los textos con números. Los textos de la ayuda
en inglés son los originales del juego (extraídos de la DLL).
"""
from __future__ import annotations

LANG = "es"
LANGUAGES = {"es": "Español", "en": "English"}


def set_language(lang: str):
    global LANG
    LANG = lang if lang in LANGUAGES else "es"
    _cache.clear()


# Frases completas
FULL = {
    "Jugar": "Play", "Elegir nivel": "Select level", "Zona de pruebas": "Test zone", "Récords": "High scores",
    "Ayuda": "Help", "Opciones": "Options", "Créditos": "Credits", "Salir": "Quit", "Volver": "Back",
    "Continuar": "Continue", "Abandonar partida": "Quit game", "AYUDA": "HELP", "OPCIONES": "OPTIONS",
    "RÉCORDS": "HIGH SCORES", "CONTROLES": "CONTROLS", "ELIGE NIVEL": "SELECT LEVEL", "PAUSA": "PAUSED",
    "PANTALLA Y GRÁFICOS": "DISPLAY & GRAPHICS", "NIVEL COMPLETADO": "LEVEL COMPLETE",
    "¡NUEVO RÉCORD!": "NEW HIGH SCORE!", "ZONA DE PRUEBAS": "TEST ZONE", "Estadísticas": "Statistics",
    "Recupera los EZT": "Recover the EZT", "Elimínalos a todos": "Kill them all", "Nivel de bonus": "Bonus level",
    "Escribe tu nombre y pulsa ENTER": "Type your name and press ENTER",
    "ENTER o clic para continuar": "ENTER or click to continue",
    "Todavía no hay puntuaciones. ¡Juega una partida!": "No scores yet. Play a game!",
    "Remake del clásico de Reflexive Entertainment": "A remake of the Reflexive Entertainment classic",
    "Prueba libremente todas las armas, mejoras, enemigos y la maza":
        "Freely try every weapon, power-up, enemy and the mace",
    "Pulsa una tecla...": "Press a key...", "Restablecer teclas": "Reset keys",
    "¡Portal de salida abierto!": "Exit gate open!", "¡Vida extra!": "Extra life!",
    "Escudo recargado": "Shields recharged", "Dron compañero": "Companion drone",
    "Zona de pruebas: recoge las mejoras o pulsa F3 para tenerlo todo":
        "Test zone: pick up the power-ups or press F3 to get everything",
    "Todas las armas, misiles y minas (munición infinita)": "All weapons, missiles and mines (infinite ammo)",
    "Enemigos inofensivos": "Harmless enemies", "Enemigos normales": "Normal enemies",
    "No se pudo guardar la captura": "Could not save the screenshot",
    "Pantalla completa": "Fullscreen",
    "ELIGE TU NAVE": "CHOOSE YOUR SHIP", "Despegar": "Launch",
    # oleadas y LAN
    "Oleadas y LAN": "Waves & LAN", "Jugar solo": "Play solo", "Crear partida LAN": "Host LAN game",
    "Buscar partidas en la red": "Find games on the network", "Conectar a una IP...": "Connect to an IP...",
    "OLEADAS INFINITAS": "ENDLESS WAVES",
    "Resiste oleadas cada vez más duras, solo o con hasta 4 jugadores en tu red local":
        "Survive ever harder waves, alone or with up to 4 players on your local network",
    "PARTIDAS EN LA RED": "NETWORK GAMES", "SALA": "LOBBY", "Código de sala": "Room code",
    "Conectando...": "Connecting...",
    "Esperando a que el anfitrión empiece la partida": "Waiting for the host to start",
    "· libre ·": "· free ·", "Empezar": "Start", "Cerrar sala": "Close room", "← → cambiar de nave": "← → change ship",
    "IP del anfitrión": "Host IP", "Tu nombre": "Your name", "ENTER aceptar · ESC volver": "ENTER accept · ESC back",
    "FIN DE LA PARTIDA": "GAME OVER", "NAVE NODRIZA": "MOTHERSHIP", "¡Nave nodriza a la vista!": "Mothership incoming!",
    "¡Nave nodriza destruida!": "Mothership destroyed!",
    "Sin vidas: vuelves en la siguiente oleada": "Out of lives: you'll be back next wave",
    "El anfitrión debe pulsar Crear partida LAN en un ordenador de la misma red.":
        "The host must choose Host LAN game on a computer on the same network.",
    "Esa sala usa otra versión del juego": "That room uses another version of the game",
    "Esa partida ya ha empezado": "That game has already started",
    "IP no válida (ejemplo: 192.168.1.20)": "Invalid IP (example: 192.168.1.20)",
    "En multijugador la partida sigue: las opciones, desde el menú":
        "In multiplayer the game goes on: options from the menu",
    "↑ ↓ elegir · ENTER aceptar · ← → cambiar de nave · ESC volver":
        "↑ ↓ select · ENTER accept · ← → change ship · ESC back",
    "↑ ↓ elegir sala · ENTER unirse · ESC volver": "↑ ↓ select room · ENTER join · ESC back",
    "Nave de asalto T-77": "T-77 Personal Assault Craft", "Interceptor T66-X": "T66-X Interceptor",
    "La nave original: equilibrada, resistente y fiable.": "The original ship: balanced, tough and reliable.",
    "Evolución de la T-77: más rápida y ágil, dispara más deprisa, pero con menos escudo.":
        "An evolution of the T-77: faster and more agile, fires faster, but has weaker shields.",
    "Velocidad": "Speed", "Maniobra": "Handling", "Escudo": "Shields", "Cadencia": "Fire rate",
    "← → elegir nave · ENTER despegar · ESC volver": "← → choose ship · ENTER launch · ESC back",
    "Ventana  (F11 / Alt+Enter para cambiar)": "Windowed  (F11 / Alt+Enter to switch)",
    "1-9 / rueda: armas · Esc: salir": "1-9 / wheel: weapons · Esc: quit",
    # consejos de opciones
    "Kids Mode: tu nave nunca explotará al perder todos los escudos (sin récords).":
        "Kids Mode: your ship will never blow up when you lose all your shields (no high scores).",
    "Dificultad normal.": "Normal difficulty.", "Enemigos más duros, rápidos y dañinos.":
        "Tougher, faster, deadlier enemies.", "Solo para pilotos de la T-77 con experiencia.":
        "Only for experienced T-77 pilots.",
    ("Ratón: la nave apunta al cursor · Espacio propulsa · clic izq. dispara · "
     "clic der. minas · rueda cambia de arma"):
        "Mouse: the ship points at the cursor · Space thrusts · left click fires · right click mines · "
        "wheel switches weapon",
    "La nave acelera siempre, sin pulsar el propulsor.": "The ship always thrusts.",
    "F11 o Alt+Enter cambian en cualquier momento. La ventana se puede redimensionar.":
        "F11 or Alt+Enter switch at any time. The window can be resized.",
    "Panorámico: se ve más mapa a los lados. Original: como el juego de 1998.":
        "Widescreen: see more of the map. Original: like the 1998 game.",
    "En qué pantalla se abre el juego si tienes varias.": "Which screen the game opens on.",
    "Evita el efecto de imagen partida; puede añadir algo de retardo.":
        "Prevents screen tearing; may add a little latency.",
    "Más FPS = movimiento más fluido en monitores rápidos.": "More FPS = smoother motion on fast monitors.",
    "También con F10.": "Also with F10.",
    "Brillos, partículas y viñeta. Bájalos si el ordenador va lento.":
        "Glows, particles and vignette. Lower them on slow computers.",
    "La cámara se adelanta un poco hacia donde vuelas.": "The camera leads slightly in your flight direction.",
    "Idioma de la interfaz.": "Interface language.",
    "Volumen de las voces de los personajes.": "Volume of the character voices.",
    "Avisa con un pitido cuando el escudo está por debajo del 25 %.":
        "Beeps when your shields drop below 25%.",
    "Interfaz más grande y legible.": "Bigger, more readable interface.",
    # pies de pantalla
    "↑ ↓ elegir · ENTER aceptar · F11 pantalla completa · ESC salir":
        "↑ ↓ select · ENTER accept · F11 fullscreen · ESC quit",
    "Flechas: mover · ENTER: jugar · ESC: volver": "Arrows: move · ENTER: play · ESC: back",
    "Flechas o clic · ENTER: jugar · ← → en los extremos: página · ESC: volver":
        "Arrows or click · ENTER: play · ← → at the ends: page · ESC: back",
    "↑ ↓ elegir · ← → cambiar · ESC volver": "↑ ↓ select · ← → change · ESC back",
    "ENTER: cambiar tecla · ESC: volver": "ENTER: change key · ESC: back", "ESC: volver": "ESC: back",
    "← → o clic: páginas · ESC: volver": "← → or click: pages · ESC: back",
}

# Fragmentos (para textos con números o combinados). Se aplican de más largo a más corto.
PHRASES = {
    "Pantalla y gráficos...": "Display & graphics...", "Controles...": "Controls...",
    "Efectos de sonido": "Sound effects", "Efectos visuales": "Visual effects", "Música": "Music",
    "Voces": "Voices", "Dificultad": "Difficulty", "Control: ": "Controls: ", "Ratón (original)": "Mouse (original)",
    "Teclado": "Keyboard", "Propulsión siempre": "Always thrust", "Indicadores de dirección": "Direction markers",
    "Modo": "Mode", "Ventana": "Window", "Formato": "Format", "Panorámico 16:9": "Widescreen 16:9",
    "Original 4:3 (800x600)": "Original 4:3 (800x600)", "Monitor": "Monitor", " de ": " of ",
    "Sincronización vertical": "V-Sync", "Límite de FPS": "FPS limit", "Sin límite": "Unlimited",
    "Mostrar FPS": "Show FPS", "Altos": "High", "Bajos": "Low", "Desactivados": "Off",
    "Sacudida de cámara": "Screen shake", "Cámara con adelanto": "Camera lead", "Idioma": "Language",
    "Tamaño de la interfaz": "Interface size", "Aviso de escudo bajo": "Low shield warning",
    "Sí": "Yes", "Nivel máximo": "Highest level", "Nivel": "Level", "nivel": "level", "Récord": "Best",
    "Puntuación final": "Final score", "Puntuación": "Score", "Llegaste al": "You reached",
    "Enemigos eliminados": "Enemies killed", "EZT recuperados": "EZT recovered", "Tiempo jugado": "Time played",
    "Bonus de tiempo": "Time bonus", "Tiempo": "Time", "Partidas": "Games", "Niveles superados": "Levels won",
    "Naves perdidas": "Ships lost", "con maza": "with mace", "Enemigo": "Enemy", "Captura guardada": "Screenshot saved",
    "Traer enemigo": "Spawn enemy", "Cambiar enemigo": "Next enemy", "Todas las armas": "All weapons",
    "Maza sí/no": "Mace on/off", "Quitar enemigos": "Clear enemies", "Zona de pruebas": "Test zone",
    "Cañones de plasma": "Plasma cannons", "Láseres rojos": "Red lasers", "Láser cuádruple": "Quad laser",
    "Cañón de dispersión": "Spread gun", "Misiles rojos": "Red missiles", "Misiles azules": "Blue missiles",
    "Misiles enjambre": "Swarmer missiles", "Minas eléctricas": "Electro mines", "Minas": "Mines",
    "PUNTOS": "SCORE", "VIDAS": "LIVES",
    # objetos y nave nuevos
    "Cañón de riel": "Railgun", "¡Bomba nova!": "Nova bomb!", "Posquemador": "Afterburner",
    "Reflector": "Reflector", "Imán": "Magnet", "T-88 Titán": "T-88 Titan",
    "Nave pesada T-88 Titán": "T-88 Titan Heavy Ship",
    "Blindaje pesado y cuatro motores: lenta y poco ágil, pero aguanta el doble de castigo.":
        "Heavy armour and four engines: slow and clumsy, but takes twice the punishment.",
    "Nombre: ": "Name: ", "Nave: ": "Ship: ", "Oleada alcanzada: ": "Wave reached: ",
    "Puntuación del equipo: ": "Team score: ", "IP de este ordenador: ": "This computer's IP: ", "puerto": "port",
    "Código de la sala de ": "Room code for ", "Sala de ": "Room of ", "OLEADA": "WAVE", "Oleada": "Wave",
    "Preparados...": "Get ready...", "¡Oleada superada!": "Wave cleared!", "Buscando salas": "Looking for rooms",
    "jugadores": "players", "en partida": "in game", "bajas": "kills", "se ha unido": "has joined",
    "se ha desconectado": "has left", "(tú)": "(you)", "anfitrión": "host",
    "No se ha podido entrar: ": "Could not join: ", "Conexión perdida: ": "Connection lost: ",
    "código de sala incorrecto": "wrong room code", "la sala está llena": "the room is full",
    "la partida ya ha empezado": "the game has already started", "versión distinta del juego": "different game version",
    "no se puede conectar": "cannot connect", "el anfitrión ha cerrado la sala": "the host closed the room",
    "reto no válido": "invalid challenge",
    "Demasiados códigos erróneos desde otro equipo: bloqueado 1 minuto":
        "Too many wrong codes from another computer: blocked for 1 minute",
    "se ha perdido la conexión": "connection lost", "no responde": "not responding",
}
_PHRASES = sorted(PHRASES.items(), key=lambda kv: -len(kv[0]))

# Ayuda: títulos y textos originales en inglés
HELP_EN = [
    ("The T-77 Personal Assault Craft", "Originally a light anti-personnel fighter, its high maneuverability "
     "and shielded cargo hold make it perfect for mining EZT in the Nebula."),
    ("Controls", "T-77's can be flown with the mouse by moving the mouse in the direction that you want to fly "
     "and pressing the 'Space Bar' (enable it in Options). Keyboard: arrows to turn, Left Shift to thrust."),
    ("EZT", "Endron Zymithium Trisystaline, the stuff you want. Completing a level usually consists of picking "
     "up all the EZT you can find."),
    ("Blue Circle", "The blue circle that moves around your ship shows you where the closest EZT or exit gate "
     "is located. It lets you keep your eyes on the action."),
    ("Red Bar", "The red bar points toward the closest enemy. And that's good to know whether you're killing "
     "or running."),
    ("Harvester", "Its mission is the same as yours, get the EZT. Harvesters aren't very smart and they don't "
     "care about you unless you get in their way."),
    ("Seed Layer", "Seed layers enjoy the warm radiance of EZT and get angry when anyone tries to take it away "
     "from them. They are non-mobile but will spit young seeds at unwary ships."),
    ("Clag Scout", "Designed to mop up any random resistance, Clag Scouts put up a bit of a fight, but nothing "
     "a few well placed plasma bursts can't silence."),
    ("EZT Guard", "A harvester's best friend. EZT guards don't like anyone getting too close to their EZT and "
     "more importantly, they don't like to get too far away from it. When confronting an EZT Guard, it's best "
     "to put him down as fast as you can."),
    ("Clag Bot", "Suicidal and very dangerous. Clag bots don't have much of a mind but they do hate you. "
     "Running seems like a really good idea when confronting them."),
    ("Defense Drone", "The Clagnor's first real killing machine. Defense Drones hunt unsuspecting players and "
     "when they find them, they kill them."),
    ("Electro Drone", "When the harvesters didn't seem to be bringing home the EZT, the Clagnor realized they "
     "needed something more substantial. Electro Drones were the answer and getting too close to one can "
     "result in a lot of hair loss."),
    ("Death Worm", "The most vicious and effective weapon the Clagnor have ever made. Intelligent, fast and "
     "deadly, very few have survived to describe the beast."),
]

_cache: dict = {}


def T(s: str) -> str:
    """Traduce un texto de la interfaz al idioma actual."""
    if LANG == "es" or not s:
        return s
    r = _cache.get(s)
    if r is not None:
        return r
    r = FULL.get(s)
    if r is None:
        r = s
        for es, en in _PHRASES:
            if es in r:
                r = r.replace(es, en)
    if len(_cache) > 4000:
        _cache.clear()
    _cache[s] = r
    return r
