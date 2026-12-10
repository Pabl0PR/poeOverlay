"""Tests del coordinador: visibilidad según la ventana activa, hotkeys solo
con el juego delante, arrastre en modo edición y recarga de la ruta."""

import os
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

ROUTE = """pasos:
  - zona: "Clearfell"
    objetivo: "uno"
  - zona: "The Grelwood"
    objetivo: "dos"
  - zona: "The Red Vale"
    objetivo: "tres"
"""
CONFIG = """client_txt: Client.txt
ruta: ruta.yaml
ventana:
  x: 100
  y: 100          # comentario que debe sobrevivir
hotkeys:
  paso_siguiente: ""
  paso_anterior: ""
  mostrar_ocultar: ""
  reiniciar_ruta: ""
  recargar_ruta: ""
  modo_edicion: ""
"""


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def env(tmp_path, qapp, monkeypatch):
    (tmp_path / "config.yaml").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "ruta.yaml").write_text(ROUTE, encoding="utf-8")
    writer = simulador.LogWriter(tmp_path / "Client.txt")
    title = {"value": "Otra ventana"}
    monkeypatch.setattr(app_module.winutil, "foreground_window_title", lambda: title["value"])
    monkeypatch.setattr(app_module, "_log", lambda message: None)
    controllers = []

    def make(**kwargs):
        controller = app_module.Controller(qapp, load_config(tmp_path / "config.yaml"), **kwargs)
        controllers.append(controller)
        return controller

    yield make, writer, title, tmp_path
    for controller in controllers:
        controller.shutdown()
        controller.overlay.close()


def test_visible_y_con_hotkeys_solo_con_el_juego_en_primer_plano(env):
    make, _, title, _ = env
    c = make()
    c.tick()
    assert not c.overlay.isVisible() and not c.hotkeys.active
    title["value"] = "Path of Exile 2"
    c.tick()
    assert c.overlay.isVisible() and c.hotkeys.active
    title["value"] = "Path of Exile 2 - Wiki - Navegador"     # no basta con que empiece igual
    c.tick()
    assert not c.overlay.isVisible() and not c.hotkeys.active
    title["value"] = "  path of exile 2 "
    c.tick()
    assert c.overlay.isVisible()


def test_ocultar_manual_y_modo_edicion(env):
    make, _, title, _ = env
    title["value"] = "Path of Exile 2"
    c = make()
    c.tick()
    c.run_action("mostrar_ocultar")
    assert not c.overlay.isVisible() and c.hotkeys.active      # oculto, pero los hotkeys siguen
    c.run_action("modo_edicion")
    assert c.overlay.isVisible() and c.overlay.edit_mode        # editar lo muestra siempre
    title["value"] = "Otra ventana"
    c.tick()
    assert c.overlay.isVisible() and c.hotkeys.active           # y no desaparece al perder el foco
    c.run_action("modo_edicion")
    assert not c.overlay.isVisible() and not c.hotkeys.active


def test_siempre_visible(env):
    make, _, _, _ = env
    c = make(always_visible=True)
    c.tick()
    assert c.overlay.isVisible() and c.hotkeys.active


def test_arrastrar_en_modo_edicion_mueve_y_guarda_en_config(env):
    make, _, _, folder = env
    c = make(always_visible=True)
    c.tick()
    start = c.overlay.pos()
    # fuera del modo edición el ratón no hace nada
    QTest.mousePress(c.overlay, Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
    QTest.mouseMove(c.overlay, QPoint(80, 50))
    QTest.mouseRelease(c.overlay, Qt.MouseButton.LeftButton, pos=QPoint(80, 50))
    assert c.overlay.pos() == start

    c.run_action("modo_edicion")
    moved = []
    c.overlay.moved.connect(lambda x, y: moved.append((x, y)))
    QTest.mousePress(c.overlay, Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
    QTest.mouseMove(c.overlay, QPoint(80, 50))
    QTest.mouseRelease(c.overlay, Qt.MouseButton.LeftButton, pos=c.overlay.mapFromGlobal(c.overlay.pos() + QPoint(20, 10)))
    assert moved and c.overlay.pos() != start
    x, y = moved[-1]
    assert (c.overlay.x(), c.overlay.y()) == (x, y)
    saved = load_config(folder / "config.yaml")
    assert (saved.window.x, saved.window.y) == (x, y)
    assert "# comentario que debe sobrevivir" in (folder / "config.yaml").read_text(encoding="utf-8")


def test_recarga_al_guardar_y_error_con_linea_sin_perder_la_ruta(env):
    make, writer, _, folder = env
    c = make(always_visible=True)
    c.tick()
    writer.enter("G1_2", "Clearfell", 2)
    writer.enter("G1_4", "The Grelwood", 4)
    c.tick()
    assert c.tracker.index == 1

    route = folder / "ruta.yaml"
    route.write_text(ROUTE.replace('    objetivo: "dos"\n', ""), encoding="utf-8")
    c.tick()
    assert c.route_error.startswith("ruta.yaml, línea 4: al paso 2 le falta «objetivo»")
    assert "sigo con la última ruta válida" in c.route_error
    assert len(c.tracker.steps) == 3 and c.tracker.index == 1

    route.write_text(ROUTE + '  - zona: "X"\n    objetivo: "cuatro"\n', encoding="utf-8")
    c.tick()
    assert c.route_error is None and len(c.tracker.steps) == 4 and c.tracker.index == 1


def test_ruta_rota_al_arrancar_no_pierde_el_paso_guardado(env):
    make, writer, _, folder = env
    c = make(always_visible=True)
    c.tick()
    writer.enter("G1_2", "Clearfell", 2)
    writer.enter("G1_4", "The Grelwood", 4)
    writer.enter("G1_5", "The Red Vale", 5)
    c.tick()
    assert c.tracker.index == 2
    c.shutdown()

    route = folder / "ruta.yaml"
    route.write_text("pasos:\n\t- roto\n", encoding="utf-8")
    c2 = make(always_visible=True)
    c2.tick()
    assert c2.route_error and c2.tracker.route is None
    writer.enter("G1_town", "Clearfell Encampment", 15)       # guarda estado con la ruta rota
    c2.tick()
    route.write_text(ROUTE, encoding="utf-8")
    c2.tick()
    assert c2.route_error is None and c2.tracker.index == 2


def test_al_arrancar_muestra_la_ultima_zona_del_log_sin_mover_la_ruta(env):
    make, writer, _, _ = env
    writer.enter("G1_2", "Clearfell", 2)
    writer.enter("G1_4", "The Grelwood", 4)     # historial: sería el paso 2 si se procesara
    c = make(always_visible=True)
    c.tick()
    assert c.tracker.zone.name == "The Grelwood"
    assert c.tracker.index == 0


def test_otra_ruta_distinta_empieza_en_el_paso_1(env):
    make, writer, _, folder = env
    c = make(always_visible=True)
    c.run_action("paso_siguiente")
    c.shutdown()
    (folder / "otra.yaml").write_text(ROUTE, encoding="utf-8")
    (folder / "config.yaml").write_text(CONFIG.replace("ruta: ruta.yaml", "ruta: otra.yaml"), encoding="utf-8")
    c2 = make(always_visible=True)
    assert c2.tracker.index == 0
