"""Ventana del overlay: siempre encima, sin bordes, translúcida y que deja
pasar los clics. Solo pinta; las decisiones están en ``tracker`` y ``app``."""

from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QLabel, QVBoxLayout, QWidget

from . import winutil
from .config import Config
from .tracker import View

C_ZONE = "#f0d9a0"
C_DIM = "#aeb7c2"
C_TEXT = "#dbe2ea"
C_OBJECTIVE = "#ffffff"
C_WARNING = "#ffa657"
C_ERROR = "#ff7b72"
C_STATUS = "#f2cc60"
C_EDIT = "#79c0ff"


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _span(text: str, color: str, size: int, bold: bool = False) -> str:
    weight = "font-weight:600;" if bold else ""
    return f'<span style="color:{color}; font-size:{size}pt; {weight}">{text}</span>'


def _para(content: str, top: int = 0, left: int = 0) -> str:
    return (
        f'<p style="margin-top:{top}px; margin-bottom:0px; margin-left:{left}px; '
        f'margin-right:0px;">{content}</p>'
    )


def render_html(
    view: View,
    config: Config,
    *,
    error: str | None = None,
    status: str | None = None,
    edit_mode: bool = False,
) -> str:
    """Convierte la vista en el HTML sencillo que pinta la etiqueta de Qt."""
    base = config.window.font_size
    small = max(6, base - 2)
    parts: list[str] = []

    if edit_mode:
        hotkey = config.hotkeys.get("modo_edicion") or "el icono de la bandeja"
        parts.append(_para(_span(
            f"MODO EDICIÓN · arrastra para mover · {_esc(hotkey)} para terminar", C_EDIT, small, bold=True,
        )))

    # Zona actual
    if view.zone_name or view.zone_id:
        line = _span(_esc(view.zone_name or view.zone_id), C_ZONE, base + 1, bold=True)
        details = []
        if view.zone_level is not None:
            details.append(f"nv {view.zone_level}")
        if config.window.show_zone_id and view.zone_id and view.zone_name:
            details.append(_esc(view.zone_id))
        if details:
            line += "&nbsp;&nbsp;" + _span(" · ".join(details), C_DIM, small)
    else:
        line = _span("Esperando un cambio de zona…", C_DIM, base)
    parts.append(_para(line, top=4 if edit_mode else 0))

    # Paso actual
    if view.step_number:
        head = f"Paso {view.step_number}/{view.step_total}"
        if view.step_zone and not view.in_step_zone:
            head += f" · zona del paso: {_esc(view.step_zone)}"
        parts.append(_para(_span(head, C_DIM, small), top=2))
        parts.append(_para(_span("➤ " + _esc(view.objective or ""), C_OBJECTIVE, base + 2, bold=True), top=2))

    # Notas activas (del paso y de la zona)
    for note in view.notes:
        tag = _span(f"[{_esc(note.tag)}]", config.tag_color(note.tag), small, bold=True)
        parts.append(_para(f"{tag} {_span(_esc(note.text), C_TEXT, base)}", top=3, left=14))

    # Vista previa del siguiente paso
    if view.step_number:
        if view.next_zone:
            following = (
                _span("Siguiente: ", C_DIM, small)
                + _span(_esc(view.next_zone), C_TEXT, small, bold=True)
                + _span(" — " + _esc(view.next_objective or ""), C_DIM, small)
            )
        else:
            following = _span("Último paso de la ruta", C_DIM, small)
        parts.append(_para(following, top=6))

    if view.warning:
        parts.append(_para(_span("⚠ " + _esc(view.warning), C_WARNING, small), top=6))
    if error:
        parts.append(_para(_span("✖ " + _esc(error), C_ERROR, small), top=6))
    if status:
        parts.append(_para(_span(_esc(status), C_STATUS, small), top=6))
    return "".join(parts)


def add_shadow(widget: QWidget) -> None:
    """Sombra para que el contenido se lea con el fondo muy transparente."""
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(6)
    shadow.setOffset(1, 1)
    shadow.setColor(QColor(0, 0, 0, 230))
    widget.setGraphicsEffect(shadow)


def make_label(parent: QWidget, config: Config) -> QLabel:
    """Etiqueta de texto enriquecido con el aspecto común de las ventanas."""
    label = QLabel(parent)
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    label.setFont(QFont(config.window.font_family, config.window.font_size))
    label.setStyleSheet(f"color: {C_TEXT}; background: transparent;")
    add_shadow(label)
    return label


class PanelWindow(QWidget):
    """Lo común a las ventanas del overlay: siempre encima, sin bordes,
    translúcidas, nunca toman el foco y dejan pasar los clics."""

    #: En modo edición se puede agarrar y arrastrar con el ratón.
    grabbable = True

    def __init__(self, config: Config, title: str) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self._config = config
        self._edit = False

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWindowTitle(title)
        self.setFixedWidth(config.window.width)
        self.setWindowOpacity(config.window.opacity)

    def _fit(self) -> None:
        height = self.layout().totalHeightForWidth(self.width())
        self.setFixedHeight(max(height, 20))

    # ------------------------------------------------------------ visibilidad

    def show_overlay(self) -> None:
        if not self.isVisible():
            self.show()
        self.apply_native_styles()

    def hide_overlay(self) -> None:
        if self.isVisible():
            self.hide()

    def apply_native_styles(self) -> None:
        """Deja pasar los clics (salvo si se está moviendo en modo edición),
        nunca toma el foco y se mantiene encima."""
        hwnd = int(self.winId())
        winutil.set_click_through(hwnd, not (self._edit and self.grabbable))
        winutil.keep_on_top(hwnd)

    # ----------------------------------------------------------- modo edición

    @property
    def edit_mode(self) -> bool:
        return self._edit

    def set_edit_mode(self, enabled: bool) -> None:
        self._edit = enabled
        if self.grabbable:
            self.setCursor(Qt.CursorShape.SizeAllCursor if enabled else Qt.CursorShape.ArrowCursor)
        if self.isVisible():
            self.apply_native_styles()
        self.update()

    # ----------------------------------------------------------------- fondo

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        alpha = self._config.window.background_opacity
        if self._edit:
            # Los píxeles totalmente transparentes dejan pasar el ratón: en modo
            # edición el panel tiene que poder agarrarse por cualquier punto.
            alpha = max(alpha, 0.6)
        background = QColor(13, 17, 23)
        background.setAlphaF(alpha)
        painter.setBrush(background)
        if self._edit:
            pen = QPen(QColor(C_EDIT))
            pen.setWidth(2)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)


class OverlayWindow(PanelWindow):
    #: Nueva posición (x, y) al soltar la ventana tras arrastrarla.
    moved = Signal(int, int)
    #: La ventana se ha movido o ha cambiado de tamaño (para recolocar la de nivel).
    geometry_changed = Signal()

    def __init__(self, config: Config) -> None:
        super().__init__(config, "PoE2 Overlay")
        self._drag_offset = None

        self._label = make_label(self, config)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 10)
        layout.addWidget(self._label)

        self.move(config.window.x, config.window.y)

    # ------------------------------------------------------------- contenido

    def set_html(self, content: str) -> None:
        if content != self._label.text():
            self._label.setText(content)
        self._fit()

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        self.geometry_changed.emit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.geometry_changed.emit()

    # ----------------------------------------------------------- modo edición

    def set_edit_mode(self, enabled: bool) -> None:
        self._drag_offset = None
        super().set_edit_mode(enabled)

    def mousePressEvent(self, event) -> None:
        if self._edit and event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_offset is not None:
            self._drag_offset = None
            self.moved.emit(self.x(), self.y())
            event.accept()
