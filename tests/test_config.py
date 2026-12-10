"""Tests de la configuración, los hotkeys y el progreso guardado."""

from pathlib import Path

import pytest

from poe_overlay import hotkeys as hk
from poe_overlay.config import DEFAULT_HOTKEYS, load_config, parse_config, save_window_position
from poe_overlay.leveling import Character
from poe_overlay.route import load_route
from poe_overlay.state import State, load_state, save_state
from poe_overlay.tracker import Zone
from poe_overlay.yaml_lines import YamlFileError

ROOT = Path(__file__).resolve().parent.parent
MINIMAL = "client_txt: 'C:\\juego\\logs\\Client.txt'\nruta: mi_ruta.yaml\n"


def parse(text, path=Path("C:/overlay/config.yaml")):
    return parse_config(text, path)


def errors(text):
    with pytest.raises(YamlFileError) as info:
        parse(text)
    return [(p.line, p.message) for p in info.value.problems]


# ------------------------------------------------------------- configuración

def test_los_archivos_entregados_se_cargan_sin_errores():
    config = load_config(ROOT / "config.yaml")
    assert config.client_txt.name == "Client.txt"
    assert config.hotkeys == DEFAULT_HOTKEYS
    assert set(config.hotkey_combos) == set(DEFAULT_HOTKEYS)
    assert config.neutral_zones == ["*_town", "Hideout*"]
    route = load_route(ROOT / "ruta_ejemplo.yaml")
    assert 3 <= len(route.steps) <= 4
    assert all("EJEMPLO" in step.objective for step in route.steps)
    assert route.warnings == []


def test_minima_usa_valores_por_defecto_y_rutas_relativas_al_config():
    config = parse(MINIMAL)
    assert config.client_txt == Path("C:/juego/logs/Client.txt")
    assert config.route_path == Path("C:/overlay/mi_ruta.yaml")
    assert config.state_path == Path("C:/overlay/progreso.json")
    assert config.game_window_title == "Path of Exile 2"
    assert config.window.only_when_game_active and not config.window.show_zone_id
    assert config.tag_enabled("cualquiera")


def test_ventana_etiquetas_y_colores():
    config = parse(MINIMAL + """
ventana:
  x: -1200
  y: 50
  ancho: 500
  tam_fuente: 14
  opacidad: 0,8
  opacidad_fondo: 0
  mostrar_id_zona: sí
  solo_con_juego_activo: false
etiquetas:
  Boss: true
  gema: no
colores_etiquetas:
  gema: "#00ff00"
zonas_neutrales: []
""")
    win = config.window
    assert (win.x, win.y, win.width, win.font_size) == (-1200, 50, 500, 14)
    assert (win.opacity, win.background_opacity) == (0.8, 0.0)
    assert win.show_zone_id and not win.only_when_game_active
    assert config.tag_enabled("BOSS") and not config.tag_enabled("gema") and config.tag_enabled("otra")
    assert config.tag_color("gema") == "#00ff00"
    assert config.neutral_zones == []


def test_la_etiqueta_nivel_tiene_su_color_purpura():
    config = parse(MINIMAL)
    assert config.tag_color("Nivel") == "#bc8cff"
    assert config.tag_color("nivel") != config.tag_color("inventada")
    assert parse(MINIMAL + 'colores_etiquetas:\n  nivel: "#123456"\n').tag_color("nivel") == "#123456"


def test_errores_con_linea():
    found = errors("""client_txt: 'C:\\x\\Client.txt'
ruta: r.yaml
ventana:
  tam_fuente: grande
  opacidad: 3
  anchura: 400
hotkeys:
  paso_siguiente: "ctrl+alt+flecha"
  paso_anterior: "ctrl+alt"
etiquetas:
  boss: quizá
colores_etiquetas:
  boss: rojo
""")
    lines = [line for line, _ in found]
    assert lines == [4, 5, 6, 8, 9, 11, 13]
    text = " | ".join(message for _, message in found)
    assert "«ventana.tam_fuente» debe ser un número entero" in text
    assert "«ventana.opacidad» debe estar entre 0.1 y 1.0" in text
    assert "clave desconocida «anchura»" in text and "¿Querías decir «ancho»?" in text
    assert "tecla desconocida «flecha»" in text
    assert "le falta la tecla" in text
    assert "«etiquetas.boss» debe ser true o false" in text
    assert "debe ser un color" in text


def test_faltan_claves_obligatorias_y_archivo_vacio():
    assert [m for _, m in errors("ventana:\n  x: 1\n")] == ["falta «client_txt»", "falta «ruta»"]
    assert "vacío" in errors("")[0][1]


def test_barras_invertidas_entre_comillas_dobles_explica_el_arreglo():
    found = errors('client_txt: "C:\\Program Files\\Client.txt"\nruta: r.yaml\n')
    assert found[0][0] == 1 and "comillas simples" in found[0][1]


def test_hotkey_vacio_lo_desactiva_y_duplicado_es_error():
    config = parse(MINIMAL + 'hotkeys:\n  reiniciar_ruta: ""\n  recargar_ruta:\n')
    assert "reiniciar_ruta" not in config.hotkey_combos and "recargar_ruta" not in config.hotkey_combos
    assert "paso_siguiente" in config.hotkey_combos
    found = errors(MINIMAL + 'hotkeys:\n  paso_anterior: "ALT + Ctrl + Right"\n')
    assert found[0][0] == 4 and "misma combinación que «paso_siguiente»" in found[0][1]


def test_config_inexistente(tmp_path):
    with pytest.raises(YamlFileError) as info:
        load_config(tmp_path / "config.yaml")
    assert "no existe" in str(info.value)


# ---------------------------------------------------------- guardar posición

def test_guardar_posicion_solo_toca_x_e_y(tmp_path):
    original = (ROOT / "config.yaml").read_text(encoding="utf-8")
    path = tmp_path / "config.yaml"
    path.write_text(original, encoding="utf-8", newline="")
    assert save_window_position(path, 1234, -56)
    after = path.read_text(encoding="utf-8")
    config = load_config(path)
    assert (config.window.x, config.window.y) == (1234, -56)
    changed = [(a, b) for a, b in zip(original.splitlines(), after.splitlines()) if a != b]
    assert len(changed) == 2 and len(original.splitlines()) == len(after.splitlines())
    assert all("#" in new and old.split("#", 1)[1] == new.split("#", 1)[1] for old, new in changed)


def test_guardar_posicion_conserva_crlf_y_anade_claves_que_faltan(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_bytes(b"client_txt: 'C:\\x.txt'\r\nruta: r.yaml\r\nventana:\r\n  ancho: 300   # comentario\r\n  y: 5\r\n")
    assert save_window_position(path, 10, 20)
    raw = path.read_bytes()
    assert b"\n" not in raw.replace(b"\r\n", b"")
    assert b"ancho: 300   # comentario" in raw
    config = load_config(path)
    assert (config.window.x, config.window.y, config.window.width) == (10, 20, 300)


def test_guardar_posicion_sin_bloque_ventana_no_toca_el_archivo(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL, encoding="utf-8")
    assert not save_window_position(path, 10, 20)
    assert path.read_text(encoding="utf-8") == MINIMAL
    path.write_text(MINIMAL + "ventana: {x: 1, y: 2}\n", encoding="utf-8")
    assert not save_window_position(path, 10, 20)
    assert "ventana: {x: 1, y: 2}" in path.read_text(encoding="utf-8")


# ------------------------------------------------------------------- hotkeys

def test_parse_hotkey():
    assert hk.parse_hotkey("ctrl+alt+right") == (hk.MOD_CONTROL | hk.MOD_ALT, 0x27)
    assert hk.parse_hotkey(" Ctrl + Shift + F5 ") == (hk.MOD_CONTROL | hk.MOD_SHIFT, 0x74)
    assert hk.parse_hotkey("alt+h") == (hk.MOD_ALT, ord("H"))
    assert hk.parse_hotkey("f9") == (0, 0x78)
    assert hk.parse_hotkey("ctrl+alt+izquierda") == hk.parse_hotkey("ctrl+alt+left")
    assert hk.parse_hotkey("win+numpad3") == (hk.MOD_WIN, 0x63)


@pytest.mark.parametrize("bad", ["", "ctrl+", "ctrl+alt", "ctrl+a+b", "ctrl+flecha", "+a"])
def test_parse_hotkey_invalido(bad):
    with pytest.raises(ValueError):
        hk.parse_hotkey(bad)


# ------------------------------------------------------------------ progreso

def test_progreso_ida_y_vuelta(tmp_path):
    path = tmp_path / "progreso.json"
    state = State(route_path="C:/overlay/ruta.yaml", step_index=6,
                  zone=Zone("G1_4", "The Grelwood", 4), known_names={"G1_4": "The Grelwood"},
                  character=Character("Yo", "Monk", 16, "2026/12/03 18:23:33", 15, True, 4242))
    save_state(path, state)
    assert load_state(path) == state
    assert '"paso": 7' in path.read_text(encoding="utf-8")
    assert not (tmp_path / "progreso.json.tmp").exists()


@pytest.mark.parametrize("content", ["", "{no es json", "[1, 2]", '{"paso": "tres", "zona": 5, "zonas_conocidas": []}', '{"paso": -4}'])
def test_progreso_danado_empieza_de_cero(tmp_path, content):
    path = tmp_path / "progreso.json"
    path.write_text(content, encoding="utf-8")
    assert load_state(path) == State()
    assert load_state(tmp_path / "no_existe.json") == State()


def test_progreso_sin_personaje_o_con_datos_raros(tmp_path):
    path = tmp_path / "progreso.json"
    path.write_text('{"paso": 3}', encoding="utf-8")                      # progreso de una versión anterior
    assert load_state(path).character == Character() and load_state(path).step_index == 2
    path.write_text('{"personaje": {"nivel": 500, "nombre": 7, "armas_vistas_hasta": -1, "en_ciudad": "si"}}',
                    encoding="utf-8")
    assert load_state(path).character == Character()
    path.write_text('{"personaje": {"nivel": 7, "clase": "Monk"}}', encoding="utf-8")
    assert load_state(path).character == Character(character_class="Monk", level=7)


# --------------------------------------------------------------------- nivel

def test_ventana_de_nivel_por_defecto_y_configurada():
    config = parse(MINIMAL)
    assert config.level.enabled and config.level.weapon == "auto"
    assert config.level.guide_path == Path("C:/overlay/guia_nivel.yaml")
    config = parse(MINIMAL + "nivel:\n  mostrar: false\n  guia: guias/otra.yaml\n  arma: crossbow\n")
    assert not config.level.enabled and config.level.weapon == "crossbow"
    assert config.level.guide_path == Path("C:/overlay/guias/otra.yaml")
    assert parse(MINIMAL + "nivel:\n").level.enabled


def test_errores_en_la_seccion_nivel():
    found = errors(MINIMAL + "nivel:\n  mostar: true\n  arma: [bow]\n  mostrar: quizá\n")
    assert found == [
        (4, "clave desconocida «mostar» en «nivel». ¿Querías decir «mostrar»?"),
        (5, "«nivel.arma» debe ser un texto"),
        (6, "«nivel.mostrar» debe ser true o false"),
    ]
