"""Tests de lo que pinta la ventana (sin abrir ninguna ventana real)."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from poe_overlay.config import parse_config  # noqa: E402
from poe_overlay.log_parser import ZoneEvent  # noqa: E402
from poe_overlay.overlay import OverlayWindow, render_html  # noqa: E402
from poe_overlay.route import parse_route  # noqa: E402
from poe_overlay.tracker import RouteTracker, View  # noqa: E402

CONFIG = "client_txt: 'C:\\x\\Client.txt'\nruta: r.yaml\n"
ROUTE = """
pasos:
  - zona: "Clearfell"
    objetivo: "Objetivo <uno> & más"
    notas:
      - boss: "El boss X da una support gem"
      - gema: "Nota de gema"
  - zona: "The Grelwood"
    objetivo: "Objetivo dos"
"""


def config(extra=""):
    return parse_config(CONFIG + extra, Path("C:/overlay/config.yaml"))


def tracker_in(area_id, name):
    tracker = RouteTracker(parse_route(ROUTE))
    tracker.on_zone(ZoneEvent(area_id=area_id, level=2, name=name))
    return tracker


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_muestra_zona_objetivo_notas_y_siguiente():
    cfg = config()
    content = render_html(tracker_in("G1_2", "Clearfell").view(cfg.tag_enabled), cfg)
    assert "Clearfell" in content and "nv 2" in content
    assert "Paso 1/2" in content and "zona del paso" not in content
    assert "Objetivo &lt;uno&gt; &amp; más" in content          # el texto se escapa
    assert "[boss]" in content and "El boss X da una support gem" in content
    assert "Siguiente: " in content and "The Grelwood" in content and "Objetivo dos" in content
    assert "G1_2" not in content                                 # id oculto por defecto


def test_id_interno_opcional():
    cfg = config("ventana:\n  mostrar_id_zona: true\n")
    assert "G1_2" in render_html(tracker_in("G1_2", "Clearfell").view(), cfg)


def test_etiqueta_desactivada_no_se_pinta():
    cfg = config("etiquetas:\n  gema: false\n")
    content = render_html(tracker_in("G1_2", "Clearfell").view(cfg.tag_enabled), cfg)
    assert "[boss]" in content and "[gema]" not in content and "Nota de gema" not in content


def test_fuera_de_ruta_ciudad_error_y_estado():
    cfg = config()
    tracker = tracker_in("G1_9", "Tomb of the Consort")
    content = render_html(tracker.view(), cfg, error="ruta.yaml, línea 3: falta algo", status="Sin Client.txt")
    assert "⚠ Fuera de ruta: «Tomb of the Consort»" in content
    assert "zona del paso: Clearfell" in content
    assert "✖ ruta.yaml, línea 3: falta algo" in content and "Sin Client.txt" in content


def test_sin_zona_ni_ruta_y_ultimo_paso():
    cfg = config()
    assert "Esperando un cambio de zona" in render_html(View(), cfg)
    tracker = tracker_in("G1_2", "Clearfell")
    tracker.next_step()
    assert "Último paso de la ruta" in render_html(tracker.view(), cfg)


def test_modo_edicion_indica_el_hotkey():
    cfg = config()
    assert "MODO EDICIÓN" in render_html(View(), cfg, edit_mode=True)
    assert "ctrl+alt+m" in render_html(View(), cfg, edit_mode=True)


def test_la_ventana_ajusta_el_alto_al_contenido(app):
    cfg = config("ventana:\n  ancho: 420\n  x: 11\n  y: 22\n")
    window = OverlayWindow(cfg)
    window.set_html(render_html(View(), cfg))
    short = window.height()
    window.set_html(render_html(tracker_in("G1_2", "Clearfell").view(), cfg))
    tall = window.height()
    assert window.width() == 420 and (window.x(), window.y()) == (11, 22)
    assert tall > short > 20
    window.set_html(render_html(View(), cfg))
    assert window.height() == short
    image = window.grab().toImage()
    assert image.width() >= 420 and image.height() >= short


def test_la_ventana_no_acepta_foco(app):
    from PySide6.QtCore import Qt

    window = OverlayWindow(config())
    flags = window.windowFlags()
    for flag in (Qt.WindowType.FramelessWindowHint, Qt.WindowType.WindowStaysOnTopHint,
                 Qt.WindowType.WindowDoesNotAcceptFocus):
        assert flags & flag
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert window.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
