"""Actualizador: firmas, manifiesto, descargas y redirecciones. Sin red: el cliente de GitHub es un doble."""
import base64
import hashlib
import json
import os
import sys

import pytest

pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from conftest import ROOT  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
from swarm import updater as U  # noqa: E402

REPO = "alguien/swarm-releases"
API = f"https://api.github.com/repos/{REPO}/releases/assets/"


def _keys():
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return k, base64.b64encode(pub).decode()


def _manifest(version="1.1.0", payload=b"instalador de prueba", **over):
    m = {"version": version,
         "installer": {"name": f"SwarmPython-Setup-{version}.exe", "sha256": hashlib.sha256(payload).hexdigest(),
                       "size": len(payload)},
         "notes": "novedades"}
    m.update(over)
    return json.dumps(m).encode()


def _sign(k, data):
    return base64.b64encode(k.sign(data)).decode()


# ------------------------------------------------------------------ firmas
def test_firma_valida_y_manipulada():
    k, pub = _keys()
    data = _manifest()
    sig = _sign(k, data)
    assert U.verify_signature(data, sig, pub)
    assert not U.verify_signature(data + b" ", sig, pub)                  # manifiesto alterado
    assert not U.verify_signature(data, _sign(_keys()[0], data), pub)     # firmado con otra clave
    assert not U.verify_signature(data, "no-es-base64!!", pub)
    assert not U.verify_signature(data, sig, "tampoco")


# ------------------------------------------------------------------ manifiesto
def test_manifiesto_valido():
    m = U.parse_manifest(_manifest("1.2.3"), "1.0.0")
    assert m.version == "1.2.3" and m.installer == "SwarmPython-Setup-1.2.3.exe" and m.size == 20


@pytest.mark.parametrize("current", ["1.1.0", "1.2.0", "2.0.0"])
def test_no_acepta_version_igual_o_inferior(current):
    with pytest.raises(U.NotNewer):
        U.parse_manifest(_manifest("1.1.0"), current)


def test_compara_numericamente_no_como_texto():
    assert U.parse_manifest(_manifest("1.10.0"), "1.9.0").version == "1.10.0"
    with pytest.raises(U.NotNewer):
        U.parse_manifest(_manifest("1.9.0"), "1.10.0")


@pytest.mark.parametrize("bad", [
    b"no es json", b"[]", b'{"version": "1.1.0"}',
    _manifest(version="1.1"), _manifest(version="1.1.0; rm"),
    _manifest(**{"installer": {"name": "../Setup.exe", "sha256": "0" * 64, "size": 1}}),
    _manifest(**{"installer": {"name": "SwarmPython-Setup-1.1.0.exe", "sha256": "zz", "size": 1}}),
    _manifest(**{"installer": {"name": "SwarmPython-Setup-1.1.0.exe", "sha256": "0" * 64, "size": 10 ** 12}}),
    _manifest(**{"installer": {"name": "SwarmPython-Setup-1.1.0.exe", "sha256": "0" * 64, "size": True}}),
    # el nombre del instalador no coincide con la versión
    _manifest(**{"installer": {"name": "SwarmPython-Setup-9.9.9.exe", "sha256": "0" * 64, "size": 5}}),
    b"{" * 100000,
])
def test_manifiesto_manipulado_se_rechaza(bad):
    with pytest.raises(U.UpdateError) as e:
        U.parse_manifest(bad, "1.0.0")
    assert not isinstance(e.value, U.NotNewer)


def test_notas_se_limpian():
    m = U.parse_manifest(_manifest(notes="hola\x1b[31m" + "x" * 1000), "1.0.0")
    assert "\x1b" not in m.notes and len(m.notes) <= 300


# ------------------------------------------------------------------ red: destinos permitidos
@pytest.mark.parametrize("url,first,ok", [
    ("https://api.github.com/repos/a/b/releases/latest", True, True),
    ("http://api.github.com/x", True, False),
    ("https://evil.example/x", True, False),
    ("https://api.github.com.evil.example/x", True, False),
    ("https://user:pw@api.github.com/x", True, False),
    ("https://objects.githubusercontent.com/abc?sig=1", False, True),
    ("https://release-assets.githubusercontent.com/abc", False, True),
    ("https://github.com/a/b/x", False, True),
    ("https://github.com/a/b/releases/download/v1.0.0/manifest.json", True, True),   # repo público
    ("https://evilgithub.com/x", False, False),
    ("https://githubusercontent.com.evil.example/x", False, False),
    ("https://objects.githubusercontent.com/abc", True, False),       # el primer salto solo puede ser la API
])
def test_destinos_permitidos(url, first, ok):
    assert U.host_allowed(url, first) is ok


def test_url_de_archivo_debe_ser_del_propio_repo():
    rel = {"assets": [{"name": "manifest.json", "url": API + "123"},
                      {"name": "manifest.sig", "url": "https://api.github.com/repos/otro/repo/releases/assets/9"},
                      {"name": "x.exe", "url": API + "12/../../etc"}]}
    assert U.asset_url(rel, "manifest.json", REPO) == API + "123"
    for name in ("manifest.sig", "x.exe", "no-existe"):
        with pytest.raises(U.UpdateError):
            U.asset_url(rel, name, REPO)
    with pytest.raises(U.UpdateError):
        U.asset_url({"assets": "mal"}, "manifest.json", REPO)


def test_enlace_publico_debe_ser_del_propio_repo():
    dl = f"https://github.com/{REPO}/releases/download/"
    otro = "https://github.com/otro/repo/releases/download/"
    http = "http://github.com/" + REPO + "/releases/download/"
    rel = {"assets": [{"name": "manifest.json", "browser_download_url": dl + "v1.1.0/manifest.json"},
                      {"name": "manifest.sig", "browser_download_url": otro + "v1.1.0/manifest.sig"},
                      {"name": "a.exe", "browser_download_url": dl + "v1.1.0/../../a.exe"},
                      {"name": "b.exe", "browser_download_url": dl + "v1.1.0/otro.exe"},
                      {"name": "c.exe", "browser_download_url": http + "v1.1.0/c.exe"}]}
    assert U.asset_url(rel, "manifest.json", REPO, api=False) == dl + "v1.1.0/manifest.json"
    for name in ("manifest.sig", "a.exe", "b.exe", "c.exe", "no-existe"):
        with pytest.raises(U.UpdateError):
            U.asset_url(rel, name, REPO, api=False)


# ------------------------------------------------------------------ token
def test_token_se_guarda_y_se_importa(tmp_path, monkeypatch):
    monkeypatch.delenv("SWARM_UPDATE_TOKEN", raising=False)
    if sys.platform == "win32":
        pytest.skip("en Windows el token va protegido con DPAPI (se prueba a mano)")
    d = str(tmp_path)
    assert U.load_token(d) is None
    (tmp_path / U.TOKEN_IMPORT).write_text("github_pat_" + "A" * 40 + "\n")
    tok = U.load_token(d)
    assert tok == "github_pat_" + "A" * 40
    assert not (tmp_path / U.TOKEN_IMPORT).exists()                       # el texto plano se borra
    assert os.stat(tmp_path / U.TOKEN_FILE).st_mode & 0o077 == 0         # solo el usuario


def test_token_con_formato_raro_se_ignora(tmp_path, monkeypatch):
    monkeypatch.delenv("SWARM_UPDATE_TOKEN", raising=False)
    (tmp_path / U.TOKEN_IMPORT).write_text("corto\nBearer x")
    assert U.load_token(str(tmp_path)) is None
    with pytest.raises(U.UpdateError):
        U.save_token(str(tmp_path), "con espacios y ; raros")


# ------------------------------------------------------------------ flujo completo con un GitHub de mentira
class FakeClient:
    files: dict = {}
    release: dict = {}
    boom: Exception | None = None

    last_token = None

    def __init__(self, repo, token):
        self.repo, self.token = repo, token
        FakeClient.last_token = token

    def latest_release(self):
        if self.boom:
            raise self.boom
        return self.release

    def get_bytes(self, url, max_bytes):
        data = self.files[url]
        assert len(data) <= max_bytes
        return data

    def download(self, url, dest, max_bytes, progress=None):
        data = self.files[url]
        assert len(data) <= max_bytes
        with open(dest, "wb") as f:
            f.write(data)
        if progress:
            progress(1.0)


def _setup(tmp_path, monkeypatch, *, version="1.1.0", installer=b"instalador de prueba", sign_with=None,
           current="1.0.0", tamper_installer=False, token=False):
    """Por defecto como el juego real: repositorio público, sin token."""
    if token:
        monkeypatch.setenv("SWARM_UPDATE_TOKEN", "github_pat_" + "B" * 40)
    else:
        monkeypatch.delenv("SWARM_UPDATE_TOKEN", raising=False)
    k, pub = _keys()
    data = _manifest(version, installer)
    sig = _sign(sign_with or k, data)
    name = f"SwarmPython-Setup-{version}.exe"
    dl = f"https://github.com/{REPO}/releases/download/v{version}/"
    FakeClient.release = {"assets": [
        {"name": "manifest.json", "url": API + "1", "browser_download_url": dl + "manifest.json"},
        {"name": "manifest.sig", "url": API + "2", "browser_download_url": dl + "manifest.sig"},
        {"name": name, "url": API + "3", "browser_download_url": dl + name}]}
    inst = installer + (b"!" if tamper_installer else b"")
    FakeClient.files = {API + "1": data, API + "2": sig.encode(), API + "3": inst,
                        dl + "manifest.json": data, dl + "manifest.sig": sig.encode(), dl + name: inst}
    FakeClient.boom = None
    FakeClient.last_token = None
    return U.Updater(str(tmp_path), client_factory=FakeClient, current=current, repo=REPO, public_key=pub, enabled=True)


def test_actualizacion_completa(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch)
    assert up.state == "idle"
    up.start()
    up.thread.join(5)
    assert up.state == "available" and up.manifest.version == "1.1.0"
    assert "1.1.0" in up.banner() and "U" in up.banner()
    up.download()
    up.thread.join(5)
    assert up.state == "ready" and os.path.basename(up.path) == "SwarmPython-Setup-1.1.0.exe"
    launched = []
    monkeypatch.setattr(U.subprocess, "Popen", lambda args, **kw: launched.append((args, kw)))
    assert up.install() is True and up.state == "installing"
    args, kw = launched[0]
    assert args[0] == os.path.realpath(up.path) and "/VERYSILENT" in args and "shell" not in kw


def test_firma_de_otra_clave_se_rechaza_y_se_avisa(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch, sign_with=_keys()[0])
    up._check()
    assert up.state == "error" and "firma" in up.error
    assert up.banner() and not up.actionable


def test_instalador_manipulado_no_se_instala(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch, tamper_installer=True)
    up._check()
    up.download()
    up.thread.join(5)
    assert up.state == "error" and not up.actionable
    assert os.listdir(up.dir) == []                                       # ni el .part ni el instalador malo
    assert up.install() is False


def test_instalador_cambiado_tras_la_descarga_no_se_lanza(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch)
    up._check()
    up.download()
    up.thread.join(5)
    with open(up.path, "ab") as f:
        f.write(b"troyano")
    monkeypatch.setattr(U.subprocess, "Popen", lambda *a, **k: pytest.fail("no debe lanzarse"))
    assert up.install() is False and up.state == "error"


def test_no_hay_version_nueva(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch, current="1.1.0")
    up._check()
    assert up.state == "uptodate" and up.banner() is None


def test_rollback_a_version_firmada_anterior_se_rechaza(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch, version="0.9.0", current="1.0.0")      # manifiesto antiguo pero bien firmado
    up._check()
    assert up.state == "uptodate" and up.manifest is None


def test_sin_red_no_molesta(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch)
    FakeClient.boom = U.UpdateError("sin conexión con GitHub")
    up._check()
    assert up.state == "check_failed" and up.banner() is None


def test_error_inesperado_no_rompe_el_hilo(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch)
    FakeClient.boom = RuntimeError("fallo raro")
    up._check()
    assert up.state == "check_failed"


def test_repo_publico_sin_token_usa_enlaces_de_descarga(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch)
    up._check()
    assert up.state == "available" and FakeClient.last_token == ""
    assert up._installer_url.startswith(f"https://github.com/{REPO}/releases/download/v1.1.0/")


def test_con_token_usa_la_api(tmp_path, monkeypatch):
    up = _setup(tmp_path, monkeypatch, token=True)
    up._check()
    assert up.state == "available" and FakeClient.last_token.startswith("github_pat_")
    assert up._installer_url.startswith(API)


def test_sin_configurar_queda_desactivado(tmp_path, monkeypatch):
    monkeypatch.delenv("SWARM_UPDATE_TOKEN", raising=False)
    assert U.Updater(str(tmp_path), repo="", public_key="", enabled=True).state == "disabled"
    assert U.Updater(str(tmp_path), repo="malo", public_key="x", enabled=True).state == "disabled"
    up2 = U.Updater(str(tmp_path))                                         # en desarrollo (sin congelar) no hace nada
    up2.start()
    assert up2.thread is None and up2.state == "disabled"


def test_el_instalador_debe_estar_en_la_carpeta_de_actualizaciones(tmp_path):
    up_dir = tmp_path / "updates"
    up_dir.mkdir()
    fuera = tmp_path / "SwarmPython-Setup-1.1.0.exe"
    fuera.write_bytes(b"x")
    with pytest.raises(U.UpdateError):
        U.launch_installer(str(fuera), str(up_dir))
    raro = up_dir / "cmd.exe"
    raro.write_bytes(b"x")
    with pytest.raises(U.UpdateError):
        U.launch_installer(str(raro), str(up_dir))


def test_limpieza_de_descargas_viejas(tmp_path):
    d = tmp_path / "updates"
    d.mkdir()
    for n in ("SwarmPython-Setup-0.9.0.exe", "SwarmPython-Setup-1.0.0.exe", "SwarmPython-Setup-1.2.0.exe.part",
              "SwarmPython-Setup-1.2.0.exe", "otro.txt"):
        (d / n).write_bytes(b"x")
    U.cleanup(str(d), "1.0.0")
    assert sorted(os.listdir(d)) == ["SwarmPython-Setup-1.2.0.exe", "otro.txt"]


# ------------------------------------------------------------------ herramienta de publicación
def test_release_py_firma_y_verifica(tmp_path, monkeypatch):
    import release
    inst = tmp_path / "SwarmPython-Setup-1.4.0.exe"
    inst.write_bytes(b"contenido del instalador")
    k, pub = _keys()
    seed = k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    monkeypatch.setenv("SWARM_SIGNING_KEY", base64.b64encode(seed).decode())
    out = tmp_path / "out"
    # con otra clave pública (la del juego no corresponde a la privada) se niega a publicar
    otra = _keys()[1]
    assert release.main(["manifest", "--installer", str(inst), "--out", str(out), "--public-key", otra]) == 1
    assert release.main(["manifest", "--installer", str(inst), "--out", str(out), "--public-key", ""]) == 1
    assert not out.exists()
    assert release.main(["manifest", "--installer", str(inst), "--notes", "prueba", "--out", str(out),
                         "--public-key", pub]) == 0
    data = (out / "manifest.json").read_bytes()
    sig = (out / "manifest.sig").read_text()
    assert U.verify_signature(data, sig, pub)
    m = U.parse_manifest(data, "1.0.0")
    assert m.version == "1.4.0" and m.sha256 == hashlib.sha256(inst.read_bytes()).hexdigest()
    assert release.main(["verify", "--manifest", str(out / "manifest.json"), "--sig", str(out / "manifest.sig"),
                         "--public-key", pub]) == 0
    (out / "manifest.json").write_bytes(data.replace(b"1.4.0", b"9.9.9"))
    assert release.main(["verify", "--manifest", str(out / "manifest.json"), "--sig", str(out / "manifest.sig"),
                         "--public-key", pub]) == 1


def test_release_py_keygen_no_sobrescribe(tmp_path, capsys):
    import release
    p = tmp_path / "k.txt"
    assert release.main(["keygen", "--private-out", str(p)]) == 0
    pub = capsys.readouterr().out.strip().splitlines()[-1]
    assert len(base64.b64decode(pub)) == 32 and len(base64.b64decode(p.read_text().strip())) == 32
    assert release.main(["keygen", "--private-out", str(p)]) == 1
    assert release.main(["pubkey", "--private-file", str(p)]) == 0
    assert capsys.readouterr().out.strip() == pub                   # la misma pública, sin mostrar la privada


def test_detecta_el_juego_compilado(tmp_path, monkeypatch):
    """PyInstaller pone sys.frozen; Nuitka, __compiled__. Con cualquiera de los dos se activa en Windows."""
    assert not U.es_ejecutable()                                           # python main.py / pytest
    monkeypatch.setattr(U.sys, "platform", "win32")
    assert not U.Updater(str(tmp_path), repo=REPO, public_key=_keys()[1]).enabled
    monkeypatch.setitem(U.__dict__, "__compiled__", object())             # como en un módulo de Nuitka
    assert U.es_ejecutable() and U.Updater(str(tmp_path), repo=REPO, public_key=_keys()[1]).enabled
    monkeypatch.delitem(U.__dict__, "__compiled__")
    monkeypatch.setattr(U.sys, "frozen", True, raising=False)              # como en PyInstaller
    assert U.es_ejecutable()
