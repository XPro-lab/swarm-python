from swarm.core.save import SaveData, MAX_SCORES


def test_guardar_y_cargar(tmp_path):
    p = tmp_path / "save.json"
    s = SaveData(str(p))
    s.settings["music_volume"] = 0.2
    s.unlock(7)
    s.save()
    s2 = SaveData(str(p))
    assert s2.settings["music_volume"] == 0.2 and s2.max_level == 7
    assert "keys" in s2.settings                     # valores por defecto mezclados


def test_records_ordenados_y_limitados(tmp_path):
    s = SaveData(str(tmp_path / "s.json"))
    for i in range(MAX_SCORES + 5):
        s.add_score(f"J{i}", i * 100, 1)
    scores = [e["score"] for e in s.highscores]
    assert len(scores) == MAX_SCORES and scores == sorted(scores, reverse=True)
    assert not s.qualifies(50) and s.qualifies(10 ** 6)


def test_archivo_corrupto(tmp_path):
    p = tmp_path / "save.json"
    p.write_text("{no es json")
    assert SaveData(str(p)).max_level == 1


def test_migracion_guardado_antiguo(tmp_path):
    import json
    p = tmp_path / "save.json"
    p.write_text(json.dumps({"settings": {"indestructible": True, "keys": {"fire": ["SPACE"]}}}))
    s = SaveData(str(p))
    assert s.settings["difficulty"] == "kids"
    assert "next_weapon" in s.settings["keys"]        # acciones nuevas añadidas
    assert s.settings["keys"]["fire"] == ["SPACE"]    # se respetan las teclas del jugador


def test_estadisticas(tmp_path):
    s = SaveData(str(tmp_path / "s.json"))
    s.add_stats(kills=5, best_level=3)
    s.add_stats(kills=2, best_level=2)
    assert s.stats["kills"] == 7 and s.stats["best_level"] == 3



def test_raptor_pasa_a_ser_t66x(tmp_path):
    """La nave R-9 Raptor se renombró T66-X: los guardados antiguos se actualizan solos."""
    import json
    from swarm.core.save import SaveData
    p = tmp_path / "save.json"
    p.write_text(json.dumps({"settings": {"ship": "raptor"}}), encoding="utf-8")
    assert SaveData(str(p)).settings["ship"] == "t66x"
