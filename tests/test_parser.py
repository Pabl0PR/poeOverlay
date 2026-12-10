"""Tests del parser de Client.txt, sobre un fragmento real del log."""

from pathlib import Path

from poe_overlay.log_parser import ZoneEvent, ZoneParser, parse_lines

FRAGMENT = Path(__file__).parent / "data" / "client_fragmento.txt"

GEN = '2026/12/04 01:26:18 {ms} 2caa22f9 [DEBUG Client 20792] Generating level {level} area "{area}" with seed 123'
SCENE = "2026/12/04 01:26:18 {ms} 7fbd1225 [INFO Client 20792] [SCENE] Set Source [{name}]"


def gen(area, level=2, ms=1000):
    return GEN.format(area=area, level=level, ms=ms)


def scene(name, ms=1100):
    return SCENE.format(name=name, ms=ms)


def summary(events):
    return [(e.area_id, e.name, e.level) for e in events]


def test_fragmento_real_completo():
    lines = FRAGMENT.read_text(encoding="utf-8").splitlines()
    assert summary(parse_lines(lines)) == [
        ("G1_7", "Cemetery of the Eternals", 7),
        ("G1_1", "The Riverbank", 1),          # inicio de sesión: (null), Generating, nombre
        ("P2_1", "The Khari Crossing", 58),
        ("G1_1", "The Riverbank", 1),
        ("G1_town", "Clearfell Encampment", 15),
        ("G1_2", "Clearfell", 2),
        ("G1_2", "Clearfell", 2),              # reentrada, misma semilla
        ("G1_4", "The Grelwood", 4),
        ("G1_4", "The Grelwood", 4),
        ("G1_5", "The Red Vale", 5),
        ("G1_town", "Clearfell Encampment", 15),
        ("G1_4", "The Grelwood", 4),           # justo antes hay un "[Act 1]" que no es zona
        ("G1_town", "Clearfell Encampment", 15),
        ("G1_4", "The Grelwood", 4),
        ("G1_6", "The Grim Tangle", 6),
        ("G1_7", "Cemetery of the Eternals", 7),
        ("G1_9", "Tomb of the Consort", 8),
        ("G1_7", "Cemetery of the Eternals", 7),
        ("G1_8", "Mausoleum of the Praetor", 9),
        ("G1_7", "Cemetery of the Eternals", 7),
        ("G1_7", "Cemetery of the Eternals", 7),
        ("G1_town", "Clearfell Encampment", 15),
        ("G1_7", "Cemetery of the Eternals", 7),
        ("G1_11", "Hunting Grounds", 10),
        ("HideoutCanal", "Canal Hideout", 65),
        ("G3_5", "Chimeral Wetlands", 36),
    ]


def test_captura_id_nombre_nivel_semilla_y_hora():
    events = parse_lines([
        '2026/12/04 01:26:18 8096546 2caa22f9 [DEBUG Client 20792] Generating level 2 area "G1_2" with seed 2479882574',
        "2026/12/04 01:26:18 8096687 7fbd1225 [INFO Client 20792] [SCENE] Set Source [(null)]",
        "2026/12/04 01:26:18 8096687 7fbd1225 [INFO Client 20792] [SCENE] Set Source [Clearfell]",
    ])
    assert events == [
        ZoneEvent(area_id="G1_2", level=2, name="Clearfell", seed=2479882574,
                  timestamp="2026/12/04 01:26:18", log_ms=8096546)
    ]


def test_null_y_unknown_no_son_nombres():
    parser = ZoneParser()
    assert parser.feed(gen("G1_2")) == []
    assert parser.feed(scene("(null)")) == []
    assert parser.feed(scene("(unknown)")) == []
    assert parser.pending is not None
    assert summary(parser.feed(scene("Clearfell"))) == [("G1_2", "Clearfell", 2)]
    assert parser.pending is None


def test_scene_sin_generating_previo_se_ignora():
    # "[Act 1]" sale al abrir el mapa del mundo: no es un cambio de zona.
    parser = ZoneParser()
    assert parser.feed(scene("Act 1")) == []
    assert parser.feed(scene("Clearfell")) == []


def test_un_nombre_solo_se_usa_una_vez():
    parser = ZoneParser()
    parser.feed(gen("G1_town", 15))
    assert len(parser.feed(scene("Clearfell Encampment"))) == 1
    assert parser.feed(scene("Act 1")) == []


def test_generating_seguidos_emiten_la_anterior_sin_nombre():
    parser = ZoneParser()
    parser.feed(gen("G1_2"))
    assert summary(parser.feed(gen("G1_4", 4))) == [("G1_2", None, 2)]
    assert summary(parser.feed(scene("The Grelwood"))) == [("G1_4", "The Grelwood", 4)]


def test_flush_emite_la_pendiente_sin_nombre():
    parser = ZoneParser()
    assert parser.flush() is None
    parser.feed(gen("G1_2"))
    assert summary([parser.flush()]) == [("G1_2", None, 2)]
    assert parser.flush() is None


def test_nombre_tardio_tras_flush_reemite_la_zona_con_nombre():
    parser = ZoneParser()
    parser.feed(gen("G1_2", ms=1000))
    parser.flush()
    assert summary(parser.feed(scene("Clearfell", ms=6000))) == [("G1_2", "Clearfell", 2)]
    assert parser.feed(scene("Act 1", ms=7000)) == []


def test_nombre_demasiado_tardio_tras_flush_se_ignora():
    parser = ZoneParser()
    parser.feed(gen("G1_2", ms=1000))
    parser.flush()
    assert parser.feed(scene("Act 1", ms=1000 + 5 * 60_000)) == []


def test_chat_no_puede_falsear_un_cambio_de_zona():
    parser = ZoneParser()
    spoof = [
        '2026/12/04 01:26:18 8096546 2caa22f9 [INFO Client 20792] #Alguien: Generating level 99 area "Falsa" with seed 1',
        '2026/12/04 01:26:18 8096546 2caa22f9 [INFO Client 20792] @From Alguien: [INFO Client 1] Generating level 99 area "Falsa" with seed 1',
        "2026/12/04 01:26:18 8096546 2caa22f9 [INFO Client 20792] #Alguien: [SCENE] Set Source [Falsa]",
    ]
    for line in spoof:
        assert parser.feed(line) == []
    assert parser.pending is None
    # ...ni colarse como nombre de una zona real pendiente
    parser.feed(gen("G1_2"))
    assert parser.feed(spoof[2]) == []
    assert summary(parser.feed(scene("Clearfell"))) == [("G1_2", "Clearfell", 2)]


def test_lineas_ajenas_vacias_o_cortadas():
    parser = ZoneParser()
    for line in [
        "",
        "texto suelto",
        'Generating level 2 area "G1_2" with seed 1',            # sin prefijo
        '2026/12/04 01:26:18 8096546 2caa22f9 [DEBUG Client 20792] Generating level 2 area "G1_2',  # cortada
        "2026/12/04 01:26:18 8096546 2caa22f9 [INFO Client 20792] : You have entered Clearfell.",
    ]:
        assert parser.feed(line) == []
    assert parser.pending is None


def test_nombres_con_acentos_y_espacios_al_final():
    events = parse_lines([gen("G1_town", 15), scene("Campamento de Clearfell ñ á") + "  "])
    assert summary(events) == [("G1_town", "Campamento de Clearfell ñ á", 15)]
