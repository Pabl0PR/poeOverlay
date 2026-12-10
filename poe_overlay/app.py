"""Arranque del overlay y coordinación entre log, ruta, hotkeys y ventana."""

from __future__ import annotations

import argparse
import os
import signal
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import winutil
from .config import Config, base_dir, load_config, save_window_position
from .hotkeys import WM_HOTKEY, HotkeyManager
from .level_window import LevelWindow
from .leveling import (
    START_AREA, CharacterTracker, LevelGuide, build_level_view, catch_up,
    find_last_character_event, load_level_guide,
)
from .log_parser import LevelEvent, ZoneEvent, ZoneParser, parse_level_up, parse_lines
from .log_tailer import LogTailer, read_tail_lines
from .overlay import OverlayWindow, render_html
from .route import load_route
from .state import State, load_state, save_state
from .tracker import RouteTracker
from .yaml_lines import YamlFileError

POLL_MS = 250
#: Si tras "Generating level" el nombre no llega en este tiempo, se sigue solo con el id.
NAME_TIMEOUT_S = 3.0

ACTION_LABELS = {
    "mostrar_ocultar": "Mostrar / ocultar",
    "modo_edicion": "Modo edición (mover)",
    "recargar_ruta": "Recargar ruta",
    "paso_anterior": "Paso anterior",
    "paso_siguiente": "Paso siguiente",
    "reiniciar_ruta": "Reiniciar ruta",
    "mostrar_ocultar_nivel": "Ventana de nivel: mostrar / ocultar",
    "nivel_mas": "Nivel del personaje +1",
    "nivel_menos": "Nivel del personaje −1",
}


def _log(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _stamp(path: Path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size


def _same_path(a: str | os.PathLike, b: str | os.PathLike) -> bool:
    if not a or not b:
        return False
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


class _HotkeyFilter(QAbstractNativeEventFilter):
    """Recoge los avisos WM_HOTKEY que Windows deja en la cola del hilo."""

    def __init__(self, callback) -> None:
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                self._callback(int(msg.wParam))
                return True, 0
        return False, 0


def _make_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(13, 17, 23))
    painter.setPen(QColor("#f0d9a0"))
    painter.drawRoundedRect(3, 3, 58, 58, 12, 12)
    font = QFont("Segoe UI", 22)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "P2")
    painter.end()
    return QIcon(pixmap)


class Controller(QObject):
    def __init__(self, app: QApplication, config: Config, *, always_visible: bool = False,
                 log_titles: bool = False) -> None:
        super().__init__()
        self.app = app
        self.config = config
        self.always_visible = always_visible or not config.window.only_when_game_active
        self.log_titles = log_titles
        self._last_title: str | None = None
        self.user_visible = True
        self.level_visible = True
        self.level_guide: LevelGuide | None = None
        self.level_error: str | None = None
        self._guide_stamp = None
        self.route_error: str | None = None
        self.hotkey_notice: str | None = None
        self.position_notice: str | None = None
        self._dirty = True
        self._pending_obj: ZoneEvent | None = None
        self._pending_since = 0.0
        self._route_stamp = None

        state = load_state(config.state_path)
        #: Paso guardado, pendiente de aplicar hasta que la ruta cargue bien.
        self._saved_index: int | None = (
            state.step_index if _same_path(state.route_path, config.route_path) else 0
        )
        self.tracker = RouteTracker(
            None, config.neutral_zones, zone=state.zone, known_names=state.known_names
        )
        self.load_route()
        self.characters = CharacterTracker(state.character)
        self.load_level_guide()

        self.parser = ZoneParser()
        self._show_last_zone_from_log()
        self.tailer = LogTailer(config.client_txt)
        self.tailer.poll()  # fija el punto de partida: el final del archivo
        # Lo que el log diga del personaje desde la última vez que se guardó el progreso.
        if config.level.enabled and catch_up(self.characters, find_last_character_event(config.client_txt)):
            self._log_character("Personaje según el log")

        self.overlay = OverlayWindow(config)
        self.overlay.moved.connect(self._on_moved)
        self.level_window = LevelWindow(config)
        self.overlay.geometry_changed.connect(self._dock_level_window)

        self.hotkeys = HotkeyManager(config.hotkey_combos)
        self._filter = _HotkeyFilter(self._on_hotkey)
        app.installNativeEventFilter(self._filter)

        self.tray: QSystemTrayIcon | None = None
        self._build_tray()

        self.timer = QTimer(self)
        self.timer.setInterval(POLL_MS)
        self.timer.timeout.connect(self.tick)
        app.aboutToQuit.connect(self.shutdown)

    # ---------------------------------------------------------------- inicio

    def start(self) -> None:
        _log(f"Client.txt: {self.config.client_txt}")
        if self.tailer.missing:
            _log("  (todavía no existe; se empezará a leer cuando aparezca)")
        _log(f"Ruta: {self.config.route_path}")
        if not self.always_visible:
            _log(f"El overlay solo se ve con «{self.config.game_window_title}» en primer plano. "
                 f"Para salir: Ctrl+C aquí o el icono P2 junto al reloj.")
        self.tick()
        self.timer.start()

    def shutdown(self) -> None:
        self.timer.stop()
        self.hotkeys.unregister_all()
        self._save_state()
        self.level_window.hide_overlay()
        if self.tray is not None:
            self.tray.hide()

    def _show_last_zone_from_log(self) -> None:
        """Al arrancar: mira el final del log solo para saber en qué zona
        estabas y mostrarla. No cuenta como cambio de zona."""
        events = parse_lines(read_tail_lines(self.config.client_txt))
        if events:
            self.tracker.show_zone(events[-1])

    # ------------------------------------------------------------------ ruta

    def load_route(self) -> bool:
        path = self.config.route_path
        self._route_stamp = _stamp(path)
        self._dirty = True
        try:
            route = load_route(path)
        except YamlFileError as exc:
            self.route_error = exc.short()
            if self.tracker.route is not None:
                self.route_error += " · sigo con la última ruta válida"
            _log("ERROR en la ruta:\n" + exc.describe())
            return False
        self.route_error = None
        self.tracker.set_route(route, self._saved_index)
        self._saved_index = None
        _log(f"Ruta cargada: {len(route.steps)} pasos" + (f" («{route.name}»)" if route.name else ""))
        for warning in route.warnings:
            _log("Aviso: " + warning)
        return True

    def load_level_guide(self) -> bool:
        """Carga la guía de nivel. Si tiene un error se sigue con la última
        válida (o sin guía: la ventana de nivel se apaña con el margen de exp)."""
        path = self.config.level.guide_path
        self._guide_stamp = _stamp(path)
        self._dirty = True
        if not self.config.level.enabled:
            return False
        try:
            guide = load_level_guide(path)
        except YamlFileError as exc:
            self.level_error = exc.short()
            if self.level_guide is not None:
                self.level_error += " · sigo con la última guía válida"
            _log("ERROR en la guía de nivel:\n" + exc.describe())
            return False
        self.level_error = None
        self.level_guide = guide
        zones = sum(len(act.zones) for act in guide.acts)
        _log(f"Guía de nivel cargada: {zones} zonas, {len(guide.weapons)} tipos de arma"
             + (f" («{guide.name}»)" if guide.name else ""))
        return True

    # ------------------------------------------------------------------- log

    def tick(self) -> None:
        now = time.monotonic()
        was_missing = self.tailer.missing
        for line in self.tailer.poll():
            for event in self.parser.feed(line):
                self._on_zone(event)
            level_up = parse_level_up(line)
            if level_up is not None:
                self._on_level_up(level_up)
        if self.tailer.missing != was_missing:
            self._dirty = True

        # Zona detectada cuyo nombre no termina de llegar: seguir solo con el id.
        pending = self.parser.pending
        if pending is None:
            self._pending_obj = None
        elif pending is not self._pending_obj:
            self._pending_obj = pending
            self._pending_since = now
        elif now - self._pending_since > NAME_TIMEOUT_S:
            self._pending_obj = None
            event = self.parser.flush()
            if event is not None:
                self._on_zone(event)

        if _stamp(self.config.route_path) != self._route_stamp:
            self.load_route()
            self._save_state()
        if _stamp(self.config.level.guide_path) != self._guide_stamp:
            self.load_level_guide()

        self._update_presence()
        if self._dirty:
            self._refresh()

    def _on_zone(self, event: ZoneEvent) -> None:
        outcome = self.tracker.on_zone(event)
        zone = self.tracker.zone
        step = f"paso {self.tracker.index + 1}/{len(self.tracker.steps)}" if self.tracker.steps else "sin ruta"
        _log(f"Zona: {zone.name or '?'} (id {zone.area_id}, nv {zone.level}) -> {outcome}, {step}")
        before = self.characters.character
        self.characters.on_zone(event)
        if self.characters.character is not before and event.area_id == START_AREA:
            self._log_character("Personaje nuevo")
        self._dirty = True
        self._save_state()

    def _on_level_up(self, event: LevelEvent) -> None:
        if self.characters.on_level_up(event):
            self._log_character("Sube de nivel")
            self._dirty = True
            self._save_state()

    def _log_character(self, what: str) -> None:
        c = self.characters.character
        who = f"{c.name} ({c.character_class})" if c.name else "sin nombre todavía"
        _log(f"{what}: {who}, nivel {c.level if c.level is not None else '?'}")

    # ------------------------------------------------- visibilidad y hotkeys

    def _game_is_active(self) -> bool:
        title = winutil.foreground_window_title().strip()
        if self.log_titles and title != self._last_title:
            self._last_title = title
            _log(f"Ventana activa: «{title}»")
        return title.casefold() == self.config.game_window_title.strip().casefold()

    def _update_presence(self) -> None:
        edit = self.overlay.edit_mode
        game = self._game_is_active()
        present = self.always_visible or edit or game

        # Los hotkeys solo están registrados mientras el juego tiene el foco:
        # fuera de él, esas combinaciones siguen siendo de los demás programas.
        if present and not self.hotkeys.active:
            failed = self.hotkeys.register_all()
            notice = None
            if failed:
                combos = ", ".join(f"{a} ({self.config.hotkeys[a]})" for a in failed)
                notice = f"Hotkeys no disponibles (¿los usa otro programa?): {combos}"
                _log(notice)
            if notice != self.hotkey_notice:
                self.hotkey_notice = notice
                self._dirty = True
        elif not present and self.hotkeys.active:
            self.hotkeys.unregister_all()

        show = present and (self.user_visible or edit)
        if show and not self.overlay.isVisible():
            self._refresh()
            self.overlay.show_overlay()
        elif not show and self.overlay.isVisible():
            self.overlay.hide_overlay()

        show_level = show and self.config.level.enabled and self.level_visible
        if show_level and not self.level_window.isVisible():
            self._refresh()
            self.level_window.show_overlay()
        elif not show_level and self.level_window.isVisible():
            self.level_window.hide_overlay()

    def _dock_level_window(self) -> None:
        self.level_window.dock_below(self.overlay)

    def _on_hotkey(self, hotkey_id: int) -> None:
        action = self.hotkeys.action_for(hotkey_id)
        if action:
            QTimer.singleShot(0, lambda: self.run_action(action))

    def run_action(self, action: str) -> None:
        if action == "paso_siguiente":
            self.tracker.next_step()
        elif action == "paso_anterior":
            self.tracker.prev_step()
        elif action == "reiniciar_ruta":
            self.tracker.reset()
        elif action == "recargar_ruta":
            self.load_route()
        elif action == "mostrar_ocultar":
            self.user_visible = not self.user_visible
        elif action == "modo_edicion":
            self.overlay.set_edit_mode(not self.overlay.edit_mode)
            self.level_window.set_edit_mode(self.overlay.edit_mode)
        elif action == "mostrar_ocultar_nivel":
            self.level_visible = not self.level_visible
        elif action in ("nivel_mas", "nivel_menos"):
            self.characters.adjust(1 if action == "nivel_mas" else -1)
            self._log_character("Nivel ajustado a mano")
        else:
            return
        _log(f"Acción: {action} -> paso {self.tracker.index + 1}/{len(self.tracker.steps)}")
        self._save_state()
        self._dirty = True
        self._update_presence()
        self._refresh()

    def _on_moved(self, x: int, y: int) -> None:
        self.config.window.x, self.config.window.y = x, y
        if save_window_position(self.config.path, x, y):
            notice = None
        else:
            notice = (
                f"No he podido guardar la posición en {self.config.path.name}: "
                f"pon x: {x} e y: {y} dentro de «ventana:»"
            )
            _log(notice)
        if notice != self.position_notice:
            self.position_notice = notice
            self._dirty = True
            self._refresh()

    # ----------------------------------------------------------------- vista

    def _refresh(self) -> None:
        view = self.tracker.view(self.config.tag_enabled)
        status = []
        if self.tailer.missing:
            status.append(f"No encuentro Client.txt en {self.config.client_txt}")
        if self.hotkey_notice:
            status.append(self.hotkey_notice)
        if self.position_notice:
            status.append(self.position_notice)
        content = render_html(
            view,
            self.config,
            error=self.route_error,
            status=" · ".join(status) or None,
            edit_mode=self.overlay.edit_mode,
        )
        self.overlay.set_html(content)
        if self.config.level.enabled:
            zone = self.tracker.zone
            level_view = build_level_view(
                self.characters.character,
                zone,
                self.level_guide,
                weapon=self.config.level.weapon,
                neutral=bool(zone and self.tracker.is_neutral(zone.area_id)),
            )
            self.level_window.set_view(level_view, error=self.level_error)
            self._dock_level_window()
        self._dirty = False

    def _save_state(self) -> None:
        if self.tracker.route is not None:
            index = self.tracker.index
        else:  # la ruta aún no ha cargado: no pisar el paso guardado
            index = self._saved_index or 0
        state = State(
            route_path=str(self.config.route_path),
            step_index=index,
            zone=self.tracker.zone,
            known_names=self.tracker.known_names,
            character=self.characters.character,
        )
        try:
            save_state(self.config.state_path, state)
        except OSError as exc:
            _log(f"No se pudo guardar el progreso: {exc}")

    # --------------------------------------------------------------- bandeja

    def _build_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        menu = QMenu()
        for action, label in ACTION_LABELS.items():
            combo = self.config.hotkeys.get(action)
            entry = menu.addAction(f"{label}\t{combo}" if combo else label)
            entry.triggered.connect(lambda _checked=False, a=action: self.run_action(a))
        menu.addSeparator()
        menu.addAction("Salir").triggered.connect(self.app.quit)
        self._menu = menu  # mantener la referencia viva
        self.tray = QSystemTrayIcon(_make_icon(), self)
        self.tray.setToolTip("PoE2 Overlay")
        self.tray.setContextMenu(menu)
        self.tray.show()


def _fatal(message: str) -> None:
    print(message, file=sys.stderr, flush=True)
    QMessageBox.critical(None, "PoE2 Overlay", message)


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="poe_overlay",
        description="Overlay personal de leveling para Path of Exile 2 (solo lee Client.txt).",
    )
    parser.add_argument("--config", help="ruta de config.yaml (por defecto, el de la carpeta del programa)")
    parser.add_argument("--client-txt", help="usar este Client.txt en lugar del de la configuración (p. ej. el del simulador)")
    parser.add_argument("--ruta", help="usar este archivo de ruta en lugar del de la configuración")
    parser.add_argument("--siempre-visible", action="store_true",
                        help="mostrar el overlay aunque PoE2 no sea la ventana activa (para pruebas)")
    parser.add_argument("--ver-ventanas", action="store_true",
                        help="escribir en la consola el título de la ventana activa cada vez que cambia "
                             "(para averiguar el título exacto de la ventana del juego)")
    parser.add_argument("--salir-tras", type=float, help=argparse.SUPPRESS)  # solo para pruebas automáticas
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _parse_args(argv)
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl+C en la consola cierra el overlay
    for stream in (sys.stdout, sys.stderr):
        # Un nombre de zona con caracteres que la consola no sabe pintar no debe tumbar el overlay.
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("PoE2 Overlay")
    app.setQuitOnLastWindowClosed(False)

    config_path = Path(args.config) if args.config else base_dir() / "config.yaml"
    try:
        config = load_config(config_path)
    except YamlFileError as exc:
        _fatal("No puedo cargar la configuración:\n\n" + exc.describe())
        return 2
    if args.client_txt:
        config.client_txt = Path(args.client_txt).resolve()
    if args.ruta:
        config.route_path = Path(args.ruta).resolve()

    if not winutil.acquire_single_instance():
        _fatal("El overlay ya está en marcha (búscalo en los iconos junto al reloj).")
        return 1

    controller = Controller(app, config, always_visible=args.siempre_visible, log_titles=args.ver_ventanas)
    controller.start()
    if args.salir_tras:
        QTimer.singleShot(int(args.salir_tras * 1000), app.quit)
    return app.exec()
