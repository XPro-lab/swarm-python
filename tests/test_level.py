"""Lector de los .ini originales."""
import os

from swarm.core.level import parse_level, parse_sections
from conftest import ASSETS


def test_carga_todos_los_niveles(levels):
    assert len(levels) == 102                       # Level 00 (créditos) + 101 niveles
    assert levels[0].name == "Credits"
    assert levels[1].name == "Training Level"
    assert 101 in levels


def test_plantilla_de_referencia_excluida(levels):
    assert all(l.name != "Reference Level" for l in levels.values())


def test_nivel_entrenamiento(levels):
    lv = levels[1]
    assert lv.kind == "ezt" and lv.num_ezt == 4
    assert lv.bonus_seconds == 45 and lv.bonus_points_per_second == 10
    assert lv.goody_factors == {"shield": 1}
    assert lv.start_vo == "Some Call it"


def test_oleadas_adicionales_heredan(levels):
    lv = levels[3]
    w1, w2, w3 = lv.waves
    assert (w1.max_bad_guys, w1.guys_per_minute) == (10, 30)
    assert w2.start_time == 60 and w2.factors["harvester"] == 10
    assert w3.factors["clag_bot"] == 1 and w3.factors["harvester"] == 3
    assert lv.wave_at(0) is w1 and lv.wave_at(61) is w2 and lv.wave_at(1000) is w3


def test_tipos_de_nivel(levels):
    kinds = {l.kind for l in levels.values()}
    assert kinds == {"ezt", "kill", "bonus"}
    assert levels[12].kind == "kill"


def test_niveles_con_maza(levels):
    mace = [l for l in levels.values() if l.has_mace]
    assert len(mace) == 6
    assert all(l.mace_length > 0 for l in mace if l.mace_length)


def test_comentarios_y_espacios():
    secs = parse_sections("// comentario\n[START RULES]\nLEVEL  NAME = Hola  // fin\n")
    assert secs == [("START RULES", {"LEVEL NAME": "Hola"})]
