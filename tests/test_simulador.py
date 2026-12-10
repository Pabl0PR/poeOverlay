"""El simulador escribe líneas que el parser y el lector entienden, y nunca
toca el Client.txt real."""

import pytest

import simulador
from poe_overlay.log_parser import ZoneParser, parse_level_up
from poe_overlay.log_tailer import LogTailer


def read_events(tailer, parser):
    return [(e.area_id, e.name, e.level) for line in tailer.poll() for e in parser.feed(line)]


def test_el_overlay_lee_lo_que_escribe_el_simulador(tmp_path):
    log = tmp_path / "Client.txt"
    writer = simulador.LogWriter(log)
    tailer, parser = LogTailer(log), ZoneParser()
    assert read_events(tailer, parser) == []

    writer.login("G1_1", "The Riverbank", 1)
    writer.enter("G1_town", "Clearfell Encampment", 15)
    writer.world_map()                       # "[Act 1]": no es zona
    writer.chat('Generating level 99 area "Falsa" with seed 1')
    writer.enter("G1_2", "Clearfell", 2)
    writer.enter("G1_2", "Clearfell", 2)     # reentrada
    assert read_events(tailer, parser) == [
        ("G1_1", "The Riverbank", 1),
        ("G1_town", "Clearfell Encampment", 15),
        ("G1_2", "Clearfell", 2),
        ("G1_2", "Clearfell", 2),
    ]

    writer.truncate()
    writer.enter("G1_4", "The Grelwood", 4)
    assert read_events(tailer, parser) == [("G1_4", "The Grelwood", 4)]


def test_zona_sin_nombre_queda_pendiente_hasta_el_flush(tmp_path):
    log = tmp_path / "Client.txt"
    writer = simulador.LogWriter(log)
    tailer, parser = LogTailer(log), ZoneParser()
    tailer.poll()
    writer.enter("G9_9", None, 50)
    assert read_events(tailer, parser) == []
    assert parser.flush().area_id == "G9_9"


def test_lineas_con_crlf_y_misma_semilla_al_reentrar(tmp_path):
    log = tmp_path / "Client.txt"
    writer = simulador.LogWriter(log)
    writer.enter("G1_2", "Clearfell", 2)
    writer.enter("G1_2", "Clearfell", 2)
    raw = log.read_bytes()
    assert raw.count(b"\r\n") == 6 and raw.count(b"\n") == 6
    seeds = [line.rsplit(b" ", 1)[1] for line in raw.split(b"\r\n") if b"Generating" in line]
    assert len(seeds) == 2 and seeds[0] == seeds[1]


@pytest.mark.parametrize("path", [
    r"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"D:\Juegos\Grinding Gear Games\Path of Exile 2\logs\Client.txt",
    r"E:\SteamLibrary\steamapps\common\Otro\Client.txt",
])
def test_se_niega_a_escribir_en_el_log_real(path):
    with pytest.raises(simulador.RealLogError):
        simulador.LogWriter(path)


def test_la_demo_solo_usa_zonas_conocidas():
    assert set(simulador.DEMO) <= set(simulador.BY_ID)


def test_subidas_de_nivel_y_personaje_nuevo(tmp_path):
    log = tmp_path / "Client.txt"
    writer = simulador.LogWriter(log)
    tailer, parser = LogTailer(log), ZoneParser()
    tailer.poll()
    writer.new_character("Ranger")
    assert writer.level_up() == 2
    assert writer.level_up(16) == 16
    writer.chat(": Falso (Monk) is now level 99")
    writer.new_character()
    lines = tailer.poll()
    events = [e for line in lines for e in parser.feed(line)]
    assert [(e.area_id, e.level) for e in events] == [("G1_1", 1), ("G1_1", 1)]
    assert events[0].seed != events[1].seed                    # cada personaje, su instancia
    ups = [u for u in map(parse_level_up, lines) if u]
    assert [(u.name, u.character_class, u.level) for u in ups] == [("Simulado1", "Ranger", 2), ("Simulado1", "Ranger", 16)]
    assert writer.character == ["Simulado2", "Monk", 1]
