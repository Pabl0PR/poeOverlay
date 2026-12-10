"""Tests del formato de la ruta y de los mensajes de error con línea."""

import pytest

from poe_overlay.route import Note, load_route, parse_route
from poe_overlay.yaml_lines import YamlFileError


def errors(text):
    with pytest.raises(YamlFileError) as info:
        parse_route(text, "ruta.yaml")
    return [(p.line, p.message) for p in info.value.problems]


def test_ruta_valida_con_todas_las_formas_de_nota():
    route = parse_route("""
nombre: "Prueba"
pasos:
  - zona: "Clearfell"
    objetivo: "ir al norte"
    notas:
      - boss: "forma corta"
      - etiqueta: Gema
        texto: "forma larga"
      - "solo texto"
  - id: G1_town
    objetivo: "hablar"
    notas: "una sola nota como texto"
  - zona: "Nombre"
    id: G1_4
    objetivo: "ambos"
notas_de_zona:
  - id: G1_town
    notas:
      - recompensa: "x"
""")
    assert route.name == "Prueba"
    assert [s.zone.label for s in route.steps] == ["Clearfell", "G1_town", "Nombre"]
    assert route.steps[0].notes == (
        Note("boss", "forma corta"), Note("gema", "forma larga"), Note("nota", "solo texto"),
    )
    assert route.steps[1].notes == (Note("nota", "una sola nota como texto"),)
    assert route.steps[2].zone.area_id == "G1_4"
    assert route.steps[0].line == 4
    assert route.tags() == ["boss", "gema", "nota", "recompensa"]
    assert route.warnings == []


def test_valores_que_yaml_convertiria_se_leen_como_texto():
    route = parse_route("pasos:\n  - zona: 123\n    objetivo: yes\n  - id: null_zone\n    objetivo: 4.5\n")
    assert route.steps[0].zone.name == "123"
    assert route.steps[0].objective == "yes"
    assert route.steps[1].objective == "4.5"


def test_falta_objetivo_indica_la_linea_del_paso():
    found = errors("""pasos:
  - zona: "A"
    objetivo: "ok"
  - zona: "B"
    notas:
      - boss: "x"
""")
    assert found == [(4, "al paso 2 le falta «objetivo»")]


def test_falta_zona():
    found = errors('pasos:\n  - objetivo: "sin zona"\n')
    assert len(found) == 1 and found[0][0] == 2
    assert "le falta la zona" in found[0][1]


def test_clave_mal_escrita_sugiere_la_correcta():
    found = errors('pasos:\n  - zona: "A"\n    objetvo: "x"\n')
    # un solo error, el útil: no añade además que "falta objetivo"
    assert found == [(3, "clave desconocida «objetvo» en el paso 1. ¿Querías decir «objetivo»?")]
    found = errors('pasos:\n  - zone: "A"\n    objetivo: "x"\n')
    assert found == [(2, "clave desconocida «zone» en el paso 1. ¿Querías decir «zona»?")]
    found = errors('pasos:\n  - zona: "A"\n    objetivo: "x"\n    cosa: 1\n')
    assert found[0][0] == 4 and "Claves válidas: zona, id, objetivo, notas." in found[0][1]


def test_varios_errores_a_la_vez_ordenados_por_linea():
    found = errors("""pasos:
  - zona: "A"
  - zona: ""
    objetivo: "x"
  - id: G1_2
    objetivo:
""")
    assert [line for line, _ in found] == [2, 3, 6]


def test_sintaxis_tabulador():
    found = errors('pasos:\n\t- zona: "A"\n')
    assert found[0][0] == 2
    assert "tabulador" in found[0][1]


def test_sintaxis_dos_puntos_sin_comillas():
    found = errors("pasos:\n  - zona: Clearfell\n    objetivo: Boss: mata al boss\n")
    assert found[0][0] == 3
    assert "comillas" in found[0][1]


def test_sintaxis_comillas_sin_cerrar():
    found = errors('pasos:\n  - zona: "Clearfell\n    objetivo: "x"\n')
    assert found[0][0] in (2, 3)
    assert "YAML mal formado" in found[0][1] and "comillas sin cerrar" in found[0][1]


def test_sintaxis_sangria():
    found = errors('pasos:\n  - zona: "A"\n     objetivo: "x"\n')
    assert found[0][0] == 3


def test_archivo_vacio_o_sin_pasos():
    assert errors("")[0][1].startswith("el archivo está vacío")
    assert errors("# solo comentarios\n")[0][1].startswith("el archivo está vacío")
    assert "falta la lista «pasos:»" in errors('nombre: "x"\n')[0][1]
    assert "vacío" in errors("pasos: []\n")[0][1]


def test_pasos_no_es_una_lista():
    found = errors('pasos:\n  zona: "A"\n  objetivo: "x"\n')
    assert found[0][0] == 2 and "debe ser una lista" in found[0][1]


def test_claves_repetidas():
    found = errors('pasos:\n  - zona: "A"\n    objetivo: "x"\n    objetivo: "y"\n')
    assert found == [(4, "la clave «objetivo» está repetida en el paso 1")]


def test_nota_con_formato_incorrecto():
    found = errors('pasos:\n  - zona: "A"\n    objetivo: "x"\n    notas:\n      - boss: "a"\n        gema: "b"\n')
    assert found[0][0] == 5 and "no tiene un formato válido" in found[0][1]
    found = errors('pasos:\n  - zona: "A"\n    objetivo: "x"\n    notas:\n      - etiqueta: boss\n')
    assert found[0][0] == 5 and "le falta «texto»" in found[0][1]


def test_notas_de_zona_con_errores():
    found = errors('pasos:\n  - zona: "A"\n    objetivo: "x"\nnotas_de_zona:\n  - notas:\n      - aviso: "x"\n')
    assert found[0][0] == 5 and "le falta la zona" in found[0][1]


def test_mensajes_para_el_overlay_y_la_consola():
    with pytest.raises(YamlFileError) as info:
        parse_route('pasos:\n  - zona: "A"\n  - zona: "B"\n', "ruta.yaml")
    assert info.value.short() == "ruta.yaml, línea 2: al paso 1 le falta «objetivo» (y 1 más)"
    assert info.value.describe().splitlines()[1] == "ruta.yaml: línea 3: al paso 2 le falta «objetivo»"


def test_load_route_archivo_inexistente_y_bom(tmp_path):
    with pytest.raises(YamlFileError) as info:
        load_route(tmp_path / "no_esta.yaml")
    assert "no existe" in str(info.value)
    path = tmp_path / "ruta.yaml"
    path.write_bytes(b"\xef\xbb\xbfpasos:\n  - zona: \"\xc3\x81rea\"\n    objetivo: \"x\"\n")
    route = load_route(path)
    assert route.steps[0].zone.name == "Área" and route.path == path


def test_load_route_no_utf8_indica_la_linea(tmp_path):
    path = tmp_path / "ruta.yaml"
    path.write_bytes(b'pasos:\n  - zona: "A"\n    objetivo: "caf\xe9"\n')
    with pytest.raises(YamlFileError) as info:
        load_route(path)
    assert info.value.problems[0].line == 3
    assert "UTF-8" in info.value.problems[0].message
