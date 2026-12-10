"""Parser de Client.txt de Path of Exile 2: detecta cambios de zona.

Basado en líneas reales del log (cliente Steam, juego en inglés):

    2026/12/04 01:26:18 8096546 2caa22f9 [DEBUG Client 20792] Generating level 2 area "G1_2" with seed 2479882574
    2026/12/04 01:26:18 8096687 7fbd1225 [INFO Client 20792] [SCENE] Set Source [(null)]
    2026/12/04 01:26:18 8096687 7fbd1225 [INFO Client 20792] [SCENE] Set Source [Clearfell]

Lo que se ve en el log real y condiciona el diseño:

* ``Generating level`` trae el nivel y el id interno, y sale en CADA entrada a
  una zona (también al reentrar en la misma instancia, con la misma semilla).
* El nombre visible llega después, en ``[SCENE] Set Source [Nombre]``. Antes
  suele haber un ``[(null)]`` y, en la pantalla de personajes, un ``[(unknown)]``:
  ninguno de los dos es un nombre.
* Al iniciar sesión el orden cambia: ``[(null)]``, ``Generating level``, ``[Nombre]``.
* Hay ``[SCENE] Set Source [...]`` que NO son zonas (p. ej. ``[Act 1]`` al abrir
  el mapa del mundo). Por eso un nombre solo se acepta si hay un
  ``Generating level`` pendiente de nombre.

El prefijo de la línea se exige completo y el mensaje debe empezar justo
después: así un mensaje de chat que contenga "Generating level ..." no puede
hacerse pasar por un cambio de zona.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

# 2026/12/04 01:26:18 8096546 2caa22f9 [DEBUG Client 20792] <mensaje>
_PREFIX = (
    r"^(?P<ts>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) "
    r"(?P<ms>\d+) [0-9a-fA-F]+ \[[A-Z]+ Client \d+\] "
)

RE_GENERATING = re.compile(
    _PREFIX
    + r'Generating level (?P<level>\d+) area "(?P<area>[^"]+)" with seed (?P<seed>\d+)\s*$'
)
RE_SCENE = re.compile(_PREFIX + r"\[SCENE\] Set Source \[(?P<name>.*)\]\s*$")

# Subida de nivel. Es un mensaje del sistema (el texto empieza por ": "), con
# el nombre del personaje, su clase entre paréntesis y el nivel nuevo al final:
#
#     ... [INFO Client 28692] : Nombre (Monk) is now level 16
#     ... [INFO Client 15064] : Nombre (Monje) es ahora nivel 8
#
# La frase del medio cambia con el idioma del juego, así que no se exige un
# texto concreto: solo la forma (nombre sin espacios, clase entre paréntesis,
# unas palabras sin cifras y un número al final). El chat nunca empieza por
# ": " (lleva delante el canal o el nombre de quien escribe), así que nadie
# puede colar una subida de nivel escribiéndola en el chat.
RE_LEVEL_UP = re.compile(
    _PREFIX
    + r": (?P<name>[^\s():]+) \((?P<cls>[^()]+)\) (?P<text>[^\d()]*[^\d()\s]) (?P<level>\d{1,3})[.!]?\s*$"
)

#: Valores de ``Set Source`` que no son nombres de zona.
PLACEHOLDERS = frozenset({"(null)", "(unknown)"})

#: Si el nombre llega después de haber emitido la zona sin nombre (ver
#: ``ZoneParser.flush``), solo se acepta dentro de esta ventana, medida con el
#: contador de milisegundos del propio log.
LATE_NAME_WINDOW_MS = 60_000


@dataclass(frozen=True)
class ZoneEvent:
    """Una entrada a una zona."""

    area_id: str
    level: int | None = None
    name: str | None = None
    seed: int | None = None
    timestamp: str | None = None
    log_ms: int | None = None


@dataclass(frozen=True)
class LevelEvent:
    """Un personaje ha subido de nivel (el tuyo o el de otro jugador de la instancia)."""

    name: str
    character_class: str
    level: int
    timestamp: str | None = None


def parse_level_up(line: str) -> LevelEvent | None:
    """``LevelEvent`` si la línea es una subida de nivel; si no, None."""
    if "] : " not in line or ") " not in line:
        return None
    m = RE_LEVEL_UP.match(line)
    if m is None:
        return None
    level = int(m["level"])
    if not 2 <= level <= 100:
        return None
    return LevelEvent(name=m["name"], character_class=m["cls"].strip(), level=level, timestamp=m["ts"])


class ZoneParser:
    """Convierte líneas del log en eventos de cambio de zona.

    Uso: ``for ev in parser.feed(linea): ...``. Si pasa un rato y el nombre no
    llega, ``flush()`` emite la zona solo con su id.
    """

    def __init__(self) -> None:
        self._pending: ZoneEvent | None = None
        self._flushed: ZoneEvent | None = None

    @property
    def pending(self) -> ZoneEvent | None:
        """Zona detectada por ``Generating level`` que aún espera su nombre."""
        return self._pending

    def feed(self, line: str) -> list[ZoneEvent]:
        if "Generating level " in line:
            m = RE_GENERATING.match(line)
            if m is None:
                return []
            out: list[ZoneEvent] = []
            if self._pending is not None:
                # Dos "Generating" seguidos: la anterior se quedó sin nombre.
                out.append(self._pending)
            self._pending = ZoneEvent(
                area_id=m["area"],
                level=int(m["level"]),
                seed=int(m["seed"]),
                timestamp=m["ts"],
                log_ms=int(m["ms"]),
            )
            self._flushed = None
            return out

        if "[SCENE] Set Source [" in line:
            m = RE_SCENE.match(line)
            if m is None:
                return []
            name = m["name"].strip()
            if not name or name in PLACEHOLDERS:
                return []
            if self._pending is not None:
                event = replace(self._pending, name=name)
                self._pending = None
                return [event]
            if self._flushed is not None:
                # El nombre llegó tarde: se reemite la misma zona, ya con nombre.
                late = self._flushed
                self._flushed = None
                elapsed = int(m["ms"]) - (late.log_ms or 0)
                if 0 <= elapsed <= LATE_NAME_WINDOW_MS:
                    return [replace(late, name=name)]
            # Sin "Generating" pendiente no es una zona (p. ej. "[Act 1]").
        return []

    def flush(self) -> ZoneEvent | None:
        """Emite la zona pendiente sin nombre (si la hay)."""
        event = self._pending
        self._pending = None
        self._flushed = event
        return event


def parse_lines(lines) -> list[ZoneEvent]:
    """Atajo para tests y herramientas: todas las zonas de una lista de líneas."""
    parser = ZoneParser()
    events: list[ZoneEvent] = []
    for line in lines:
        events.extend(parser.feed(line))
    last = parser.flush()
    if last is not None:
        events.append(last)
    return events
