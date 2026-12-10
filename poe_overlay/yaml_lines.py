"""Lectura de YAML conservando el número de línea de cada dato.

Se trabaja sobre el árbol de nodos de PyYAML (``yaml.compose``) en lugar de
sobre los objetos ya convertidos, para poder decir "línea N: motivo" tanto en
errores de sintaxis como en errores de contenido (falta un campo, clave mal
escrita, tipo equivocado...).
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass

import yaml


@dataclass(frozen=True)
class Problem:
    line: int | None  # 1 = primera línea del archivo
    message: str

    def __str__(self) -> str:
        return f"línea {self.line}: {self.message}" if self.line else self.message


class YamlFileError(Exception):
    """Uno o varios problemas en un archivo YAML, cada uno con su línea."""

    def __init__(self, problems: list[Problem], source: str = "") -> None:
        self.problems = list(problems)
        self.source = source
        super().__init__(self.describe())

    def describe(self) -> str:
        head = f"{self.source}: " if self.source else ""
        return "\n".join(f"{head}{p}" for p in self.problems)

    def short(self) -> str:
        """Una sola línea para el overlay."""
        head = f"{self.source}, " if self.source else ""
        extra = len(self.problems) - 1
        tail = f" (y {extra} más)" if extra > 0 else ""
        return f"{head}{self.problems[0]}{tail}"


class Problems:
    """Acumulador de problemas durante la validación."""

    def __init__(self) -> None:
        self.items: list[Problem] = []

    def add(self, where, message: str) -> None:
        line = where if isinstance(where, int) or where is None else line_of(where)
        self.items.append(Problem(line, message))

    def __bool__(self) -> bool:
        return bool(self.items)


def line_of(node: yaml.Node) -> int:
    return node.start_mark.line + 1


# Pistas en español para los errores de sintaxis más habituales de PyYAML.
_HINTS = (
    ("\\t", "hay un tabulador: sangra con espacios"),
    ("mapping values are not allowed", "sobra un ':' o la sangría no cuadra; si el texto lleva ': ' ponlo entre comillas"),
    ("could not find expected ':'", "falta ':' tras una clave, o hay unas comillas sin cerrar más arriba"),
    ("found unexpected end of stream", "comillas sin cerrar"),
    ("but found '<scalar>'", "comillas sin cerrar o mal puestas en esta línea o en la anterior"),
    ("expected <block end>", "sangría incorrecta: los elementos de una misma lista o bloque deben ir alineados"),
    ("did not find expected key", "sangría incorrecta o falta un '-' al empezar un elemento"),
    ("did not find expected '-'", "sangría incorrecta en una lista"),
    ("undefined alias", "un texto empieza por '*': ponlo entre comillas"),
    ("cannot start any token", "un texto empieza por un carácter especial: ponlo entre comillas"),
    ("expected alphabetic or numeric character", "un texto empieza por '&' o '*': ponlo entre comillas"),
    ("unknown escape character", "dentro de comillas dobles, '\\' es especial: usa comillas simples o escribe '\\\\'"),
)


def _syntax_problem(exc: yaml.YAMLError) -> Problem:
    mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
    line = mark.line + 1 if mark is not None else None
    problem = getattr(exc, "problem", None) or str(exc)
    context = getattr(exc, "context", None) or ""
    haystack = f"{problem} {context}"
    hint = next((h for needle, h in _HINTS if needle in haystack), "")
    column = f", columna {mark.column + 1}" if mark is not None else ""
    message = f"YAML mal formado{column}: {problem}"
    if hint:
        message += f" — {hint}"
    return Problem(line, message)


def compose(text: str, source: str = "") -> yaml.Node | None:
    """Devuelve el nodo raíz (o None si el archivo está vacío)."""
    try:
        return yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.YAMLError as exc:
        raise YamlFileError([_syntax_problem(exc)], source) from None


def is_null(node: yaml.Node) -> bool:
    return isinstance(node, yaml.ScalarNode) and node.tag == "tag:yaml.org,2002:null"


class Items(dict):
    """Resultado de ``mapping``: clave -> (nodo clave, nodo valor).

    ``guessed`` guarda las claves válidas que se han sugerido para una clave
    mal escrita, para no avisar además de que "falta" esa misma clave.
    """

    def __init__(self) -> None:
        super().__init__()
        self.guessed: set[str] = set()


def mapping(node: yaml.Node, problems: Problems, what: str,
            allowed: tuple[str, ...] | None = None) -> Items | None:
    """Convierte un nodo de tipo "clave: valor" en dict clave -> (nodo clave, nodo valor).

    Avisa de claves repetidas y, si se pasa ``allowed``, de claves desconocidas
    (sugiriendo la más parecida).
    """
    if not isinstance(node, yaml.MappingNode):
        problems.add(node, f"{what} debe ser un bloque de «clave: valor»")
        return None
    out = Items()
    for key_node, value_node in node.value:
        if not isinstance(key_node, yaml.ScalarNode):
            problems.add(key_node, f"clave no válida en {what}")
            continue
        key = key_node.value.strip()
        if key in out:
            problems.add(key_node, f"la clave «{key}» está repetida en {what}")
            continue
        if allowed is not None and key not in allowed:
            close = difflib.get_close_matches(key, allowed, n=1, cutoff=0.6)
            hint = f" ¿Querías decir «{close[0]}»?" if close else f" Claves válidas: {', '.join(allowed)}."
            out.guessed.update(close)
            problems.add(key_node, f"clave desconocida «{key}» en {what}.{hint}")
            continue
        out[key] = (key_node, value_node)
    return out


def sequence(node: yaml.Node, problems: Problems, what: str) -> list[yaml.Node] | None:
    if not isinstance(node, yaml.SequenceNode):
        problems.add(node, f"{what} debe ser una lista (elementos que empiezan por «- »)")
        return None
    return list(node.value)


def text(node: yaml.Node, problems: Problems, what: str) -> str | None:
    """Texto no vacío. Se usa el valor tal cual está escrito (sin convertir
    «yes», «123», etc. a otros tipos)."""
    if not isinstance(node, yaml.ScalarNode):
        problems.add(node, f"{what} debe ser un texto")
        return None
    value = "" if is_null(node) else node.value.strip()
    if not value:
        problems.add(node, f"{what} está vacío")
        return None
    return value


_TRUE = {"true", "yes", "on", "si", "sí", "1"}
_FALSE = {"false", "no", "off", "0"}


def boolean(node: yaml.Node, problems: Problems, what: str) -> bool | None:
    if isinstance(node, yaml.ScalarNode):
        value = node.value.strip().lower()
        if value in _TRUE:
            return True
        if value in _FALSE:
            return False
    problems.add(node, f"{what} debe ser true o false")
    return None


def integer(node: yaml.Node, problems: Problems, what: str,
            minimum: int | None = None, maximum: int | None = None) -> int | None:
    value: int | None = None
    if isinstance(node, yaml.ScalarNode):
        try:
            value = int(node.value.strip())
        except ValueError:
            value = None
    if value is None:
        problems.add(node, f"{what} debe ser un número entero")
        return None
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        problems.add(node, f"{what} debe estar entre {minimum} y {maximum}")
        return None
    return value


def number(node: yaml.Node, problems: Problems, what: str,
           minimum: float | None = None, maximum: float | None = None) -> float | None:
    value: float | None = None
    if isinstance(node, yaml.ScalarNode):
        try:
            value = float(node.value.strip().replace(",", "."))
        except ValueError:
            value = None
    if value is None:
        problems.add(node, f"{what} debe ser un número")
        return None
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        problems.add(node, f"{what} debe estar entre {minimum} y {maximum}")
        return None
    return value
