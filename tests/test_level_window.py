"""Tests de lo que pinta la ventana de nivel (sin abrir ninguna ventana real)."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from poe_overlay.config import parse_config  # noqa: E402
from poe_overlay.level_window import (  # noqa: E402
    DOCK_GAP, LevelWindow, exp_color, fmt_diff, fmt_level, render_level_footer, render_level_header,
)
from poe_overlay.leveling import Character, build_level_view, load_level_guide  # noqa: E402
from poe_overlay.overlay import OverlayWindow  # noqa: E402
from poe_overlay.tracker import Zone  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = "client_txt: 'C:\\x\\Client.txt'\nruta: r.yaml\nventana:\n  ancho: 420\n  x: 30\n  y: 40\n"
GUIDE = load_level_guide(ROOT / "guia_nivel.yaml")
HALANI = Zone("G2_3", "The Halani Gates", 20)
TOWN = Zone("G2_town", "The Ardura Caravan", 32)


def config():
    return parse_config(CONFIG, Path("C:/overlay/config.yaml"))


def view(level, zone, *, cls="Monk", seen=99, neutral=False):
    character = Character(name="Yo", character_class=cls, level=level, weapons_seen=seen)
    return build_level_view(character, zone, GUIDE, neutral=neutral)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_formato_de_niveles_y_diferencias():
    assert (fmt_level(17.0), fmt_level(15.5)) == ("17", "15.5")
    assert (fmt_diff(-2.0), fmt_diff(1.5), fmt_diff(1.0)) == ("−2", "+1.5", "+1")
    assert len({exp_color(m) for m in (1.0, 0.9, 0.7, 0.2)}) == 4


def test_cabecera_con_el_veredicto_y_sus_numeros():
    cfg = config()
    header = render_level_header(view(15, HALANI), cfg)
    assert "▼ UNDERLEVEL −2" in header and "Monk nv 15 · guía 17→18 · zona 20" in header
    assert "● NORMAL" in render_level_header(view(17, HALANI), cfg)
    header = render_level_header(view(19, HALANI), cfg)
    assert "▲ OVERLEVEL +1" in header
    header = render_level_header(view(32, Zone("G3_5", "Chimeral Wetlands", 36)), cfg)
    assert "● NORMAL" in header and "mín 32 · zona 36" in header and "guía" not in header


def test_cabecera_sin_veredicto():
    cfg = config()
    header = render_level_header(view(16, TOWN, neutral=True), cfg)
    assert "Nivel 16" in header and "Monk" in header and "LEVEL" not in header
    header = render_level_header(view(None, TOWN, cls=None, neutral=True), cfg)
    assert "Nivel ?" in header and "icono P2" in header


def test_pie_exp_zona_buena_y_fin_de_acto():
    cfg = config()
    footer = render_level_footer(view(15, HALANI), cfg)
    assert "Exp en esta zona: 72 %" in footer and "penalización −28 %" in footer
    assert "Fin del Acto 2: nv 28.5" in footer
    footer = render_level_footer(view(21, Zone("G2_4_3", "Buried Shrines", 25)), cfg)
    assert "Exp completa" in footer and "sin penalización de nv 21 a 29" in footer
    assert "★ Buena zona de exp" in footer and "Packs mágicos garantizados en los puentes" in footer
    footer = render_level_footer(view(2, Zone("G1_2", "Clearfell", 2)), cfg)
    assert "✖ Poca exp aquí" in footer and "ve directo a The Red Vale" in footer
    assert "★ Buena zona de exp" not in render_level_footer(view(17, HALANI), cfg)


def test_pie_armas_del_vendor():
    cfg = config()
    footer = render_level_footer(view(16, TOWN, seen=15, neutral=True), cfg)
    assert "⚒ Nuevas armas en el vendor" in footer and "Crackling Quarterstaff" in footer and "(nv 16)" in footer
    assert "Arma clave: arma del Acto 2" in footer
    assert "Próxima arma: " in footer and "Crescent Quarterstaff" in footer and "a nv 20 (faltan 4)" in footer
    footer = render_level_footer(view(15, HALANI, seen=15), cfg)
    assert "Nuevas armas" not in footer and "a nv 16 (falta 1)" in footer and "★ clave" in footer
    footer = render_level_footer(view(16, HALANI, cls="Witch", seen=0), cfg)
    assert "arma" not in footer.lower().replace("fin del acto", "")
    footer = render_level_footer(view(16, HALANI, cls="<Rara>"), cfg, error="guia_nivel.yaml, línea 3: mal")
    assert "No sé qué arma usa la clase «&lt;Rara&gt;»" in footer             # el texto se escapa
    assert "✖ guia_nivel.yaml, línea 3: mal" in footer


def test_la_ventana_muestra_la_barra_solo_con_veredicto(app):
    window = LevelWindow(config())
    window.set_view(view(16, TOWN, neutral=True))
    town_height = window.height()
    assert window._bar.isHidden() and town_height > 20 and window.width() == 420
    window.set_view(view(15, HALANI))
    assert not window._bar.isHidden() and window.height() > town_height
    window.show()
    image = window.grab().toImage()
    assert image.width() >= 420 and image.height() >= window.height()
    window.set_view(view(60, Zone("G1_5", "The Red Vale", 5)))                # nivel fuera de la barra
    window.grab()
    window.set_view(view(16, TOWN, neutral=True))
    assert window._bar.isHidden() and window.height() == town_height
    window.close()


def test_se_coloca_debajo_de_la_ventana_de_ruta_y_no_se_puede_agarrar(app):
    from PySide6.QtCore import Qt

    cfg = config()
    main, level = OverlayWindow(cfg), LevelWindow(cfg)
    main.set_html("<p>una línea</p>")
    level.dock_below(main)
    assert (level.x(), level.y()) == (30, 40 + main.height() + DOCK_GAP)
    main.set_html("<p>una línea</p><p>otra</p><p>y otra</p>")
    level.dock_below(main)
    assert level.y() == 40 + main.height() + DOCK_GAP
    assert not LevelWindow.grabbable and OverlayWindow.grabbable
    for flag in (Qt.WindowType.FramelessWindowHint, Qt.WindowType.WindowStaysOnTopHint,
                 Qt.WindowType.WindowDoesNotAcceptFocus):
        assert level.windowFlags() & flag
    assert level.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    level.set_edit_mode(True)
    assert level.edit_mode
    level.grab()
