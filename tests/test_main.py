"""Punto de entrada: la autoprueba que GitHub Actions ejecuta sobre cada ejecutable."""
import pytest


def test_autoprueba_del_ejecutable(tmp_path, monkeypatch):
    pytest.importorskip("pygame")
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    import main
    informe = tmp_path / "informe.txt"
    monkeypatch.setattr(main, "FROZEN", True)            # como si fuera el ejecutable
    assert main.self_test(str(informe)) == 0, informe.read_text(encoding="utf-8")
    assert "RESULTADO: OK" in informe.read_text(encoding="utf-8")
    monkeypatch.setattr(main, "FROZEN", False)           # con `python main.py` se detecta y falla
    assert main.self_test(str(informe)) == 1
    assert "FAIL ejecutable" in informe.read_text(encoding="utf-8")
