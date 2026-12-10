"""Tests de la lógica de nivel: penalización de exp, ritmo de la guía,
seguimiento del personaje y avisos de armas."""

from pathlib import Path

import pytest

from poe_overlay.leveling import (
    NORMAL, OVER, UNDER, Character, CharacterTracker, build_level_view, catch_up,
    exp_multiplier, find_last_character_event, full_exp_range, is_campaign_zone, is_town,
    load_level_guide, parse_level_guide, penalty_threshold,
)
from poe_overlay.log_parser import LevelEvent, ZoneEvent, parse_level_up
from poe_overlay.tracker import Zone
from poe_overlay.yaml_lines import YamlFileError

ROOT = Path(__file__).resolve().parent.parent
LINE = "2026/12/03 18:23:33 24416812 3ef23348 [INFO Client 28692] {message}"

GUIDE = """
nombre: "Prueba"
actos:
  - nombre: "Acto 2"
    ids: "G2_*"
    fin: 28.5
    nota: "nota del acto"
    zonas:
      - id: G2_10_2
        zona: "Mawdun Mine"
        nivel: 15.5
      - id: "G2_3*"
        zona: "The Halani Gates"
        nivel: 17
      - zona: "Mastodon Badlands"
        nivel: 18
        exp: buena
        nota: "una nota"
      - id: G2_12_1
        zona: "The Dreadnought"
        nivel: 26
      - id: G2_12_2
        exp: buena
armas:
  quarterstaff:
    nombre: "bastón"
    bases:
      - { nivel: 16, base: "Crackling Quarterstaff", clave: true, nota: "a tope" }
      - { nivel: 4, base: "Long Quarterstaff" }
      - { nivel: 20, base: "Crescent Quarterstaff" }
  bow:
    bases:
      - { nivel: 5, base: "Shortbow" }
clases:
  Monk: quarterstaff
  acólito de chayula: quarterstaff
  Witch: ninguna
"""


def guide():
    return parse_level_guide(GUIDE, "guia.yaml")


def view(level, zone, *, cls="Monk", seen=99, neutral=False, weapon="auto", with_guide=True):
    character = Character(name="Yo", character_class=cls, level=level, weapons_seen=seen)
    return build_level_view(character, zone, guide() if with_guide else None, weapon=weapon, neutral=neutral)


HALANI = Zone("G2_3", "The Halani Gates", 20)


# ------------------------------------------------------------- penalización


def test_margen_sin_penalizacion_crece_cada_16_niveles():
    assert [penalty_threshold(n) for n in (1, 15, 16, 24, 31, 32, 48)] == [3, 3, 4, 4, 4, 5, 6]


def test_exp_completa_dentro_del_margen_y_formula_fuera():
    assert exp_multiplier(24, 28) == 1.0                    # el ejemplo de la guía: 24 -> 24-28
    assert exp_multiplier(24, 20) == 1.0
    assert exp_multiplier(24, 29) == pytest.approx((29 / 30) ** 1.3)
    assert exp_multiplier(15, 20) == pytest.approx((20 / (20 + 2 ** 2.5)) ** 1.3)
    assert exp_multiplier(30, 20) < 1.0                     # también penaliza ir muy por encima
    assert 0.0 < exp_multiplier(60, 5) < 0.01


def test_rango_de_niveles_con_exp_completa():
    assert full_exp_range(20) == (16, 24)
    assert full_exp_range(5) == (2, 8)
    assert full_exp_range(36) == (32, 41)
    low, high = full_exp_range(31)
    assert exp_multiplier(low, 31) == 1.0 and exp_multiplier(low - 1, 31) < 1.0
    assert exp_multiplier(high, 31) == 1.0 and exp_multiplier(high + 1, 31) < 1.0


def test_zonas_de_campana_y_ciudades():
    assert all(is_campaign_zone(a) for a in ("G1_2", "G2_10_1", "g4_8a", "P2_1", "C_G1_3"))
    assert not any(is_campaign_zone(a) for a in ("MapMire", "HideoutCanal", "G_Endgame_Town", "Abyss_Hub", None))
    assert is_town("G1_town") and is_town("P1_Town") and not is_town("G1_2") and not is_town(None)


# ------------------------------------------------------- subidas en el log


def test_subida_de_nivel_en_ingles_y_espanol():
    event = parse_level_up(LINE.format(message=": Xaoaky (Monk) is now level 16"))
    assert event == LevelEvent("Xaoaky", "Monk", 16, "2026/12/03 18:23:33")
    event = parse_level_up(LINE.format(message=": Xaoaky (Monje) es ahora nivel 8"))
    assert (event.name, event.character_class, event.level) == ("Xaoaky", "Monje", 8)
    event = parse_level_up(LINE.format(message=": Ñu_ño (Acólito de Chayula) es ahora nivel 100"))
    assert (event.name, event.character_class, event.level) == ("Ñu_ño", "Acólito de Chayula", 100)


@pytest.mark.parametrize("message", [
    "#Ruuak: My graphics card is level 1",                 # chat global
    "#Listo: : Yo (Monk) is now level 99",                 # chat que lo imita
    "@From Otro: : Yo (Monk) is now level 99",             # susurro que lo imita
    "Alguien: : Yo (Monk) is now level 99",                # chat local
    ": You cannot use a portal at this time.",
    ": Yo (Monk) is now level 1",                          # nadie «sube» a nivel 1
    ": Yo (Monk) is now level 101",
    ": Yo (Monk) has 3 items",                             # cifras antes del final
    ": Yo (Monk) 16",                                      # sin frase
    'Generating level 16 area "G2_1" with seed 5',
])
def test_lineas_que_no_son_subidas_de_nivel(message):
    assert parse_level_up(LINE.format(message=message)) is None


# -------------------------------------------------------------- personaje


def level_up(name, level, cls="Monk", ts=None):
    return LevelEvent(name, cls, level, ts)


def enter(area_id, level=10, seed=7, ts=None):
    return ZoneEvent(area_id=area_id, level=level, seed=seed, timestamp=ts)


def test_sigue_al_ultimo_personaje_que_sube_de_nivel():
    tracker = CharacterTracker()
    assert tracker.on_level_up(level_up("Uno", 7))
    c = tracker.character
    assert (c.name, c.character_class, c.level, c.weapons_seen) == ("Uno", "Monk", 7, 6)
    assert tracker.on_level_up(level_up("Uno", 8))
    assert tracker.character.weapons_seen == 6              # mismo personaje: no se tocan los avisos
    assert not tracker.on_level_up(level_up("Uno", 8))      # repetida: nada cambia
    tracker.on_level_up(level_up("Otro", 30, "Ranger"))
    c = tracker.character
    assert (c.name, c.character_class, c.level, c.weapons_seen) == ("Otro", "Ranger", 30, 29)


def test_riverbank_con_semilla_nueva_es_un_personaje_nuevo():
    tracker = CharacterTracker(Character("Viejo", "Monk", 19, weapons_seen=19))
    assert tracker.on_zone(enter("G1_1", level=1, seed=111))
    c = tracker.character
    assert (c.name, c.character_class, c.level, c.start_seed) == (None, None, 1, 111)
    assert not tracker.on_zone(enter("G1_1", level=1, seed=111))   # morir y reentrar: misma semilla
    tracker.on_level_up(level_up("Nuevo", 2))
    c = tracker.character
    assert (c.name, c.level, c.start_seed, c.weapons_seen) == ("Nuevo", 2, 111, 1)
    tracker.on_zone(enter("G1_1", level=1, seed=111))
    assert tracker.character.level == 2                             # sigue siendo el mismo
    tracker.on_zone(enter("G1_1", level=1, seed=222))
    assert tracker.character.level == 1 and tracker.character.name is None


def test_pasar_por_la_ciudad_da_por_vistos_los_avisos_de_armas():
    tracker = CharacterTracker(Character("Yo", "Monk", 16, weapons_seen=15))
    tracker.on_zone(enter("G2_1"))
    assert tracker.character.weapons_seen == 15            # sin pasar por la ciudad, sigue pendiente
    tracker.on_level_up(level_up("Yo", 17))
    assert tracker.character.weapons_seen == 15
    assert tracker.on_zone(enter("G2_town"))
    assert tracker.character.town_visited and tracker.character.weapons_seen == 15
    assert not tracker.on_zone(enter("G2_town"))           # reentrar en la ciudad no cambia nada
    assert tracker.on_zone(enter("G2_1"))                  # al salir, visto
    assert tracker.character.weapons_seen == 17 and not tracker.character.town_visited


def test_ajuste_manual_del_nivel():
    tracker = CharacterTracker()
    assert tracker.adjust(+1) and tracker.character.level == 2
    assert tracker.character.weapons_seen == 1 and tracker.character.updated
    tracker.adjust(-5)
    assert tracker.character.level == 1 and not tracker.adjust(-1)
    tracker.character.level = 100
    assert not tracker.adjust(+1)


def test_al_arrancar_solo_se_aplica_lo_mas_reciente_del_log():
    tracker = CharacterTracker(Character("Yo", "Monk", 12, updated="2026/12/03 10:00:00"))
    assert not catch_up(tracker, None)
    assert not catch_up(tracker, level_up("Yo", 11, ts="2026/12/03 09:00:00"))     # ya se sabía
    assert not catch_up(tracker, level_up("Yo", 12, ts="2026/12/03 10:00:00"))
    assert catch_up(tracker, level_up("Yo", 14, ts="2026/12/03 11:00:00"))
    assert tracker.character.level == 14
    assert catch_up(tracker, enter("G1_1", level=1, seed=5, ts="2026/12/04 00:00:00"))
    assert tracker.character.level == 1 and tracker.character.name is None


def test_busca_el_ultimo_evento_del_personaje_desde_el_final(tmp_path):
    log = tmp_path / "Client.txt"
    assert find_last_character_event(log) is None                   # no existe
    filler = [LINE.format(message=f"[SHADER] relleno {i} " + "x" * 80) for i in range(400)]
    lines = [
        LINE.format(message=": Viejo (Monk) is now level 40"),
        *filler,
        LINE.format(message='Generating level 1 area "G1_1" with seed 4242').replace("INFO", "DEBUG"),
        *filler,
        LINE.format(message=": Nuevo (Ranger) is now level 2"),
        LINE.format(message=": You cannot use a portal at this time."),
        LINE.format(message="#Chat: : Falso (Monk) is now level 99"),
        *filler,
    ]
    log.write_bytes("\r\n".join(lines).encode("utf-8") + b"\r\n")
    assert find_last_character_event(log) == LevelEvent("Nuevo", "Ranger", 2, "2026/12/03 18:23:33")
    # Sin la subida final, lo último es la entrada a The Riverbank.
    log.write_bytes("\r\n".join(lines[:len(filler) * 2 + 2]).encode("utf-8") + b"\r\n")
    event = find_last_character_event(log)
    assert isinstance(event, ZoneEvent) and (event.area_id, event.level, event.seed) == ("G1_1", 1, 4242)
    log.write_bytes("\r\n".join(filler).encode("utf-8"))
    assert find_last_character_event(log) is None


# ------------------------------------------------------------------- guía


def test_under_normal_y_over_frente_a_la_guia():
    v = view(15, HALANI)
    assert (v.status, v.diff, v.entry_level, v.exit_level, v.from_guide) == (UNDER, -2, 17, 18, True)
    assert v.zone_level == 20 and v.full_exp == (16, 24)
    assert v.multiplier == pytest.approx(exp_multiplier(15, 20))
    assert view(16, HALANI).status == UNDER
    assert [view(n, HALANI).status for n in (17, 18)] == [NORMAL, NORMAL]
    v = view(19, HALANI)
    assert (v.status, v.diff) == (OVER, 1)
    assert view(17, Zone("G2_3a", "The Halani Gates", 20)).from_guide       # el id admite comodines


def test_medios_niveles_y_ultima_zona_del_acto():
    mine = Zone("G2_10_2", "Mawdun Mine", 18)
    assert [view(n, mine).status for n in (14, 15, 17, 18)] == [UNDER, NORMAL, NORMAL, OVER]
    assert view(14, mine).diff == -1.5
    dreadnought = Zone("G2_12_1", "The Dreadnought", 31)
    v = view(28, dreadnought)                              # sale con el nivel de fin de acto
    assert (v.status, v.entry_level, v.exit_level) == (NORMAL, 26, 28.5)
    assert [view(n, dreadnought).status for n in (29, 30)] == [NORMAL, OVER]
    assert (v.act_name, v.act_end, v.act_note) == ("Acto 2", 28.5, "nota del acto")


def test_zona_reconocida_por_nombre_y_sus_notas():
    v = view(18, Zone("G2_5_1", "mastodon  badlands", 21))
    assert (v.status, v.exp, v.zone_note, v.from_guide) == (NORMAL, "buena", "una nota", True)


def test_sin_nivel_en_la_guia_se_usa_el_margen_de_exp():
    vanguard = Zone("G2_12_2", "Dreadnought Vanguard", 32)             # en la guía, pero sin «nivel»
    v = view(28, vanguard)
    assert (v.status, v.entry_level, v.exit_level, v.from_guide, v.exp) == (NORMAL, 28, 29, False, "buena")
    assert view(27, vanguard).status == UNDER and view(30, vanguard).status == OVER
    unknown = Zone("G3_5", "Chimeral Wetlands", 36)                    # ni está en la guía
    v = view(32, unknown)
    assert (v.status, v.entry_level, v.act_name) == (NORMAL, 32, None)
    assert view(32, unknown, with_guide=False).status == NORMAL         # ni hay guía


def test_ciudades_mapas_y_nivel_desconocido_no_dan_veredicto():
    v = view(16, Zone("G2_town", "The Ardura Caravan", 32), neutral=True)
    assert v.status is None and not v.cells and v.zone_level is None
    assert v.act_name == "Acto 2"                                       # pero sí el objetivo del acto
    assert view(90, Zone("MapMire", "Mire", 79)).status is None
    v = view(None, HALANI)
    assert v.status is None and v.zone_level == 20 and not v.cells
    assert view(16, None).status is None


def test_barra_de_niveles():
    v = view(15, HALANI)
    levels = [cell.level for cell in v.cells]
    assert levels == list(range(levels[0], levels[-1] + 1)) and 9 <= len(levels) <= 13
    assert {15, 16, 17, 18} <= set(levels)
    by_level = {cell.level: cell.multiplier for cell in v.cells}
    assert by_level[15] < 1.0 and by_level[16] == 1.0
    far = view(60, HALANI)                                 # muy lejos: la barra no crece sin límite
    assert len(far.cells) <= 13 and far.cells[0].level >= 1
    low = view(1, Zone("G1_2", "Clearfell", 2))
    assert low.cells[0].level == 1


def test_avisos_de_armas():
    v = view(16, HALANI, seen=15)
    assert v.weapon_name == "bastón" and v.weapon_new.name == "Crackling Quarterstaff" and v.weapon_new.key
    assert v.weapon_next.name == "Crescent Quarterstaff"
    assert view(16, HALANI, seen=16).weapon_new is None                 # ya pasó por la ciudad
    assert view(19, HALANI, seen=15).weapon_new.level == 16             # sigue pendiente niveles después
    assert view(20, HALANI, seen=15).weapon_new.level == 20             # manda la base más alta alcanzada
    assert view(3, HALANI, seen=0).weapon_new is None and view(3, HALANI).weapon_next.level == 4
    assert view(25, HALANI).weapon_next is None


def test_tipo_de_arma_segun_clase_o_fijado_en_config():
    assert view(16, HALANI, cls="Acólito de Chayula").weapon_name == "bastón"
    v = view(16, HALANI, cls="Witch")
    assert v.weapon_name is None and v.weapon_hint is None
    v = view(16, HALANI, cls="Titan")
    assert v.weapon_name is None and "Titan" in v.weapon_hint and "guia.yaml" not in v.weapon_hint
    assert view(16, HALANI, cls=None).weapon_hint is None               # nivel 1: aún no se sabe la clase
    assert view(16, HALANI, cls="Titan", weapon="Bow").weapon_name == "bow"
    assert view(16, HALANI, weapon="ninguna").weapon_name is None
    v = view(16, HALANI, weapon="espadon")
    assert v.weapon_name is None and "espadon" in v.weapon_hint and "quarterstaff, bow" in v.weapon_hint
    assert view(16, HALANI, with_guide=False).weapon_hint is None


# --------------------------------------------------------- formato del YAML


def problems(text):
    with pytest.raises(YamlFileError) as info:
        parse_level_guide(text, "guia.yaml")
    return info.value.describe()


def test_bases_ordenadas_y_clases_normalizadas():
    g = guide()
    assert [b.level for b in g.weapons["quarterstaff"].bases] == [4, 16, 20]
    assert g.classes == {"monk": "quarterstaff", "acólito de chayula": "quarterstaff", "witch": "ninguna"}
    assert g.weapons["bow"].name == "bow"                               # sin «nombre», la clave


def test_errores_con_linea():
    assert "línea 1: el archivo está vacío" in problems("")
    text = problems("actos:\n  - nombre: A\n    zonas:\n      - nivel: 3\n")
    assert "guia.yaml: línea 4: a la zona 1 de «A» le falta la zona" in text
    text = problems("actos:\n  - zonas:\n      - id: G1_2\n        nivle: 3\n        exp: regular\n")
    assert "línea 4: clave desconocida «nivle»" in text and "¿Querías decir «nivel»?" in text
    assert "línea 5: «exp» de la zona 1 de «Acto 1» debe ser «buena» o «mala»" in text
    text = problems("armas:\n  bow:\n    bases:\n      - { base: Shortbow }\n      - { nivel: 0, base: X }\n")
    assert "línea 4: a la base 1 del arma «bow» le falta «nivel»" in text
    assert "línea 5: «nivel» de la base 2 del arma «bow» debe estar entre 1 y 100" in text
    assert "línea 3: al arma «x» le falta la lista «bases»" in problems("armas:\n  x:\n    nombre: y\n")
    assert "línea 2: «fin» del acto 1 debe ser un número" in problems("actos:\n  - fin: mucho\n")
    text = problems("armas:\n  auto:\n    bases: []\nclases:\n  Monk: espadon\n")
    assert "línea 2: «auto» no vale como tipo de arma" in text
    assert "línea 5: «clases.Monk»: no hay ningún arma «espadon»" in text
    with pytest.raises(YamlFileError) as info:
        load_level_guide(ROOT / "no_existe.yaml")
    assert "no existe el archivo" in info.value.describe()


def test_la_guia_entregada_se_carga_y_cuadra_con_la_de_guythatdies():
    g = load_level_guide(ROOT / "guia_nivel.yaml")
    assert [act.name for act in g.acts] == ["Acto 1", "Acto 2", "Acto 3", "Acto 4"]
    assert [act.end_level for act in g.acts] == [13, 28.5, 41, 48]
    levels = {zone.name: zone.level for act in g.acts for zone in act.zones}
    assert levels["The Red Vale"] == 2 and levels["Mawdun Mine"] == 15.5 and levels["Deshar"] == 24
    assert levels["Sandswept Marsh"] == 28.5 and levels["Heart of the Tribe"] == 47
    good = {zone.name for act in g.acts for zone in act.zones if zone.exp == "buena"}
    assert good == {
        "The Red Vale", "Cemetery of the Eternals", "Tomb of the Consort", "Hunting Grounds",
        "The Manor Ramparts", "Buried Shrines", "Deshar", "The Spires of Deshar", "The Dreadnought",
        "Dreadnought Vanguard", "The Azak Bog", "Isle of Kin", "The Excavation",
    }
    for act in g.acts:                                  # el orden de la lista es el de la guía
        ordered = [zone.level for zone in act.zones if zone.level is not None]
        assert ordered == sorted(ordered)
    assert len(g.weapons) == 14
    for weapon in g.weapons.values():
        assert 16 in {b.level for b in weapon.bases} and any(b.key for b in weapon.bases)
    key_levels = {name: [b.level for b in g.weapons[name].bases if b.key][0] for name in ("bow", "spear", "talisman")}
    assert key_levels == {"bow": 16, "spear": 21, "talisman": 22}
    assert g.classes["monk"] == g.classes["monje"] == g.classes["invoker"] == "quarterstaff"
    assert g.classes["mercenario"] == "crossbow" and g.classes["bruja"] == "ninguna"
    # Las zonas con dos ids internos se reconocen con comodín.
    for area_id in ("G2_3", "G2_3a", "G4_8a", "G4_8b", "G4_11_1a"):
        assert g.locate(area_id, None)[1] is not None
    act, zone, following = g.locate("G1_15", "Ogham Manor")
    assert (act.name, zone.level, following) == ("Acto 1", 12, 13)
    assert g.locate("G2_town", None)[0].name == "Acto 2" and g.locate("MapMire", None) == (None, None, None)
