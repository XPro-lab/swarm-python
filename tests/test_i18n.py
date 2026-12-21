"""Idiomas."""
from swarm.core import i18n


def test_espanol_por_defecto():
    i18n.set_language("es")
    assert i18n.T("Jugar") == "Jugar"


def test_ingles_frases_y_fragmentos():
    i18n.set_language("en")
    try:
        assert i18n.T("Jugar") == "Play"
        assert i18n.T("Música: 50%") == "Music: 50%"
        assert i18n.T("Nivel 14: A Little Payback") == "Level 14: A Little Payback"
        assert i18n.T("Controls") == "Controls"            # un texto ya en inglés no se estropea
        assert i18n.T("Monitor: 1 de 2") == "Monitor: 1 of 2"
    finally:
        i18n.set_language("es")


def test_ayuda_en_ingles_completa():
    assert len(i18n.HELP_EN) == 13          # un texto por panel de ayuda original
