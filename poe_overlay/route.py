"""Carga y validación de la ruta (YAML escrito a mano).

Formato (ver ``ruta_ejemplo.yaml``):

    nombre: "Mi ruta"            # opcional
    pasos:                        # lista ORDENADA de pasos
      - zona: "Clearfell"         # nombre visible...
        objetivo: "..."
        notas:
          - boss: "..."           # etiqueta: texto
      - id: G1_town               # ...o id interno
        objetivo: "..."
    notas_de_zona:                # opcional: notas ligadas a una zona
      - zona: "Clearfell"
        notas:
          - aviso: "..."
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import yaml_lines as yl
from .yaml_lines import Problems, YamlFileError

DEFAULT_TAG = "nota"

_ROOT_KEYS = ("nombre", "pasos", "notas_de_zona")
_STEP_KEYS = ("zona", "id", "objetivo", "notas")
_ZONE_NOTES_KEYS = ("zona", "id", "notas")
_NOTE_KEYS = ("etiqueta", "texto")


def _de(what: str) -> str:
    """«de el paso 2» -> «del paso 2»."""
    return "del " + what[3:] if what.startswith("el ") else "de " + what


def _a(what: str) -> str:
    """«a el paso 2» -> «al paso 2»."""
    return "al " + what[3:] if what.startswith("el ") else "a " + what


def normalize(value: str) -> str:
    """Comparación de nombres/ids: sin distinguir mayúsculas ni espacios de más."""
    return " ".join(value.split()).casefold()


@dataclass(frozen=True)
class Note:
    tag: str
    text: str


@dataclass(frozen=True)
class ZoneRef:
    """Zona indicada por nombre visible, por id interno o por ambos.

    Si hay id, manda el id (es inequívoco) y el nombre solo se usa para mostrar.
    """

    name: str | None = None
    area_id: str | None = None

    def matches(self, area_id: str | None, name: str | None) -> bool:
        if self.area_id is not None:
            return area_id is not None and normalize(area_id) == normalize(self.area_id)
        if self.name is not None:
            return name is not None and normalize(name) == normalize(self.name)
        return False

    def same_as(self, other: "ZoneRef") -> bool:
        if self.area_id is not None and other.area_id is not None:
            return normalize(self.area_id) == normalize(other.area_id)
        if self.area_id is None and other.area_id is None and self.name and other.name:
            return normalize(self.name) == normalize(other.name)
        return False

    @property
    def label(self) -> str:
        return self.name or self.area_id or "?"


@dataclass(frozen=True)
class Step:
    zone: ZoneRef
    objective: str
    notes: tuple[Note, ...] = ()
    line: int = 0


@dataclass(frozen=True)
class ZoneNotes:
    zone: ZoneRef
    notes: tuple[Note, ...] = ()


@dataclass
class Route:
    steps: list[Step]
    name: str = ""
    zone_notes: list[ZoneNotes] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    path: Path | None = None

    def tags(self) -> list[str]:
        """Etiquetas usadas en la ruta, por orden de aparición."""
        seen: dict[str, None] = {}
        for step in self.steps:
            for note in step.notes:
                seen.setdefault(note.tag)
        for zn in self.zone_notes:
            for note in zn.notes:
                seen.setdefault(note.tag)
        return list(seen)


def _parse_note(node, problems: Problems, what: str) -> Note | None:
    # - "texto"                        -> etiqueta «nota»
    if isinstance(node, yaml.ScalarNode):
        value = yl.text(node, problems, what)
        return Note(DEFAULT_TAG, value) if value else None

    if isinstance(node, yaml.MappingNode):
        keys = [k.value.strip() for k, _ in node.value if isinstance(k, yaml.ScalarNode)]
        # - etiqueta: boss / texto: "..."
        if "texto" in keys or "etiqueta" in keys:
            items = yl.mapping(node, problems, what, allowed=_NOTE_KEYS)
            if items is None:
                return None
            if "texto" not in items:
                problems.add(node, f"a {what} le falta «texto»")
                return None
            value = yl.text(items["texto"][1], problems, f"«texto» de {what}")
            tag = DEFAULT_TAG
            if "etiqueta" in items:
                tag = yl.text(items["etiqueta"][1], problems, f"«etiqueta» de {what}") or DEFAULT_TAG
            return Note(normalize(tag), value) if value else None
        # - boss: "texto"
        if len(node.value) == 1 and isinstance(node.value[0][0], yaml.ScalarNode):
            key_node, value_node = node.value[0]
            tag = key_node.value.strip()
            if not tag:
                problems.add(key_node, f"etiqueta vacía en {what}")
                return None
            value = yl.text(value_node, problems, f"el texto de {what}")
            return Note(normalize(tag), value) if value else None

    problems.add(
        node,
        f"{what} no tiene un formato válido. Usa «- etiqueta: \"texto\"» "
        f"(p. ej. «- boss: \"...\"»), «- \"texto\"» o «etiqueta:» + «texto:»",
    )
    return None


def _parse_notes(node, problems: Problems, what: str) -> tuple[Note, ...]:
    if yl.is_null(node):
        return ()
    if isinstance(node, yaml.ScalarNode):
        note = _parse_note(node, problems, f"la nota {_de(what)}")
        return (note,) if note else ()
    items = yl.sequence(node, problems, f"«notas» {_de(what)}")
    if items is None:
        return ()
    notes = []
    for i, item in enumerate(items, start=1):
        note = _parse_note(item, problems, f"la nota {i} {_de(what)}")
        if note:
            notes.append(note)
    return tuple(notes)


def _parse_zone(items, node, problems: Problems, what: str) -> ZoneRef | None:
    name = area_id = None
    if "zona" in items:
        name = yl.text(items["zona"][1], problems, f"«zona» {_de(what)}")
    if "id" in items:
        area_id = yl.text(items["id"][1], problems, f"«id» {_de(what)}")
    if "zona" not in items and "id" not in items:
        if not items.guessed & {"zona", "id"}:  # si es una clave mal escrita, ya se ha avisado
            problems.add(node, f"{_a(what)} le falta la zona: pon «zona:» (nombre visible) o «id:» (id interno)")
        return None
    if name is None and area_id is None:
        return None
    return ZoneRef(name=name, area_id=area_id)


def parse_route(text: str, source: str = "") -> Route:
    """Convierte el texto YAML en una ``Route``. Lanza ``YamlFileError`` con
    línea y motivo de cada problema."""
    root = yl.compose(text, source)
    problems = Problems()
    if root is None or yl.is_null(root):
        raise YamlFileError([yl.Problem(1, "el archivo está vacío: falta la lista «pasos:»")], source)

    top = yl.mapping(root, problems, "la ruta", allowed=_ROOT_KEYS)
    if top is None:
        raise YamlFileError(problems.items, source)

    name = ""
    if "nombre" in top and not yl.is_null(top["nombre"][1]):
        name = yl.text(top["nombre"][1], problems, "«nombre»") or ""

    steps: list[Step] = []
    if "pasos" not in top:
        problems.add(root, "falta la lista «pasos:»")
    else:
        step_nodes = yl.sequence(top["pasos"][1], problems, "«pasos»")
        if step_nodes is not None and not step_nodes:
            problems.add(top["pasos"][0], "«pasos» está vacío: añade al menos un paso")
        for number, node in enumerate(step_nodes or [], start=1):
            what = f"el paso {number}"
            items = yl.mapping(node, problems, what, allowed=_STEP_KEYS)
            if items is None:
                continue
            zone = _parse_zone(items, node, problems, what)
            objective = None
            if "objetivo" not in items:
                if "objetivo" not in items.guessed:
                    problems.add(node, f"{_a(what)} le falta «objetivo»")
            else:
                objective = yl.text(items["objetivo"][1], problems, f"«objetivo» {_de(what)}")
            notes = _parse_notes(items["notas"][1], problems, what) if "notas" in items else ()
            if zone is not None and objective is not None:
                steps.append(Step(zone=zone, objective=objective, notes=notes, line=yl.line_of(node)))

    zone_notes: list[ZoneNotes] = []
    if "notas_de_zona" in top and not yl.is_null(top["notas_de_zona"][1]):
        nodes = yl.sequence(top["notas_de_zona"][1], problems, "«notas_de_zona»")
        for number, node in enumerate(nodes or [], start=1):
            what = f"el elemento {number} de «notas_de_zona»"
            items = yl.mapping(node, problems, what, allowed=_ZONE_NOTES_KEYS)
            if items is None:
                continue
            zone = _parse_zone(items, node, problems, what)
            if "notas" not in items:
                if "notas" not in items.guessed:
                    problems.add(node, f"{_a(what)} le falta «notas»")
                continue
            notes = _parse_notes(items["notas"][1], problems, what)
            if zone is not None and notes:
                zone_notes.append(ZoneNotes(zone=zone, notes=notes))

    if problems:
        problems.items.sort(key=lambda p: p.line or 0)
        raise YamlFileError(problems.items, source)

    warnings = []
    for i in range(len(steps) - 1):
        if steps[i].zone.same_as(steps[i + 1].zone):
            warnings.append(
                f"línea {steps[i + 1].line}: los pasos {i + 1} y {i + 2} son de la misma zona "
                f"(«{steps[i].zone.label}»); entre ellos no hay cambio de zona, "
                f"así que se avanza con el hotkey de paso siguiente"
            )
    return Route(steps=steps, name=name, zone_notes=zone_notes, warnings=warnings)


def load_route(path: str | os.PathLike) -> Route:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise YamlFileError([yl.Problem(None, "no existe el archivo")], path.name) from None
    except UnicodeDecodeError as exc:
        line = exc.object.count(b"\n", 0, exc.start) + 1
        raise YamlFileError(
            [yl.Problem(line, "el archivo no está en UTF-8: guárdalo con codificación UTF-8")],
            path.name,
        ) from None
    except OSError as exc:
        raise YamlFileError([yl.Problem(None, f"no se puede leer: {exc}")], path.name) from None
    route = parse_route(text, path.name)
    route.path = path
    return route
