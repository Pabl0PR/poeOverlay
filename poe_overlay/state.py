"""Progreso guardado en disco (JSON) para retomarlo tras cerrar."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .tracker import Zone


@dataclass
class State:
    route_path: str = ""  # ruta a la que pertenece el paso guardado
    step_index: int = 0
    zone: Zone | None = None
    known_names: dict[str, str] = field(default_factory=dict)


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
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
