"""Configuración del overlay (``config.yaml``), con errores por línea."""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import yaml_lines as yl
from .hotkeys import parse_hotkey
from .route import normalize
from .tracker import DEFAULT_NEUTRAL
from .yaml_lines import Problems, YamlFileError

#: Acciones con hotkey y su combinación por defecto.
DEFAULT_HOTKEYS = {
    "paso_siguiente": "ctrl+alt+right",
    "paso_anterior": "ctrl+alt+left",
    "mostrar_ocultar": "ctrl+alt+h",
    "reiniciar_ruta": "ctrl+alt+shift+r",
    "recargar_ruta": "ctrl+alt+l",
    "modo_edicion": "ctrl+alt+m",
    "nivel_mas": "ctrl+alt+up",
    "nivel_menos": "ctrl+alt+down",
    "mostrar_ocultar_nivel": "ctrl+alt+n",
}

DEFAULT_TAG_COLORS = {
    "boss": "#ff7b72",
    "recompensa": "#f2cc60",
    "gema": "#56d4dd",
    "aviso": "#ffa657",
    "nivel": "#bc8cff",
    "nota": "#b1bac4",
}
FALLBACK_TAG_COLOR = "#d2a8ff"

_ROOT_KEYS = (
    "client_txt", "ruta", "titulo_ventana_juego", "ventana", "hotkeys",
    "etiquetas", "colores_etiquetas", "zonas_neutrales", "nivel",
)
_WINDOW_KEYS = (
    "x", "y", "ancho", "tam_fuente", "fuente", "opacidad", "opacidad_fondo",
    "mostrar_id_zona", "solo_con_juego_activo",
)
_LEVEL_KEYS = ("mostrar", "guia", "arma")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
#: Guía de nivel que se usa si «nivel.guia» no dice otra cosa.
DEFAULT_LEVEL_GUIDE = "guia_nivel.yaml"


@dataclass
class WindowConfig:
    x: int = 40
    y: int = 300
    width: int = 460
    font_size: int = 12
    font_family: str = "Segoe UI"
    opacity: float = 1.0
    background_opacity: float = 0.7
    show_zone_id: bool = False
    only_when_game_active: bool = True


@dataclass
class LevelConfig:
    """Ventana de nivel (la que va debajo de la de ruta)."""

    enabled: bool = True
    guide_path: Path = field(default_factory=Path)
    #: «auto» (según la clase del personaje), «ninguna» o un tipo de arma de la guía.
    weapon: str = "auto"


@dataclass
class Config:
    path: Path
    client_txt: Path
    route_path: Path
    game_window_title: str = "Path of Exile 2"
    window: WindowConfig = field(default_factory=WindowConfig)
    hotkeys: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_HOTKEYS))
    hotkey_combos: dict[str, tuple[int, int]] = field(default_factory=dict)
    tags: dict[str, bool] = field(default_factory=dict)
    tag_colors: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_TAG_COLORS))
    neutral_zones: list[str] = field(default_factory=lambda: list(DEFAULT_NEUTRAL))
    level: LevelConfig = field(default_factory=LevelConfig)

    def tag_enabled(self, tag: str) -> bool:
        """Las etiquetas que no aparecen en la configuración están activas."""
        return self.tags.get(normalize(tag), True)

    def tag_color(self, tag: str) -> str:
        return self.tag_colors.get(normalize(tag), FALLBACK_TAG_COLOR)

    @property
    def state_path(self) -> Path:
        return self.path.parent / "progreso.json"


def base_dir() -> Path:
    """Carpeta donde viven config.yaml, la ruta y el progreso: junto al .exe
    si está empaquetado, o la carpeta del proyecto si se ejecuta con Python."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _expand(value: str, relative_to: Path) -> Path:
    path = Path(os.path.expandvars(os.path.expanduser(value)))
    return path if path.is_absolute() else relative_to / path


def parse_config(text: str, path: Path) -> Config:
    source = path.name
    root = yl.compose(text, source)
    problems = Problems()
    if root is None or yl.is_null(root):
        raise YamlFileError([yl.Problem(1, "el archivo está vacío: faltan «client_txt» y «ruta»")], source)
    top = yl.mapping(root, problems, "la configuración", allowed=_ROOT_KEYS)
    if top is None:
        raise YamlFileError(problems.items, source)

    folder = path.parent
    client_txt = route_path = None
    for key in ("client_txt", "ruta"):
        if key not in top:
            problems.add(root, f"falta «{key}»")
    if "client_txt" in top:
        value = yl.text(top["client_txt"][1], problems, "«client_txt»")
        client_txt = _expand(value, folder) if value else None
    if "ruta" in top:
        value = yl.text(top["ruta"][1], problems, "«ruta»")
        route_path = _expand(value, folder) if value else None

    config = Config(path=path, client_txt=client_txt or Path(), route_path=route_path or Path())

    if "titulo_ventana_juego" in top:
        value = yl.text(top["titulo_ventana_juego"][1], problems, "«titulo_ventana_juego»")
        if value:
            config.game_window_title = value

    if "ventana" in top and not yl.is_null(top["ventana"][1]):
        items = yl.mapping(top["ventana"][1], problems, "«ventana»", allowed=_WINDOW_KEYS) or {}
        win = config.window

        def read(key, reader, attr, **limits):
            if key in items:
                value = reader(items[key][1], problems, f"«ventana.{key}»", **limits)
                if value is not None:
                    setattr(win, attr, value)

        read("x", yl.integer, "x", minimum=-100_000, maximum=100_000)
        read("y", yl.integer, "y", minimum=-100_000, maximum=100_000)
        read("ancho", yl.integer, "width", minimum=150, maximum=4000)
        read("tam_fuente", yl.integer, "font_size", minimum=6, maximum=72)
        read("fuente", yl.text, "font_family")
        read("opacidad", yl.number, "opacity", minimum=0.1, maximum=1.0)
        read("opacidad_fondo", yl.number, "background_opacity", minimum=0.0, maximum=1.0)
        read("mostrar_id_zona", yl.boolean, "show_zone_id")
        read("solo_con_juego_activo", yl.boolean, "only_when_game_active")

    if "hotkeys" in top and not yl.is_null(top["hotkeys"][1]):
        items = yl.mapping(top["hotkeys"][1], problems, "«hotkeys»", allowed=tuple(DEFAULT_HOTKEYS)) or {}
        for action, (_, node) in items.items():
            if not isinstance(node, yaml.ScalarNode):
                problems.add(node, f"«hotkeys.{action}» debe ser un texto como «ctrl+alt+h»")
                continue
            config.hotkeys[action] = "" if yl.is_null(node) else node.value.strip()
        lines = {action: yl.line_of(node) for action, (_, node) in items.items()}
    else:
        lines = {}

    used: dict[tuple[int, int], str] = {}
    for action, combo_text in config.hotkeys.items():
        if not combo_text:
            continue  # vacío = hotkey desactivado
        try:
            combo = parse_hotkey(combo_text)
        except ValueError as exc:
            problems.add(lines.get(action), f"«hotkeys.{action}»: {exc}")
            continue
        if combo in used:
            problems.add(lines.get(action), f"«hotkeys.{action}» usa la misma combinación que «{used[combo]}» ({combo_text})")
            continue
        used[combo] = action
        config.hotkey_combos[action] = combo

    if "etiquetas" in top and not yl.is_null(top["etiquetas"][1]):
        items = yl.mapping(top["etiquetas"][1], problems, "«etiquetas»") or {}
        for tag, (_, node) in items.items():
            value = yl.boolean(node, problems, f"«etiquetas.{tag}»")
            if value is not None:
                config.tags[normalize(tag)] = value

    if "colores_etiquetas" in top and not yl.is_null(top["colores_etiquetas"][1]):
        items = yl.mapping(top["colores_etiquetas"][1], problems, "«colores_etiquetas»") or {}
        for tag, (_, node) in items.items():
            value = yl.text(node, problems, f"«colores_etiquetas.{tag}»")
            if value is None:
                continue
            if not _COLOR.match(value):
                problems.add(node, f"«colores_etiquetas.{tag}» debe ser un color como \"#ffa657\" (entre comillas)")
                continue
            config.tag_colors[normalize(tag)] = value

    if "zonas_neutrales" in top:
        node = top["zonas_neutrales"][1]
        if yl.is_null(node):
            config.neutral_zones = []
        else:
            items = yl.sequence(node, problems, "«zonas_neutrales»")
            if items is not None:
                patterns = [yl.text(item, problems, "un elemento de «zonas_neutrales»") for item in items]
                config.neutral_zones = [p for p in patterns if p]

    config.level.guide_path = folder / DEFAULT_LEVEL_GUIDE
    if "nivel" in top and not yl.is_null(top["nivel"][1]):
        items = yl.mapping(top["nivel"][1], problems, "«nivel»", allowed=_LEVEL_KEYS) or {}
        if "mostrar" in items:
            value = yl.boolean(items["mostrar"][1], problems, "«nivel.mostrar»")
            if value is not None:
                config.level.enabled = value
        if "guia" in items:
            value = yl.text(items["guia"][1], problems, "«nivel.guia»")
            if value:
                config.level.guide_path = _expand(value, folder)
        if "arma" in items:
            value = yl.text(items["arma"][1], problems, "«nivel.arma»")
            if value:
                config.level.weapon = value

    if problems:
        problems.items.sort(key=lambda p: p.line or 0)
        raise YamlFileError(problems.items, source)
    return config


def load_config(path: str | os.PathLike) -> Config:
    path = Path(path).resolve()
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise YamlFileError([yl.Problem(None, f"no existe el archivo ({path})")], path.name) from None
    except UnicodeDecodeError:
        raise YamlFileError([yl.Problem(None, "no está en UTF-8: guárdalo con codificación UTF-8")], path.name) from None
    except OSError as exc:
        raise YamlFileError([yl.Problem(None, f"no se puede leer: {exc}")], path.name) from None
    return parse_config(text, path)


# ------------------------------------------------------------ guardar posición

_WINDOW_HEADER = re.compile(r"^ventana:[ \t]*(#.*)?$")
_XY_LINE = re.compile(r"^(?P<indent>[ \t]+)(?P<key>x|y)(?P<sep>[ \t]*:[ \t]*)(?P<value>[^#\r\n]*?)(?P<rest>[ \t]*(?:#.*)?)$")


def _with_position(text: str, x: int, y: int) -> str | None:
    """Devuelve el texto de config.yaml con ``ventana.x`` y ``ventana.y``
    cambiados, tocando solo esos dos valores (comentarios y formato intactos).
    None si el archivo no tiene un bloque ``ventana:`` reconocible."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if _WINDOW_HEADER.match(line.rstrip("\r\n"))), None)
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end][0] in " \t#"):
        end += 1

    values = {"x": x, "y": y}
    indent = None
    for i in range(start + 1, end):
        body = lines[i].rstrip("\r\n")
        newline = lines[i][len(body):]
        match = _XY_LINE.match(body)
        if match is None:
            if indent is None and body.strip() and not body.lstrip().startswith("#"):
                indent = body[: len(body) - len(body.lstrip())]
            continue
        indent = indent or match["indent"]
        key = match["key"]
        if key in values:
            lines[i] = f"{match['indent']}{key}{match['sep']}{values.pop(key)}{match['rest']}{newline}"
    if values:  # faltaba x o y: se añaden justo debajo de «ventana:»
        newline = lines[start][len(lines[start].rstrip("\r\n")):] or "\n"
        if not lines[start].endswith(("\n", "\r")):
            lines[start] += newline
        extra = [f"{indent or '  '}{key}: {value}{newline}" for key, value in values.items()]
        lines[start + 1:start + 1] = extra
    return "".join(lines)


def save_window_position(path: str | os.PathLike, x: int, y: int) -> bool:
    """Guarda la posición en config.yaml sin tocar nada más. False si no se
    ha podido (en ese caso el archivo queda como estaba)."""
    path = Path(path)
    try:
        raw = path.read_bytes()
        bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        new_text = _with_position(text, x, y)
        if new_text is None:
            return False
        # Solo se escribe si el resultado se sigue leyendo bien y dice lo que debe.
        check = parse_config(new_text, path)
        if (check.window.x, check.window.y) != (x, y):
            return False
        if new_text == text:
            return True
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes((b"\xef\xbb\xbf" if bom else b"") + new_text.encode("utf-8"))
        os.replace(tmp, path)
        return True
    except (OSError, UnicodeDecodeError, YamlFileError):
        return False
