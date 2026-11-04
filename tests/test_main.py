"""Punto de entrada: la autoprueba que GitHub Actions ejecuta sobre el .exe compilado."""
import pytest


def test_autoprueba_del_ejecutable(tmp_path, monkeypatch):
    pytest.importorskip("pygame")
    pytest.importorskip("cryptography")
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    import main
    from swarm import updater
    informe = tmp_path / "informe.txt"
    # como si fuera el ejecutable compilado
    monkeypatch.setattr(updater, "es_ejecutable", lambda: True)
    assert main.self_test(str(informe)) == 0, informe.read_text(encoding="utf-8")
    assert "RESULTADO: OK" in informe.read_text(encoding="utf-8")
    # sin "compilar" se detecta y falla
    monkeypatch.setattr(updater, "es_ejecutable", lambda: False)
    assert main.self_test(str(informe)) == 1
    assert "FAIL detecta el ejecutable" in informe.read_text(encoding="utf-8")
