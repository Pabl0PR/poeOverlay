"""Ventana de nivel: va pegada debajo de la de ruta y dice si vas por debajo,
bien o por encima de nivel para la zona, con una barra de niveles, y avisa de
las zonas buenas de exp y de las armas nuevas del vendor.

Solo pinta: las decisiones están en ``leveling``.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .config import Config
from .leveling import NORMAL, OVER, UNDER, LevelView
from .overlay import (
    C_DIM, C_EDIT, C_ERROR, C_OBJECTIVE, C_TEXT, C_WARNING, C_ZONE,
    PanelWindow, _esc, _para, _span, add_shadow, make_label,
)

C_UNDER = "#ff7b72"
C_NORMAL = "#56d364"
C_OVER = "#79c0ff"
C_GOOD = "#f2cc60"
# Colores de la barra según la exp que se recibe a cada nivel.
C_EXP_FULL = "#3fb950"
C_EXP_HIGH = "#d4c23a"
C_EXP_MID = "#f0883e"
C_EXP_LOW = "#f85149"

#: Separación en píxeles entre la ventana de ruta y la de nivel.
DOCK_GAP = 4

_STATUS = {
    UNDER: ("▼ UNDERLEVEL", C_UNDER),
    NORMAL: ("● NORMAL", C_NORMAL),
    OVER: ("▲ OVERLEVEL", C_OVER),
}


def fmt_level(value: float) -> str:
    """17.0 -> «17»; 15.5 -> «15.5»."""
    return f"{value:g}"


def fmt_diff(value: float) -> str:
    """-2.0 -> «−2»; 1.5 -> «+1.5»."""
    return f"{value:+g}".replace("-", "−")


def exp_color(multiplier: float) -> str:
    if multiplier >= 0.999:
        return C_EXP_FULL
    if multiplier >= 0.85:
        return C_EXP_HIGH
    if multiplier >= 0.6:
        return C_EXP_MID
    return C_EXP_LOW


def render_level_header(view: LevelView, config: Config) -> str:
    """Primera línea: el veredicto y los números que lo explican."""
    base = config.window.font_size
    small = max(6, base - 2)
    character = _esc(view.character_class) + " " if view.character_class else ""
    if view.status is None:
        if view.level is None:
            line = _span("Nivel ?", C_ZONE, base + 1, bold=True)
            line += "&nbsp;&nbsp;" + _span("se sabrá en cuanto subas un nivel (o ajústalo desde el icono P2)", C_DIM, small)
        else:
            line = _span(f"Nivel {view.level}", C_ZONE, base + 1, bold=True)
            if view.character_class:
                line += "&nbsp;&nbsp;" + _span(_esc(view.character_class), C_DIM, small)
        return _para(line)

    text, color = _STATUS[view.status]
    if view.diff:
        text += " " + fmt_diff(view.diff)
    reference = "guía" if view.from_guide else "mín"
    span = fmt_level(view.entry_level)
    if view.from_guide and view.exit_level is not None and view.exit_level > view.entry_level:
        span += "→" + fmt_level(view.exit_level)
    details = f"{character}nv {view.level} · {reference} {span} · zona {view.zone_level}"
    return _para(_span(text, color, base + 2, bold=True) + "&nbsp;&nbsp;" + _span(details, C_DIM, small))


def render_level_footer(view: LevelView, config: Config, *, error: str | None = None) -> str:
    """Líneas bajo la barra: exp, zona buena o mala, armas y fin de acto."""
    base = config.window.font_size
    small = max(6, base - 2)
    parts: list[str] = []

    if view.multiplier is not None:
        if view.multiplier >= 0.999:
            line = _span("Exp completa", C_EXP_FULL, small, bold=True)
            if view.full_exp is not None:
                low, high = view.full_exp
                line += _span(f" · sin penalización de nv {low} a {high}", C_DIM, small)
        else:
            percent = round(view.multiplier * 100)
            line = _span(f"Exp en esta zona: {percent} %", exp_color(view.multiplier), small, bold=True)
            line += _span(f" (penalización −{100 - percent} %)", C_DIM, small)
        parts.append(_para(line))

    if view.exp == "buena":
        line = _span("★ Buena zona de exp", C_GOOD, base, bold=True)
        if view.zone_note:
            line += _span(" — " + _esc(view.zone_note), C_TEXT, small)
        parts.append(_para(line, top=3))
    elif view.exp == "mala":
        line = _span("✖ Poca exp aquí", C_WARNING, base, bold=True)
        if view.zone_note:
            line += _span(" — " + _esc(view.zone_note), C_TEXT, small)
        parts.append(_para(line, top=3))
    elif view.zone_note:
        parts.append(_para(_span("• " + _esc(view.zone_note), C_TEXT, small), top=3))

    if view.weapon_new is not None:
        base_item = view.weapon_new
        line = _span("⚒ Nuevas armas en el vendor: ", C_GOOD, base, bold=True)
        line += _span(_esc(base_item.name), C_OBJECTIVE, base, bold=True)
        line += _span(f" (nv {base_item.level})", C_DIM, small)
        parts.append(_para(line, top=4))
        if base_item.key or base_item.note:
            note = "Arma clave" if base_item.key else ""
            if base_item.note:
                note = f"{note}: {base_item.note}" if note else base_item.note
            parts.append(_para(_span(_esc(note), C_TEXT, small), top=1, left=14))
    if view.weapon_next is not None and view.level is not None:
        following = view.weapon_next
        missing = following.level - view.level
        line = _span("Próxima arma: ", C_DIM, small)
        line += _span(_esc(following.name), C_TEXT, small, bold=True)
        line += _span(f" a nv {following.level} ({'falta' if missing == 1 else 'faltan'} {missing})", C_DIM, small)
        if following.key:
            line += _span(" ★ clave", C_GOOD, small)
        parts.append(_para(line, top=3))
    if view.weapon_hint:
        parts.append(_para(_span("⚠ " + _esc(view.weapon_hint), C_WARNING, small), top=3))

    if view.act_name and view.act_end is not None:
        line = f"Fin del {_esc(view.act_name)}: nv {fmt_level(view.act_end)}"
        if view.act_note:
            line += " — " + _esc(view.act_note)
        parts.append(_para(_span(line, C_DIM, small), top=3))

    if error:
        parts.append(_para(_span("✖ " + _esc(error), C_ERROR, small), top=4))
    return "".join(parts)


class LevelBar(QWidget):
    """Regla de niveles: cada casilla es un nivel de personaje, coloreada según
    la exp que recibiría en la zona. Marca tu nivel y el tramo de la guía."""

    def __init__(self, parent: QWidget, config: Config) -> None:
        super().__init__(parent)
        self._view: LevelView | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        size = max(6, config.window.font_size - 3)
        self._font = QFont(config.window.font_family, size)
        self._bold = QFont(config.window.font_family, size)
        self._bold.setBold(True)
        metrics = QFontMetricsF(self._bold)
        self._text_h = math.ceil(metrics.height())
        self._cell_h = max(8, round(metrics.height() * 0.7))
        self._mark_h = max(6, round(metrics.height() * 0.55))
        self.setFixedHeight(self._text_h + 2 + self._cell_h + 3 + self._mark_h)
        add_shadow(self)

    def set_view(self, view: LevelView | None) -> None:
        self._view = view
        self.setVisible(bool(view and view.cells))
        self.update()

    def paintEvent(self, event) -> None:
        view = self._view
        if view is None or not view.cells:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cells = view.cells
        first, last = cells[0].level, cells[-1].level
        cell_w = self.width() / len(cells)
        cells_y = self._text_h + 2
        mark_y = cells_y + self._cell_h + 3

        def center_x(level: float) -> float:
            return (min(max(level, first - 0.5), last + 0.5) - first + 0.5) * cell_w

        # Casillas y números.
        for i, cell in enumerate(cells):
            mine = cell.level == view.level
            x = i * cell_w
            color = QColor(exp_color(cell.multiplier))
            color.setAlphaF(1.0 if mine else 0.5)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x + 1, cells_y, cell_w - 2, self._cell_h), 2, 2)
            if mine:
                pen = QPen(QColor(C_OBJECTIVE))
                pen.setWidthF(1.6)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(QRectF(x + 1, cells_y - 1, cell_w - 2, self._cell_h + 2), 2, 2)
            painter.setFont(self._bold if mine else self._font)
            painter.setPen(QColor(C_OBJECTIVE if mine else C_DIM))
            painter.drawText(QRectF(x, 0, cell_w, self._text_h), Qt.AlignmentFlag.AlignCenter, str(cell.level))

        # Tu nivel queda fuera de la barra: flecha en el borde con el número.
        if view.level is not None and not first <= view.level <= last:
            left = view.level < first
            label = f"◀ {view.level}" if left else f"{view.level} ▶"
            painter.setFont(self._bold)
            painter.setPen(QColor(C_OBJECTIVE))
            flags = Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignLeft if left else Qt.AlignmentFlag.AlignRight)
            painter.fillRect(QRectF(0 if left else self.width() - cell_w * 1.5, 0, cell_w * 1.5, self._text_h),
                             QColor(13, 17, 23, 200))
            painter.drawText(QRectF(0, 0, self.width(), self._text_h), flags, label)

        # Tramo de referencia: de la entrada a la salida de la zona.
        if view.entry_level is not None:
            color = QColor(C_GOOD if view.from_guide else C_DIM)
            start = center_x(view.entry_level)
            end = center_x(view.exit_level if view.exit_level is not None else view.entry_level)
            middle = mark_y + self._mark_h / 2
            pen = QPen(color)
            pen.setWidthF(2)
            painter.setPen(pen)
            painter.drawLine(QPointF(start, middle), QPointF(max(end, start), middle))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            half = self._mark_h / 2
            painter.drawPolygon(QPolygonF([
                QPointF(start, mark_y), QPointF(start + half, mark_y + self._mark_h),
                QPointF(start - half, mark_y + self._mark_h),
            ]))
        painter.end()


class LevelWindow(PanelWindow):
    """Ventana de nivel. No se arrastra: sigue a la ventana de ruta."""

    grabbable = False

    def __init__(self, config: Config) -> None:
        super().__init__(config, "PoE2 Overlay - Nivel")
        self._header = make_label(self, config)
        self._bar = LevelBar(self, config)
        self._footer = make_label(self, config)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 9)
        layout.setSpacing(4)
        layout.addWidget(self._header)
        layout.addWidget(self._bar)
        layout.addWidget(self._footer)
        self._bar.hide()
        self._footer.hide()

    def set_view(self, view: LevelView, *, error: str | None = None) -> None:
        header = render_level_header(view, self._config)
        footer = render_level_footer(view, self._config, error=error)
        if header != self._header.text():
            self._header.setText(header)
        if footer != self._footer.text():
            self._footer.setText(footer)
        self._footer.setVisible(bool(footer))
        self._bar.set_view(view)
        self.layout().activate()
        self._fit()

    def dock_below(self, other: QWidget) -> None:
        """Se coloca justo debajo de ``other`` (la ventana de ruta)."""
        x, y = other.x(), other.y() + other.height() + DOCK_GAP
        if (self.x(), self.y()) != (x, y):
            self.move(x, y)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._edit:
            painter = QPainter(self)
            painter.setPen(QColor(C_EDIT))
            font = QFont(self._config.window.font_family, max(6, self._config.window.font_size - 3))
            painter.setFont(font)
            painter.drawText(self.rect().adjusted(0, 2, -10, 0),
                             Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight, "sigue a la ventana de ruta")
