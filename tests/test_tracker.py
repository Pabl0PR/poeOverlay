"""Tests de la lógica de avance: revisitas, reentradas, ciudad, fuera de ruta."""

from poe_overlay import tracker as tr
from poe_overlay.log_parser import ZoneEvent
from poe_overlay.route import parse_route
from poe_overlay.tracker import RouteTracker

NAMES = {
    "G1_1": "The Riverbank",
    "G1_town": "Clearfell Encampment",
    "G1_2": "Clearfell",
    "G1_4": "The Grelwood",
    "G1_5": "The Red Vale",
    "G1_6": "The Grim Tangle",
    "HideoutCanal": "Canal Hideout",
}


def enter(tracker, area_id, name="auto"):
    if name == "auto":
        name = NAMES.get(area_id)
    return tracker.on_zone(ZoneEvent(area_id=area_id, level=1, name=name))


def make(yaml_text, **kwargs):
    return RouteTracker(parse_route(yaml_text), **kwargs)


# Ruta con revisita: Grelwood aparece dos veces.
REVISIT = """
pasos:
  - zona: "Clearfell"
    objetivo: "o1"
  - zona: "The Grelwood"
    objetivo: "o2"
  - zona: "The Red Vale"
    objetivo: "o3"
  - zona: "The Grelwood"
    objetivo: "o4 (segunda visita)"
  - id: G1_6
    objetivo: "o5"
"""


def test_avanza_solo_al_entrar_en_la_zona_del_paso_siguiente():
    t = make(REVISIT)
    assert enter(t, "G1_2") == tr.SAME
    assert t.index == 0
    assert enter(t, "G1_4") == tr.ADVANCE
    assert t.index == 1
    assert enter(t, "G1_5") == tr.ADVANCE
    assert t.index == 2


def test_reentrar_en_la_misma_zona_o_morir_no_avanza():
    t = make(REVISIT)
    enter(t, "G1_2")
    enter(t, "G1_4")
    for _ in range(3):  # morir / reentrar: mismo "Generating level" otra vez
        assert enter(t, "G1_4") == tr.SAME
    assert t.index == 1
    assert t.warning is None


def test_volver_a_la_ciudad_o_al_hideout_no_desincroniza_ni_avisa():
    t = make(REVISIT)
    enter(t, "G1_2")
    enter(t, "G1_4")
    assert enter(t, "G1_town") == tr.NEUTRAL
    assert enter(t, "HideoutCanal") == tr.NEUTRAL
    assert t.index == 1 and t.warning is None
    assert enter(t, "G1_4") == tr.SAME
    assert t.index == 1
    assert enter(t, "G1_5") == tr.ADVANCE


def test_revisita_la_misma_zona_en_dos_pasos_distintos():
    t = make(REVISIT)
    for area in ("G1_2", "G1_4", "G1_5"):
        enter(t, area)
    assert t.index == 2
    assert enter(t, "G1_4") == tr.ADVANCE      # segunda visita = paso 4
    assert t.index == 3
    assert enter(t, "G1_4") == tr.SAME         # reentrar en la segunda visita
    assert enter(t, "G1_town") == tr.NEUTRAL
    assert enter(t, "G1_4") == tr.SAME
    assert t.index == 3
    assert enter(t, "G1_6") == tr.ADVANCE
    assert t.index == 4


def test_recorrido_real_del_log_con_muertes_y_ciudad():
    # Secuencia sacada del fragmento real: town, G1_2 x2, G1_4 x2, G1_5, town, G1_4, town, G1_4, G1_6
    t = make(REVISIT)
    sequence = ["G1_town", "G1_2", "G1_2", "G1_4", "G1_4", "G1_5", "G1_town", "G1_4", "G1_town", "G1_4", "G1_6"]
    indexes = []
    for area in sequence:
        enter(t, area)
        indexes.append(t.index)
    assert indexes == [0, 0, 0, 1, 1, 2, 2, 3, 3, 3, 4]
    assert t.warning is None


def test_zona_fuera_de_ruta_avisa_y_no_salta_pasos():
    t = make(REVISIT)
    enter(t, "G1_2")
    assert enter(t, "G1_9", "Tomb of the Consort") == tr.OFF_ROUTE
    assert t.index == 0
    assert t.warning == "Fuera de ruta: «Tomb of the Consort»"


def test_zona_de_un_paso_lejano_no_salta_pero_dice_cual_es():
    t = make(REVISIT)
    enter(t, "G1_2")
    assert enter(t, "G1_6") == tr.OFF_ROUTE     # es la zona del paso 5, no del siguiente
    assert t.index == 0
    assert t.warning == "Fuera de ruta: «The Grim Tangle» (es la zona del paso 5)"


def test_zona_de_un_paso_anterior_es_fuera_de_ruta_y_no_retrocede():
    t = make(REVISIT)
    for area in ("G1_2", "G1_4", "G1_5", "G1_4", "G1_6"):
        enter(t, area)
    assert t.index == 4
    assert enter(t, "G1_2") == tr.OFF_ROUTE
    assert t.index == 4
    assert "paso 1" in t.warning


def test_el_aviso_desaparece_al_volver_a_la_ruta_o_a_la_ciudad():
    t = make(REVISIT)
    enter(t, "G1_2")
    enter(t, "G1_9", "Tomb of the Consort")
    assert t.warning
    enter(t, "G1_town")
    assert t.warning is None
    enter(t, "G1_9", "Tomb of the Consort")
    assert t.warning
    enter(t, "G1_2")
    assert t.warning is None


def test_si_el_paso_siguiente_espera_la_ciudad_si_avanza():
    t = make("""
pasos:
  - zona: "Clearfell"
    objetivo: "o1"
  - id: G1_town
    objetivo: "entregar la misión"
  - zona: "The Grelwood"
    objetivo: "o3"
""")
    enter(t, "G1_2")
    assert enter(t, "G1_town") == tr.ADVANCE
    assert t.index == 1
    assert enter(t, "G1_town") == tr.SAME
    assert enter(t, "G1_4") == tr.ADVANCE


def test_dos_pasos_seguidos_en_la_misma_zona_no_avanzan_solos():
    t = make("""
pasos:
  - zona: "Clearfell"
    objetivo: "mata al boss"
  - zona: "Clearfell"
    objetivo: "sal por el norte"
  - zona: "The Grelwood"
    objetivo: "o3"
""")
    enter(t, "G1_2")
    enter(t, "G1_2")
    assert t.index == 0
    assert t.next_step()
    assert enter(t, "G1_2") == tr.SAME
    assert enter(t, "G1_4") == tr.ADVANCE
    assert t.index == 2
    assert "pasos 1 y 2" in t.route.warnings[0]


def test_zona_por_id_y_por_nombre_sin_distinguir_mayusculas():
    t = make("""
pasos:
  - zona: "the   riverbank"
    objetivo: "o1"
  - id: g1_TOWN
    objetivo: "o2"
""")
    assert enter(t, "G1_1") == tr.SAME
    assert enter(t, "G1_town") == tr.ADVANCE


def test_con_id_y_nombre_manda_el_id():
    t = make("""
pasos:
  - zona: "Inicio"
    objetivo: "o1"
  - zona: "Nombre para mostrar"
    id: G1_4
    objetivo: "o2"
""")
    assert enter(t, "G1_99", "Nombre para mostrar") == tr.OFF_ROUTE
    assert enter(t, "G1_4", "The Grelwood") == tr.ADVANCE


def test_zona_sin_nombre_en_el_log_usa_el_ultimo_nombre_conocido():
    t = make(REVISIT)
    enter(t, "G1_2")
    enter(t, "G1_4")            # aprende G1_4 -> The Grelwood
    enter(t, "G1_5")
    assert enter(t, "G1_4", name=None) == tr.ADVANCE   # paso definido por nombre
    assert t.zone.name == "The Grelwood"


def test_zona_sin_nombre_y_desconocida_solo_casa_por_id():
    t = make(REVISIT)
    for area in ("G1_2", "G1_4", "G1_5", "G1_4"):
        enter(t, area)
    assert enter(t, "G1_6", name=None) == tr.ADVANCE   # paso definido por id
    assert t.zone.name == "The Grim Tangle" or t.zone.name is None


def test_hotkeys_manuales_con_limites_y_reinicio():
    t = make(REVISIT)
    assert not t.prev_step()
    for _ in range(10):
        t.next_step()
    assert t.index == 4
    assert not t.next_step()
    assert t.prev_step() and t.index == 3
    t.reset()
    assert t.index == 0


def test_paso_manual_borra_el_aviso_y_sigue_sincronizando():
    t = make(REVISIT)
    enter(t, "G1_2")
    enter(t, "G1_6")
    assert t.warning
    t.next_step()
    assert t.warning is None and t.index == 1
    assert enter(t, "G1_5") == tr.ADVANCE


def test_fin_de_ruta():
    t = make(REVISIT)
    for area in ("G1_2", "G1_4", "G1_5", "G1_4", "G1_6"):
        enter(t, area)
    view = t.view()
    assert (view.step_number, view.step_total) == (5, 5)
    assert view.next_zone is None and view.next_objective is None
    assert enter(t, "G1_6") == tr.SAME
    assert enter(t, "G1_2") == tr.OFF_ROUTE
    assert t.index == 4


def test_sin_ruta_solo_muestra_la_zona():
    t = RouteTracker(None)
    assert enter(t, "G1_2") == tr.NO_ROUTE
    view = t.view()
    assert view.zone_name == "Clearfell" and view.step_number == 0 and view.objective is None


def test_show_zone_solo_muestra_y_no_mueve_la_ruta():
    t = make(REVISIT)
    t.show_zone(ZoneEvent(area_id="G1_4", level=4, name="The Grelwood"))
    assert t.index == 0 and t.warning is None
    assert t.view().zone_name == "The Grelwood"


def test_cambiar_de_ruta_conserva_el_paso_y_lo_ajusta_si_hay_menos():
    t = make(REVISIT)
    for _ in range(4):
        t.next_step()
    t.set_route(parse_route("pasos:\n  - zona: A\n    objetivo: o\n  - zona: B\n    objetivo: o\n"))
    assert t.index == 1
    t.set_route(None)
    assert t.index == 0 and t.view().step_number == 0


def test_zonas_neutrales_configurables():
    t = make(REVISIT, neutral_patterns=["G1_9"])
    enter(t, "G1_2")
    assert enter(t, "G1_9", "Tomb of the Consort") == tr.NEUTRAL
    assert enter(t, "G1_town") == tr.OFF_ROUTE


NOTES = """
pasos:
  - zona: "Clearfell"
    objetivo: "o1"
    notas:
      - boss: "El boss X da una support gem"
      - gema: "Coge la gema"
      - "nota sin etiqueta"
  - zona: "The Grelwood"
    objetivo: "o2"
notas_de_zona:
  - id: G1_town
    notas:
      - recompensa: "Recoge la recompensa"
  - zona: "Clearfell"
    notas:
      - aviso: "Cuidado aquí"
"""


def test_vista_objetivo_siguiente_y_notas():
    t = make(NOTES)
    enter(t, "G1_2")
    view = t.view()
    assert (view.zone_name, view.zone_id, view.zone_level) == ("Clearfell", "G1_2", 1)
    assert view.objective == "o1" and view.in_step_zone
    assert (view.next_zone, view.next_objective) == ("The Grelwood", "o2")
    assert [(n.tag, n.text) for n in view.notes] == [
        ("boss", "El boss X da una support gem"),
        ("gema", "Coge la gema"),
        ("nota", "nota sin etiqueta"),
        ("aviso", "Cuidado aquí"),            # nota de zona
    ]


def test_etiquetas_desactivadas_ocultan_sus_notas():
    t = make(NOTES)
    enter(t, "G1_2")
    enabled = {"boss": True, "gema": False, "aviso": False}
    view = t.view(lambda tag: enabled.get(tag, True))
    assert [n.tag for n in view.notes] == ["boss", "nota"]


def test_notas_de_zona_siguen_a_la_zona_actual_no_al_paso():
    t = make(NOTES)
    enter(t, "G1_2")
    enter(t, "G1_town")
    view = t.view()
    assert not view.in_step_zone and view.step_zone == "Clearfell"
    assert [n.tag for n in view.notes] == ["boss", "gema", "nota", "recompensa"]
