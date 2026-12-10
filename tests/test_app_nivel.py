"""Tests del coordinador con la ventana de nivel: subidas de nivel leídas del
log, personaje nuevo, avisos de armas, guía recargada en caliente y ventana
pegada bajo la de ruta."""

import os
import shutil
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import simulador  # noqa: E402
from poe_overlay import app as app_module  # noqa: E402
from poe_overlay.config import load_config  # noqa: E402
from poe_overlay.level_window import DOCK_GAP  # noqa: E402
from poe_overlay.leveling import NORMAL, UNDER  # noqa: E402
from poe_overlay.state import load_state  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ROUTE = 'pasos:\n  - zona: "Clearfell"\n    objetivo: "uno"\n'
CONFIG = """client_txt: Client.txt
ruta: ruta.yaml
ventana:
  x: 100
  y: 100
hotkeys:
  paso_siguiente: ""
  paso_anterior: ""
  mostrar_ocultar: ""
  reiniciar_ruta: ""
  recargar_ruta: ""
  modo_edicion: ""
  mostrar_ocultar_nivel: ""
  nivel_mas: ""
  nivel_menos: ""
"""


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def env(tmp_path, qapp, monkeypatch):
    (tmp_path / "config.yaml").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "ruta.yaml").write_text(ROUTE, encoding="utf-8")
    shutil.copy(ROOT / "guia_nivel.yaml", tmp_path / "guia_nivel.yaml")
    writer = simulador.LogWriter(tmp_path / "Client.txt")
    monkeypatch.setattr(app_module.winutil, "foreground_window_title", lambda: "Path of Exile 2")
    logged = []
    monkeypatch.setattr(app_module, "_log", logged.append)
    controllers = []

    def make(**kwargs):
        controller = app_module.Controller(qapp, load_config(tmp_path / "config.yaml"), **kwargs)
        controllers.append(controller)
        return controller

    yield make, writer, tmp_path, logged
    for controller in controllers:
        controller.shutdown()
        controller.overlay.close()
        controller.level_window.close()


def texts(controller):
    window = controller.level_window
    return window._header.text(), window._footer.text()


def test_personaje_nuevo_sube_de_nivel_y_se_compara_con_la_zona(env):
    make, writer, _, logged = env
    c = make()
    c.tick()
    assert c.characters.character.level is None and "Nivel ?" in texts(c)[0]

    writer.new_character("Monk")
    c.tick()
    character = c.characters.character
    assert (character.level, character.name) == (1, None)
    assert any("Personaje nuevo" in line for line in logged)
    writer.level_up()                                          # mata al Miller: nivel 2
    writer.enter("G1_town", "Clearfell Encampment", 15)
    c.tick()
    character = c.characters.character
    assert (character.name, character.character_class, character.level) == ("Simulado1", "Monk", 2)
    header, footer = texts(c)
    assert "Nivel 2" in header and "LEVEL" not in header       # en la ciudad no hay veredicto
    assert "Próxima arma: " in footer and "Long Quarterstaff" in footer and "Fin del Acto 1: nv 13" in footer

    writer.enter("G1_5", "The Red Vale", 5)
    c.tick()
    header, footer = texts(c)
    assert "● NORMAL" in header and "Monk nv 2 · guía 2→4 · zona 5" in header
    assert "★ Buena zona de exp" in footer and "Exp completa" in footer
    assert not c.level_window._bar.isHidden()

    writer.enter("G1_7", "Cemetery of the Eternals", 7)        # la guía pide nivel 5
    c.tick()
    assert "▼ UNDERLEVEL −3" in texts(c)[0] and "penalización" in texts(c)[1]
    writer.chat(": Simulado1 (Monk) is now level 50")          # el chat no sube de nivel a nadie
    c.tick()
    assert c.characters.character.level == 2


def test_aviso_de_armas_hasta_pasar_por_la_ciudad_y_sobrevive_al_reinicio(env):
    make, writer, folder, _ = env
    c = make()
    writer.new_character("Monk")
    writer.enter("G2_3", "The Halani Gates", 20)
    writer.level_up(15)
    c.tick()
    c.characters.character.weapons_seen = 15                   # lo anterior ya estaba visto
    writer.level_up(16)
    c.tick()
    assert "⚒ Nuevas armas en el vendor" in texts(c)[1] and "Crackling Quarterstaff" in texts(c)[1]
    writer.level_up(17)
    c.tick()
    assert "Crackling Quarterstaff" in texts(c)[1]             # sigue pendiente aunque subas otro nivel
    c.shutdown()

    saved = load_state(folder / "progreso.json").character
    assert (saved.name, saved.character_class, saved.level, saved.weapons_seen) == ("Simulado1", "Monk", 17, 15)
    c2 = make()
    c2.tick()
    assert c2.characters.character.level == 17 and "⚒ Nuevas armas en el vendor" in texts(c2)[1]
    writer.enter("G2_town", "The Ardura Caravan", 32)
    c2.tick()
    assert "⚒ Nuevas armas en el vendor" in texts(c2)[1]       # en la ciudad se sigue viendo
    writer.enter("G2_3", "The Halani Gates", 20)
    c2.tick()
    assert "Nuevas armas" not in texts(c2)[1] and "Próxima arma" in texts(c2)[1]


def test_al_arrancar_se_pone_al_dia_con_el_log_y_respeta_un_ajuste_posterior(env):
    make, writer, _, logged = env
    writer.new_character("Ranger")
    writer.level_up(2)
    writer.enter("G1_5", "The Red Vale", 5)
    writer.level_up(4)                                         # todo esto, con el overlay cerrado
    c = make()
    c.tick()
    character = c.characters.character
    assert (character.name, character.character_class, character.level) == ("Simulado1", "Ranger", 4)
    assert any("Personaje según el log" in line for line in logged)
    assert "● NORMAL" in texts(c)[0] and "Ranger nv 4" in texts(c)[0]

    c.run_action("nivel_mas")                                  # corrección a mano, posterior al log
    assert c.characters.character.level == 5
    c.run_action("nivel_menos")
    c.run_action("nivel_menos")
    assert c.characters.character.level == 3
    c.shutdown()
    c2 = make()
    assert c2.characters.character.level == 3                  # el log es más antiguo: no la pisa
    writer.level_up(6)
    c2.tick()
    assert c2.characters.character.level == 6


def test_guia_recargada_en_caliente_y_error_con_linea(env):
    make, writer, folder, _ = env
    c = make()
    writer.new_character()
    writer.level_up(15)
    writer.enter("G2_3", "The Halani Gates", 20)
    c.tick()
    assert "▼ UNDERLEVEL −2" in texts(c)[0] and c.level_error is None

    guide = folder / "guia_nivel.yaml"
    original = guide.read_text(encoding="utf-8")
    guide.write_text(original.replace("        zona: \"The Halani Gates\"\n        nivel: 17", "        zona: \"The Halani Gates\"\n        nivel: 15"), encoding="utf-8")
    c.tick()
    assert "● NORMAL" in texts(c)[0] and "guía 15→18" in texts(c)[0]

    guide.write_text("actos:\n  - nombre: A\n    zonas:\n      - nivel: 3\n", encoding="utf-8")
    c.tick()
    assert c.level_error.startswith("guia_nivel.yaml, línea 4:") and "sigo con la última guía válida" in c.level_error
    assert "✖ guia_nivel.yaml, línea 4:" in texts(c)[1] and "● NORMAL" in texts(c)[0]
    guide.write_text(original, encoding="utf-8")
    c.tick()
    assert c.level_error is None and "▼ UNDERLEVEL −2" in texts(c)[0]


def test_sin_guia_funciona_con_el_margen_de_exp(env):
    make, writer, folder, _ = env
    (folder / "guia_nivel.yaml").unlink()
    c = make()
    writer.new_character()
    writer.level_up(15)
    writer.enter("G2_3", "The Halani Gates", 20)
    c.tick()
    assert c.level_guide is None and "no existe el archivo" in c.level_error
    header, footer = texts(c)
    assert "▼ UNDERLEVEL −1" in header and "mín 16 · zona 20" in header and "no existe el archivo" in footer


def test_visibilidad_y_posicion_pegada_a_la_ventana_de_ruta(env):
    make, _, _, _ = env
    c = make()
    c.tick()
    main, level = c.overlay, c.level_window
    assert main.isVisible() and level.isVisible()
    assert (level.x(), level.y()) == (main.x(), main.y() + main.height() + DOCK_GAP)
    assert level.width() == main.width()

    c.run_action("mostrar_ocultar_nivel")
    assert main.isVisible() and not level.isVisible()
    c.run_action("mostrar_ocultar_nivel")
    assert level.isVisible()
    c.run_action("mostrar_ocultar")
    assert not main.isVisible() and not level.isVisible()
    c.run_action("mostrar_ocultar")

    c.run_action("modo_edicion")
    assert level.edit_mode
    QTest.mousePress(main, Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
    QTest.mouseMove(main, QPoint(90, 70))
    QTest.mouseRelease(main, Qt.MouseButton.LeftButton, pos=main.mapFromGlobal(main.pos() + QPoint(20, 10)))
    assert main.pos() != QPoint(100, 100)
    assert (level.x(), level.y()) == (main.x(), main.y() + main.height() + DOCK_GAP)   # la sigue al arrastrar
    start = level.pos()
    QTest.mousePress(level, Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
    QTest.mouseMove(level, QPoint(90, 70))
    QTest.mouseRelease(level, Qt.MouseButton.LeftButton, pos=QPoint(90, 70))
    assert level.pos() == start                                # la de nivel no se arrastra
    c.run_action("modo_edicion")
    assert not level.edit_mode


def test_ventana_de_nivel_desactivada_en_config(env):
    make, writer, folder, _ = env
    (folder / "config.yaml").write_text(CONFIG + "nivel:\n  mostrar: false\n", encoding="utf-8")
    c = make()
    writer.new_character()
    writer.level_up(3)
    c.tick()
    assert c.overlay.isVisible() and not c.level_window.isVisible()
    c.run_action("mostrar_ocultar_nivel")
    assert not c.level_window.isVisible()
    assert c.characters.character.level == 3                   # el nivel se sigue igualmente


def test_estado_under_y_normal_en_la_vista(env):
    make, writer, _, _ = env
    c = make()
    writer.new_character()
    writer.level_up(20)
    writer.enter("G2_4_3", "Buried Shrines", 25)
    c.tick()
    from poe_overlay.leveling import build_level_view
    view = build_level_view(c.characters.character, c.tracker.zone, c.level_guide)
    assert (view.status, view.entry_level, view.exp) == (UNDER, 21, "buena")
    writer.level_up(21)
    c.tick()
    view = build_level_view(c.characters.character, c.tracker.zone, c.level_guide)
    assert view.status == NORMAL
