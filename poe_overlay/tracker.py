"""Lógica de avance por la ruta. Sin interfaz ni archivos: solo decisiones.

Reglas al entrar en una zona (en este orden):

1. Es la zona del paso actual  -> no cambia nada (reentrada, muerte, volver
   de la ciudad...).
2. Es la zona del paso siguiente -> se avanza un paso.
3. Es una zona neutral (ciudad, hideout) -> no cambia nada y no se avisa.
4. Cualquier otra -> aviso de "fuera de ruta". Nunca se saltan pasos solos.

Como la regla 1 va antes que la 2, dos pasos seguidos en la misma zona no se
avanzan solos (no hay cambio de zona que los distinga): se pasa con el hotkey.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from typing import Callable

from .log_parser import ZoneEvent
from .route import Note, Route, Step

DEFAULT_NEUTRAL = ("*_town", "Hideout*")

# Resultado de on_zone()
ADVANCE = "avanza"
SAME = "misma"
NEUTRAL = "neutral"
OFF_ROUTE = "fuera_de_ruta"
NO_ROUTE = "sin_ruta"


@dataclass(frozen=True)
class Zone:
    area_id: str | None
    name: str | None = None
    level: int | None = None


@dataclass
class View:
    """Todo lo que la ventana necesita pintar."""

    zone_name: str | None = None
    zone_id: str | None = None
    zone_level: int | None = None
    route_name: str = ""
    step_number: int = 0  # 1 = primer paso; 0 = no hay ruta
    step_total: int = 0
    step_zone: str | None = None
    in_step_zone: bool = False
    objective: str | None = None
    notes: list[Note] = field(default_factory=list)
    next_zone: str | None = None
    next_objective: str | None = None
    warning: str | None = None


class RouteTracker:
    def __init__(
        self,
        route: Route | None = None,
        neutral_patterns=DEFAULT_NEUTRAL,
        index: int = 0,
        zone: Zone | None = None,
        known_names: dict[str, str] | None = None,
    ) -> None:
        self.route = route
        self.neutral_patterns = [p.casefold() for p in neutral_patterns]
        self.zone = zone
        #: id interno -> último nombre visible visto. Sirve para poner nombre a
        #: una zona si alguna vez el log trae el id pero no el nombre.
        self.known_names: dict[str, str] = dict(known_names or {})
        self.warning: str | None = None
        self.index = 0
        self.set_index(index)

    # ------------------------------------------------------------------ ruta

    @property
    def steps(self) -> list[Step]:
        return self.route.steps if self.route else []

    @property
    def current_step(self) -> Step | None:
        steps = self.steps
        return steps[self.index] if steps else None

    def set_index(self, index: int) -> None:
        last = max(0, len(self.steps) - 1)
        self.index = min(max(0, int(index)), last)

    def set_route(self, route: Route | None, index: int | None = None) -> None:
        """Cambia la ruta conservando el paso (ajustado si ahora hay menos)."""
        self.route = route
        self.set_index(self.index if index is None else index)
        self.warning = None

    # ----------------------------------------------------------------- zonas

    def is_neutral(self, area_id: str | None) -> bool:
        if not area_id:
            return False
        folded = area_id.casefold()
        return any(fnmatch.fnmatchcase(folded, pattern) for pattern in self.neutral_patterns)

    def _remember(self, event: ZoneEvent) -> Zone:
        name = event.name
        if name:
            self.known_names[event.area_id] = name
        else:
            name = self.known_names.get(event.area_id)
        return Zone(area_id=event.area_id, name=name, level=event.level)

    def show_zone(self, event: ZoneEvent) -> None:
        """Fija la zona actual solo para mostrarla (no mueve la ruta)."""
        self.zone = self._remember(event)

    def on_zone(self, event: ZoneEvent) -> str:
        """Procesa una entrada a una zona y devuelve qué ha pasado."""
        zone = self._remember(event)
        self.zone = zone
        self.warning = None
        steps = self.steps
        if not steps:
            return NO_ROUTE
        if steps[self.index].zone.matches(zone.area_id, zone.name):
            return SAME
        if self.index + 1 < len(steps) and steps[self.index + 1].zone.matches(zone.area_id, zone.name):
            self.index += 1
            return ADVANCE
        if self.is_neutral(zone.area_id):
            return NEUTRAL
        self.warning = self._off_route_message(zone)
        return OFF_ROUTE

    def _find_step(self, zone: Zone) -> int | None:
        """Paso más cercano (primero hacia delante) que espera esta zona."""
        steps = self.steps
        forward = range(self.index + 1, len(steps))
        backward = range(self.index - 1, -1, -1)
        for i in (*forward, *backward):
            if steps[i].zone.matches(zone.area_id, zone.name):
                return i
        return None

    def _off_route_message(self, zone: Zone) -> str:
        message = f"Fuera de ruta: «{zone.name or zone.area_id}»"
        where = self._find_step(zone)
        if where is not None:
            message += f" (es la zona del paso {where + 1})"
        return message

    # ---------------------------------------------------------------- manual

    def next_step(self) -> bool:
        if self.index + 1 >= len(self.steps):
            return False
        self.index += 1
        self.warning = None
        return True

    def prev_step(self) -> bool:
        if self.index <= 0 or not self.steps:
            return False
        self.index -= 1
        self.warning = None
        return True

    def reset(self) -> None:
        self.index = 0
        self.warning = None

    # ----------------------------------------------------------------- vista

    def view(self, tag_enabled: Callable[[str], bool] = lambda tag: True) -> View:
        zone = self.zone
        view = View(
            zone_name=zone.name if zone else None,
            zone_id=zone.area_id if zone else None,
            zone_level=zone.level if zone else None,
            warning=self.warning,
        )
        notes: list[Note] = []
        steps = self.steps
        if self.route and steps:
            step = steps[self.index]
            view.route_name = self.route.name
            view.step_number = self.index + 1
            view.step_total = len(steps)
            view.step_zone = step.zone.label
            view.in_step_zone = bool(zone and step.zone.matches(zone.area_id, zone.name))
            view.objective = step.objective
            notes.extend(step.notes)
            if self.index + 1 < len(steps):
                following = steps[self.index + 1]
                view.next_zone = following.zone.label
                view.next_objective = following.objective
        if self.route and zone:
            for zone_notes in self.route.zone_notes:
                if zone_notes.zone.matches(zone.area_id, zone.name):
                    notes.extend(zone_notes.notes)
        view.notes = [note for note in notes if tag_enabled(note.tag)]
        return view
