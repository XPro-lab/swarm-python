"""Actualizaciones automáticas desde las releases de GitHub del repositorio principal.

Flujo (todo en segundo plano; sin red o sin configurar, el juego funciona igual):

1. Pide a GitHub la última *release* del repositorio (público: sin token; si algún día fuera
   privado, con un token de solo lectura opcional, ver ACTUALIZACIONES.md).
2. Descarga `manifest.json` y `manifest.sig` y comprueba la firma Ed25519 con la clave pública
   fijada en `update_config.py`. Un manifiesto sin firma válida se rechaza y se avisa.
3. Rechaza versiones iguales o inferiores a la instalada (anti-rollback).
4. Si el jugador acepta, descarga el instalador y comprueba tamaño y SHA-256 contra el manifiesto firmado.
5. Lanza el instalador en modo silencioso (con argumentos fijos, sin shell) y el juego se cierra.

Seguridad: aunque el repositorio sea público, solo se instala lo firmado con la clave privada
(que no está en el repositorio): ni quien robe la cuenta de GitHub puede colar una versión.
Las redirecciones se siguen a mano, solo por HTTPS y solo hacia dominios de GitHub; el token
(si lo hay) solo se envía a api.github.com.
Este es el único módulo de `swarm/` que puede usar `subprocess` (lo vigila tests/test_security.py).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess  # nosec B404 - solo para lanzar el instalador ya verificado, con argumentos fijos
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import __version__, update_config

API_HOST = "api.github.com"
DOWNLOAD_HOST_SUFFIXES = ("github.com", "githubusercontent.com")     # destinos permitidos tras una redirección
MAX_JSON_BYTES = 1_000_000
MAX_MANIFEST_BYTES = 64 * 1024
MAX_SIG_BYTES = 1024
MAX_INSTALLER_BYTES = 400 * 1024 * 1024
TIMEOUT = 20
MAX_REDIRECTS = 3

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,39}/[A-Za-z0-9_.-]{1,100}$")
VERSION_RE = re.compile(r"^(\d{1,4})\.(\d{1,4})\.(\d{1,4})$")
INSTALLER_RE = re.compile(r"^SwarmPython-Setup-(\d{1,4})\.(\d{1,4})\.(\d{1,4})\.exe$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{20,255}$")

TOKEN_FILE = "update_token.bin"          # token guardado (en Windows, protegido con DPAPI)
TOKEN_IMPORT = "update_token.txt"        # lo deja el instalador; se importa y se borra


class UpdateError(Exception):
    pass


class NotNewer(UpdateError):
    """El manifiesto es válido pero no trae una versión más nueva que la instalada."""


class SignatureError(UpdateError):
    """La firma no coincide: el manifiesto no viene de quien publica el juego."""


# ---------------------------------------------------------------- versiones y manifiesto
def parse_version(s) -> tuple[int, int, int] | None:
    m = VERSION_RE.match(s) if isinstance(s, str) else None
    return tuple(int(x) for x in m.groups()) if m else None      # type: ignore[return-value]


@dataclass(frozen=True)
class Manifest:
    version: str
    installer: str
    sha256: str
    size: int
    notes: str


def verify_signature(data: bytes, signature_b64: str, public_key_b64: str) -> bool:
    """True si `signature_b64` (Ed25519, base64) es una firma válida de `data` con esa clave pública."""
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as e:
        raise UpdateError("falta la librería cryptography") from e
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64, validate=True))
        key.verify(base64.b64decode(signature_b64.strip(), validate=True), data)
    except (InvalidSignature, ValueError, TypeError):
        return False
    return True


def parse_manifest(data: bytes, current: str = __version__) -> Manifest:
    """Valida el manifiesto (ya comprobada su firma). Lanza NotNewer si no es más nuevo que `current`."""
    if len(data) > MAX_MANIFEST_BYTES:
        raise UpdateError("manifiesto demasiado grande")
    try:
        raw = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError) as e:
        raise UpdateError("manifiesto ilegible") from e
    if not isinstance(raw, dict):
        raise UpdateError("manifiesto no válido")
    version = raw.get("version")
    v = parse_version(version)
    inst = raw.get("installer")
    if v is None or not isinstance(inst, dict):
        raise UpdateError("manifiesto no válido")
    name, sha, size = inst.get("name"), inst.get("sha256"), inst.get("size")
    m = INSTALLER_RE.match(name) if isinstance(name, str) else None
    if not m or tuple(int(x) for x in m.groups()) != v:
        raise UpdateError("el nombre del instalador no coincide con la versión")
    if not isinstance(sha, str) or not SHA_RE.match(sha):
        raise UpdateError("huella SHA-256 no válida")
    if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= MAX_INSTALLER_BYTES:
        raise UpdateError("tamaño del instalador no válido")
    notes = raw.get("notes", "")
    notes = "".join(c for c in notes if c.isprintable())[:300] if isinstance(notes, str) else ""
    cur = parse_version(current)
    if cur is None or v <= cur:
        raise NotNewer(f"{version} no es más nueva que {current}")
    return Manifest(version, name, sha, size, notes)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def file_ok(path: str, m: Manifest) -> bool:
    try:
        return os.path.getsize(path) == m.size and sha256_file(path) == m.sha256
    except OSError:
        return False


def asset_url(release, name: str, repo: str, api: bool = True) -> str:
    """URL de un archivo de la release; solo se aceptan las del propio repositorio.

    api=True: URL de la API (necesaria con token, repositorio privado).
    api=False: enlace de descarga normal (repositorio público: no gasta consultas a la API).
    """
    assets = release.get("assets") if isinstance(release, dict) else None
    if not isinstance(assets, list):
        raise UpdateError("respuesta de GitHub no válida")
    for a in assets:
        if not (isinstance(a, dict) and a.get("name") == name):
            continue
        if api:
            url, prefix = a.get("url"), f"https://{API_HOST}/repos/{repo}/releases/assets/".lower()
            if isinstance(url, str) and url.lower().startswith(prefix) and url[len(prefix):].isdigit():
                return url
        else:
            url = a.get("browser_download_url")
            prefix = f"https://github.com/{repo}/releases/download/".lower()
            rest = url[len(prefix):] if isinstance(url, str) and url.lower().startswith(prefix) else ""
            tag, _, file = rest.partition("/")
            if tag and file == name and re.fullmatch(r"v?\d{1,4}\.\d{1,4}\.\d{1,4}", tag):
                return url
    raise UpdateError(f"falta {name} en la release")


# ---------------------------------------------------------------- token de lectura
def _dpapi(data: bytes, protect: bool) -> bytes:
    """Protege/desprotege con DPAPI de Windows: solo este usuario, en este equipo, puede leerlo."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    src = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise UpdateError("Windows no pudo proteger/leer el token")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def save_token(data_dir: str, token: str):
    token = token.strip()
    if not TOKEN_RE.match(token):
        raise UpdateError("el token no tiene un formato válido")
    raw = token.encode("ascii")
    if sys.platform == "win32":
        raw = _dpapi(raw, True)
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, TOKEN_FILE)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)


def import_token_file(data_dir: str):
    """Si el instalador dejó update_token.txt, lo guarda protegido y lo borra."""
    path = os.path.join(data_dir, TOKEN_IMPORT)
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > 512:
            return
        with open(path, encoding="utf-8-sig") as f:
            token = f.read().strip()
        save_token(data_dir, token)
        os.remove(path)
    except (OSError, UnicodeDecodeError, UpdateError):
        pass


def load_token(data_dir: str) -> str | None:
    env = os.environ.get("SWARM_UPDATE_TOKEN", "").strip()
    if env and TOKEN_RE.match(env):
        return env
    import_token_file(data_dir)
    try:
        with open(os.path.join(data_dir, TOKEN_FILE), "rb") as f:
            raw = f.read(2048)
        if sys.platform == "win32":
            raw = _dpapi(raw, False)
        token = raw.decode("ascii").strip()
    except (OSError, UnicodeDecodeError, UpdateError):
        return None
    return token if TOKEN_RE.match(token) else None


# ---------------------------------------------------------------- cliente de GitHub
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def host_allowed(url: str, first_hop: bool) -> bool:
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "").lower()
    if p.scheme != "https" or p.username or p.password:
        return False
    if first_hop:
        return host in (API_HOST, "github.com")
    return any(host == s or host.endswith("." + s) for s in DOWNLOAD_HOST_SUFFIXES)


class GitHubClient:
    """Lectura de la última release y descarga de sus archivos (token solo hacia api.github.com)."""

    def __init__(self, repo: str, token: str):
        if not REPO_RE.match(repo):
            raise UpdateError("repositorio de actualizaciones no válido")
        self.repo, self._token = repo, token
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _open(self, url: str, accept: str):
        for hop in range(MAX_REDIRECTS + 1):
            if not host_allowed(url, first_hop=hop == 0):
                raise UpdateError("dirección de descarga no permitida")
            headers = {"Accept": accept, "User-Agent": "SwarmPython-Updater", "X-GitHub-Api-Version": "2022-11-28"}
            if self._token and (urllib.parse.urlsplit(url).hostname or "").lower() == API_HOST:
                headers["Authorization"] = "Bearer " + self._token
            req = urllib.request.Request(url, headers=headers)             # noqa: S310 (https comprobado arriba)
            try:
                return self._opener.open(req, timeout=TIMEOUT)             # nosec B310
            except urllib.error.HTTPError as e:
                loc = e.headers.get("Location") if e.code in (301, 302, 303, 307, 308) else None
                e.close()
                if not loc:
                    raise UpdateError(f"GitHub respondió {e.code}") from e
                url = urllib.parse.urljoin(url, loc)
            except (urllib.error.URLError, OSError, ValueError) as e:
                raise UpdateError("sin conexión con GitHub") from e
        raise UpdateError("demasiadas redirecciones")

    def get_bytes(self, url: str, max_bytes: int, accept: str = "application/octet-stream") -> bytes:
        with self._open(url, accept) as r:
            data = r.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise UpdateError("respuesta demasiado grande")
        return data

    def latest_release(self) -> dict:
        data = self.get_bytes(f"https://{API_HOST}/repos/{self.repo}/releases/latest", MAX_JSON_BYTES,
                              "application/vnd.github+json")
        try:
            rel = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError) as e:
            raise UpdateError("respuesta de GitHub ilegible") from e
        if not isinstance(rel, dict):
            raise UpdateError("respuesta de GitHub no válida")
        return rel

    def download(self, url: str, dest: str, max_bytes: int, progress=None):
        got = 0
        with self._open(url, "application/octet-stream") as r, open(dest, "wb") as f:
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                got += len(chunk)
                if got > max_bytes:
                    raise UpdateError("el archivo es más grande de lo indicado en el manifiesto")
                f.write(chunk)
                if progress:
                    progress(got / max_bytes)


# ---------------------------------------------------------------- instalador
def launch_installer(path: str, updates_dir: str):
    """Ejecuta el instalador ya verificado, en silencio. Solo acepta un instalador de la carpeta de actualizaciones."""
    real = os.path.realpath(path)
    if os.path.dirname(real) != os.path.realpath(updates_dir) or not INSTALLER_RE.match(os.path.basename(real)):
        raise UpdateError("instalador fuera de la carpeta de actualizaciones")
    args = [real, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"]
    subprocess.Popen(args, close_fds=True)                                    # nosec B603


def cleanup(updates_dir: str, current: str = __version__):
    """Borra descargas a medias e instaladores de versiones ya instaladas."""
    cur = parse_version(current)
    try:
        names = os.listdir(updates_dir)
    except OSError:
        return
    for name in names:
        base = name[:-5] if name.endswith(".part") else name
        m = INSTALLER_RE.match(base)
        if not m:
            continue
        if name.endswith(".part") or (cur and tuple(int(x) for x in m.groups()) <= cur):
            try:
                os.remove(os.path.join(updates_dir, name))
            except OSError:
                pass


# ---------------------------------------------------------------- el actualizador
def es_ejecutable() -> bool:
    """True en el juego empaquetado: PyInstaller pone sys.frozen y Nuitka define __compiled__ en cada
    módulo compilado. Con `python main.py` (desarrollo) es False y no se busca ninguna actualización."""
    return bool(getattr(sys, "frozen", False)) or "__compiled__" in globals()


class Updater:
    """Estados: idle, disabled, checking, uptodate, check_failed, available, downloading, ready,
    installing, error (con `error` explicando qué ha pasado)."""

    def __init__(self, data_dir: str, *, client_factory=None, current: str = __version__, repo: str | None = None,
                 public_key: str | None = None, enabled: bool | None = None):
        self.data_dir = data_dir
        self.dir = os.path.join(data_dir, "updates")
        self.current = current
        self.repo = update_config.REPO if repo is None else repo
        self.public_key = update_config.PUBLIC_KEY if public_key is None else public_key
        self._client_factory = client_factory or GitHubClient
        if enabled is None:             # solo en el juego instalado (ejecutable de Windows) y ya configurado
            enabled = sys.platform == "win32" and es_ejecutable()
        self.enabled = bool(enabled and REPO_RE.match(self.repo or "") and self.public_key)
        self.state = "idle" if self.enabled else "disabled"
        self.manifest: Manifest | None = None
        self.path = ""
        self.progress = 0.0
        self.error = ""
        self.thread: threading.Thread | None = None
        self._client = None
        self._installer_url = ""

    # --- estado
    def _set(self, state: str):
        self.state = state

    def _fail(self, msg: str, state: str = "error"):
        self.error = msg
        self.state = state

    @property
    def actionable(self) -> bool:
        return self.state in ("available", "ready")

    def banner(self, en: bool = False) -> str | None:
        """Texto para el menú según el estado (None = no mostrar nada)."""
        s, m = self.state, self.manifest
        if s == "available" and m:
            return (f"Version {m.version} available · press U to download" if en
                    else f"Nueva versión {m.version} disponible · pulsa U para descargar")
        if s == "downloading":
            pct = int(self.progress * 100)
            return f"Downloading update... {pct}%" if en else f"Descargando actualización... {pct}%"
        if s == "ready":
            return ("Update ready · press U to install and restart" if en
                    else "Actualización lista · pulsa U para instalar y reiniciar")
        if s == "error":
            return f"Update rejected: {self.error}" if en else f"Actualización rechazada: {self.error}"
        return None

    # --- comprobar
    def start(self):
        if not self.enabled or self.thread is not None:
            return
        self.thread = threading.Thread(target=self._check, name="updater", daemon=True)
        self.thread.start()

    def _check(self):
        self._set("checking")
        try:
            cleanup(self.dir, self.current)
            token = load_token(self.data_dir) or ""          # opcional: solo para repositorios privados
            api = bool(token)
            client = self._client = self._client_factory(self.repo, token)
            release = client.latest_release()
            data = client.get_bytes(asset_url(release, "manifest.json", self.repo, api), MAX_MANIFEST_BYTES)
            sig = client.get_bytes(asset_url(release, "manifest.sig", self.repo, api), MAX_SIG_BYTES).decode("ascii")
            if not verify_signature(data, sig, self.public_key):
                raise SignatureError("la firma del manifiesto no es válida")
            manifest = parse_manifest(data, self.current)
            self._installer_url = asset_url(release, manifest.installer, self.repo, api)
            self.manifest = manifest
            self._set("available")
        except NotNewer:
            self._set("uptodate")
        except SignatureError as e:
            self._fail(str(e))                          # esto sí se muestra: puede ser una manipulación
        except (UpdateError, UnicodeDecodeError) as e:
            self._fail(str(e), "check_failed")           # sin red, sin release... se ignora en silencio
        except Exception as e:  # noqa: BLE001 - hilo de fondo: nada puede romper el juego
            self._fail(f"error inesperado ({type(e).__name__})", "check_failed")

    # --- descargar e instalar
    def download(self):
        if self.state != "available" or self.manifest is None:
            return
        self.progress = 0.0
        self._set("downloading")
        self.thread = threading.Thread(target=self._download, name="updater-download", daemon=True)
        self.thread.start()

    def _on_progress(self, f: float):
        self.progress = min(1.0, max(0.0, f))

    def _download(self):
        m = self.manifest
        assert m is not None and self._client is not None
        final = os.path.join(self.dir, m.installer)
        tmp = final + ".part"
        try:
            os.makedirs(self.dir, exist_ok=True)
            if not file_ok(final, m):
                self._client.download(self._installer_url, tmp, m.size, self._on_progress)
                if not file_ok(tmp, m):
                    raise UpdateError("el instalador descargado no coincide con el manifiesto firmado")
                os.replace(tmp, final)
            self.path = final
            self.progress = 1.0
            self._set("ready")
        except (UpdateError, OSError) as e:
            self._fail(str(e) or "no se pudo descargar")
        except Exception as e:  # noqa: BLE001
            self._fail(f"error inesperado ({type(e).__name__})")
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def install(self) -> bool:
        """Verifica de nuevo el instalador y lo lanza. True = el juego debe cerrarse ahora."""
        if self.state != "ready" or self.manifest is None:
            return False
        try:
            if not file_ok(self.path, self.manifest):
                raise UpdateError("el instalador ha cambiado en el disco")
            launch_installer(self.path, self.dir)
        except (UpdateError, OSError) as e:
            self._fail(str(e) or "no se pudo iniciar el instalador")
            return False
        self._set("installing")
        return True
