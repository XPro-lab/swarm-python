"""Carga de recursos: hojas de sprites (PNG + JSON extraídos del juego), fuentes, sonidos y música."""
from __future__ import annotations

import json
import math
import os
import random
from array import array

import pygame

from ..core.config import safe_name


class Sprite:
    """Hoja de sprites original: lista de frames con su punto de anclaje."""

    def __init__(self, png: str, meta: str):
        sheet = pygame.image.load(png).convert_alpha()
        with open(meta) as f:
            info = json.load(f)
        self.fps = info.get("fps", 15) or 15
        self.frames = []
        sw, sh = sheet.get_size()
        for fr in info["frames"]:
            w, h = min(fr["r"], sw) - fr["l"], min(fr["b"], sh) - fr["t"]
            if w <= 0 or h <= 0:
                continue
            surf = sheet.subsurface(pygame.Rect(fr["l"], fr["t"], w, h))
            self.frames.append((surf, fr["ox"], fr["oy"]))
        if not self.frames:
            self.frames.append((pygame.Surface((1, 1), pygame.SRCALPHA), 0, 0))
        self._rot: dict[tuple[int, int], pygame.Surface] = {}

    def __len__(self):
        return len(self.frames)

    def dir_index(self, angle: float) -> int:
        n = len(self.frames)
        return int(round(angle % 360 / (360 / n))) % n

    def frame_dir(self, angle: float):
        """Frame según la dirección (sprites de 32 direcciones, k * 11.25 grados)."""
        return self.frames[self.dir_index(angle)]

    def frame_anim(self, t: float, loop=True):
        i = int(t * self.fps)
        n = len(self.frames)
        return self.frames[i % n if loop else min(i, n - 1)]

    def rotated(self, angle: float, frame: int = 0, steps: int = 64) -> pygame.Surface:
        """Frame girado, con caché: se precalculan `steps` ángulos en lugar de rotar cada vez."""
        k = int(round(angle % 360 / (360 / steps))) % steps
        key = (frame, k)
        surf = self._rot.get(key)
        if surf is None:
            surf = pygame.transform.rotate(self.frames[frame][0], -k * 360 / steps)
            self._rot[key] = surf
        return surf

    @staticmethod
    def blit(screen, frame, x, y):
        if hasattr(screen, "blit_frame"):          # View: dibujo a resolución real
            screen.blit_frame(frame, x, y)
            return
        surf, ox, oy = frame
        screen.blit(surf, (int(x + ox), int(y + oy)))

    def blit_topleft(self, screen, x=0, y=0, frame=0):
        if hasattr(screen, "blit_frame"):
            screen.blit(self.frames[frame][0], (x, y), cache=True)
            return
        screen.blit(self.frames[frame][0], (int(x), int(y)))


class Assets:
    def __init__(self, root: str):
        self.root = root
        self._sprites: dict[str, Sprite | None] = {}
        self._sounds: dict[str, object] = {}
        self._fonts: dict[int, pygame.font.Font] = {}
        self._font_sizes: dict[int, int] = {}
        self.audio = pygame.mixer.get_init() is not None
        self.sfx_volume = 0.7
        self.music_volume = 0.5
        self.voice_volume = 0.9
        self.current_music = None
        self._pending_music = None
        self._last_play: dict[str, float] = {}
        self._playing: dict[str, list] = {}
        self._loop_name = None
        self._beep = None
        if self.audio:
            try:
                pygame.mixer.set_reserved(2)       # canales 0 y 1: motor y aviso
            except pygame.error:
                pass

    def sprite(self, path: str) -> Sprite | None:
        """path relativo a sprites/ sin extensión, p. ej. 'Enemies/Scout'."""
        if path not in self._sprites and not safe_name(path):
            self._sprites[path] = None                # seguridad: nunca salir de la carpeta assets
        if path not in self._sprites:
            png = os.path.join(self.root, "sprites", path + ".png")
            meta = os.path.join(self.root, "sprites", path + ".json")
            self._sprites[path] = Sprite(png, meta) if os.path.exists(png) and os.path.exists(meta) else None
        return self._sprites[path]

    def find(self, name: str, folders=("Player", "Enemies", "Goodies", "Explosions", "Debris", "Sequences")):
        for f in folders:
            s = self.sprite(f"{f}/{name}")
            if s:
                return s
        return None

    def font(self, size: int) -> pygame.font.Font:
        """Fuente TrueType original del juego (Resources/Fonts/True Types/!default.ttf)."""
        if size not in self._fonts:
            path = os.path.join(self.root, "fonts", "swarm.ttf")
            try:
                f = pygame.font.Font(path if os.path.exists(path) else None, size)
            except (pygame.error, OSError):
                f = pygame.font.Font(None, size)
            self._fonts[size] = f
            self._font_sizes[id(f)] = size
        return self._fonts[size]

    def font_size(self, font) -> int | None:
        return self._font_sizes.get(id(font))

    # ------------------------------------------------------------ audio
    # Sonidos que se repiten mucho: intervalo mínimo entre dos reproducciones (s)
    COOLDOWN = {"FireOrig": 0.05, "Fire Red Laser": 0.05, "Fire Quad Laser": 0.05, "Fire Spread Gun": 0.07,
                "EnemyDamagedOrig": 0.06, "AsteroidHit": 0.06, "EnemyFire": 0.08, "Companion Drone Shot": 0.08,
                "Pickup Goody": 0.1, "Spawn": 0.15, "ChainTaut": 0.4, "PlayerDamaged": 0.15}
    MAX_COPIES = 3              # copias simultáneas como máximo del mismo sonido
    LOOP_CHANNEL = 0            # canal reservado para el motor
    BEEP_CHANNEL = 1            # canal reservado para el aviso de escudo

    def _load_sound(self, name):
        if name not in self._sounds:
            folder, n = ("VO", name[3:]) if name.startswith("VO:") else ("Sounds", name)
            path = os.path.join(self.root, folder, n + ".ogg")
            try:
                ok = safe_name(n) and os.path.exists(path)     # los nombres de voces vienen de los .ini
                self._sounds[name] = pygame.mixer.Sound(path) if ok else None
            except pygame.error:
                self._sounds[name] = None
        return self._sounds[name]

    def play(self, name: str, volume=1.0, pan=0.5):
        """Reproduce un sonido. pan: 0 = izquierda, 0.5 = centro, 1 = derecha."""
        if not self.audio:
            return
        now = pygame.time.get_ticks() / 1000
        if now - self._last_play.get(name, -9) < self.COOLDOWN.get(name, 0.03):
            return
        snd = self._load_sound(name)
        if not snd:
            return
        chans = [c for c in self._playing.get(name, []) if c.get_busy()]
        if len(chans) >= self.MAX_COPIES:
            chans[0].stop()
            chans = chans[1:]
        vo = name.startswith("VO:")
        base = (self.voice_volume if vo else self.sfx_volume) * volume * (1.0 if vo else 0.85)
        try:
            ch = snd.play()
        except pygame.error:
            return
        if ch is None:
            return
        pan = min(1.0, max(0.0, pan))
        # ley de panorama de potencia constante
        left, right = math.cos(pan * math.pi / 2), math.sin(pan * math.pi / 2)
        ch.set_volume(min(1.0, base * left * 1.41), min(1.0, base * right * 1.41))
        chans.append(ch)
        self._playing[name] = chans
        self._last_play[name] = now

    def loop(self, name: str | None, volume=0.5):
        """Sonido en bucle en un canal reservado (el motor). None lo apaga con un pequeño fundido."""
        if not self.audio:
            return
        try:
            ch = pygame.mixer.Channel(self.LOOP_CHANNEL)
            if name is None:
                if self._loop_name:
                    ch.fadeout(160)
                    self._loop_name = None
                return
            ch.set_volume(volume * self.sfx_volume)
            if self._loop_name != name or not ch.get_busy():
                snd = self._load_sound(name)
                if snd:
                    ch.play(snd, loops=-1, fade_ms=120)
                    self._loop_name = name
        except pygame.error:
            pass

    def beep(self):
        """Pitido corto de aviso (generado por código: el juego original no trae ninguno)."""
        if not self.audio:
            return
        if self._beep is None:
            self._beep = self._make_beep()
        if self._beep:
            try:
                ch = pygame.mixer.Channel(self.BEEP_CHANNEL)
                ch.set_volume(0.35 * self.sfx_volume)
                ch.play(self._beep)
            except pygame.error:
                pass

    @staticmethod
    def _make_beep():
        try:
            freq, size, channels = pygame.mixer.get_init()
            n = int(freq * 0.12)
            frames = array("h")
            for i in range(n):
                t = i / freq
                env = min(1.0, i / (freq * 0.005)) * (1 - i / n) ** 2
                v = int(12000 * env * (math.sin(2 * math.pi * 880 * t) + 0.3 * math.sin(2 * math.pi * 1760 * t)))
                frames.extend([v] * channels)
            if abs(size) != 16:
                return None
            return pygame.mixer.Sound(buffer=frames.tobytes())
        except (pygame.error, TypeError, ValueError):
            return None

    MUSIC_FADE = 0.6

    def music(self, name: str | None = None, choices: list | None = None):
        """Cambia la música con fundido. name: pista concreta; choices: elige una al azar de la lista."""
        if not self.audio:
            return
        folder = os.path.join(self.root, "Music")
        try:
            tracks = sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".ogg"))
        except OSError:
            return
        if not name:
            pool = [t for t in (choices or tracks) if t in tracks] or tracks
            others = [t for t in pool if t != self.current_music]
            name = random.choice(others or pool)
        if name == self.current_music and (pygame.mixer.music.get_busy() or self._pending_music):
            return
        self.current_music = name
        try:
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.fadeout(int(self.MUSIC_FADE * 1000))
                self._pending_music = (name, pygame.time.get_ticks() / 1000 + self.MUSIC_FADE)
            else:
                self._start_music(name)
        except pygame.error:
            pass

    def _start_music(self, name):
        self._pending_music = None
        try:
            if not safe_name(name):
                return
            pygame.mixer.music.load(os.path.join(self.root, "Music", name + ".ogg"))
            pygame.mixer.music.set_volume(self.music_volume)
            pygame.mixer.music.play(-1, fade_ms=900)
        except (pygame.error, TypeError):
            try:
                pygame.mixer.music.play(-1)
            except pygame.error:
                pass

    def update(self):
        """Llamar una vez por frame: arranca la canción pendiente cuando termina el fundido."""
        if self._pending_music and pygame.time.get_ticks() / 1000 >= self._pending_music[1]:
            self._start_music(self._pending_music[0])

    def set_volumes(self, music: float, sfx: float, voice: float | None = None):
        self.music_volume, self.sfx_volume = music, sfx
        if voice is not None:
            self.voice_volume = voice
        if self.audio:
            try:
                pygame.mixer.music.set_volume(music)
            except pygame.error:
                pass
