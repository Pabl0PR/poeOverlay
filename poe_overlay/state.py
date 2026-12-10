"""Progreso guardado en disco (JSON) para retomarlo tras cerrar."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .leveling import Character
from .tracker import Zone


@dataclass
class State:
    route_path: str = ""  # ruta a la que pertenece el paso guardado
    step_index: int = 0
    zone: Zone | None = None
    known_names: dict[str, str] = field(default_factory=dict)
    character: Character = field(default_factory=Character)


def _int(value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _load_character(raw) -> Character:
    character = Character()
    if not isinstance(raw, dict):
        return character
    level = _int(raw.get("nivel"))
    if level is not None and 1 <= level <= 100:
        character.level = level
    for key, attr in (("nombre", "name"), ("clase", "character_class"), ("actualizado", "updated")):
        if isinstance(raw.get(key), str) and raw[key]:
            setattr(character, attr, raw[key])
    seen = _int(raw.get("armas_vistas_hasta"))
    if seen is not None and seen >= 0:
        character.weapons_seen = seen
    character.town_visited = raw.get("en_ciudad") is True
    character.start_seed = _int(raw.get("semilla_inicio"))
    return character


def load_state(path: str | os.PathLike) -> State:
    """Lee el progreso. Si el archivo falta o está dañado, empieza de cero."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return State()
    if not isinstance(raw, dict):
        return State()

    state = State()
    if isinstance(raw.get("ruta"), str):
        state.route_path = raw["ruta"]
    step = raw.get("paso")
    if isinstance(step, int) and not isinstance(step, bool) and step >= 1:
        state.step_index = step - 1
    zone = raw.get("zona")
    if isinstance(zone, dict) and isinstance(zone.get("id"), str):
        name = zone.get("nombre")
        level = zone.get("nivel")
        state.zone = Zone(
            area_id=zone["id"],
            name=name if isinstance(name, str) else None,
            level=level if isinstance(level, int) and not isinstance(level, bool) else None,
        )
    names = raw.get("zonas_conocidas")
    if isinstance(names, dict):
        state.known_names = {
            key: value for key, value in names.items() if isinstance(key, str) and isinstance(value, str)
        }
    state.character = _load_character(raw.get("personaje"))
    return state


def save_state(path: str | os.PathLike, state: State) -> None:
    """Escritura atómica: primero a un temporal y luego se sustituye."""
    path = Path(path)
    data = {
        "version": 1,
        "ruta": state.route_path,
        "paso": state.step_index + 1,  # 1 = primer paso, como en el overlay
        "zona": (
            {"id": state.zone.area_id, "nombre": state.zone.name, "nivel": state.zone.level}
            if state.zone and state.zone.area_id
            else None
        ),
        "zonas_conocidas": dict(sorted(state.known_names.items())),
        "personaje": {
            "nombre": state.character.name,
            "clase": state.character.character_class,
            "nivel": state.character.level,
            "actualizado": state.character.updated,
            "armas_vistas_hasta": state.character.weapons_seen,
            "en_ciudad": state.character.town_visited,
            "semilla_inicio": state.character.start_seed,
        },
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
