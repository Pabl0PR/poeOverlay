"""Lista las zonas que aparecen en un Client.txt (id interno, nombre y nivel).

Sirve para escribir la ruta: te dice cómo se llama exactamente cada zona en tu
juego y cuál es su id interno. Solo lee el archivo; no muestra nada de chat.

    python tools\\zonas_del_log.py                 # zonas distintas, del Client.txt de config.yaml
    python tools\\zonas_del_log.py --ultimas 30    # los últimos 30 cambios de zona, en orden
    python tools\\zonas_del_log.py otro\\Client.txt
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from poe_overlay.config import base_dir, load_config  # noqa: E402
from poe_overlay.log_parser import ZoneEvent, ZoneParser  # noqa: E402
from poe_overlay.yaml_lines import YamlFileError  # noqa: E402


def scan(path: Path) -> list[ZoneEvent]:
    """Todos los cambios de zona del archivo, en orden."""
    parser = ZoneParser()
    events: list[ZoneEvent] = []
    with open(path, "rb") as fh:
        for raw in fh:
            if b"Generating level " not in raw and b"[SCENE] Set Source [" not in raw:
                continue
            line = raw.rstrip(b"\r\n").decode("utf-8", errors="replace")
            events.extend(parser.feed(line))
    last = parser.flush()
    if last is not None:
        events.append(last)
    return events


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Lista las zonas que aparecen en un Client.txt (solo lectura).")
    parser.add_argument("archivo", nargs="?", help="Client.txt a leer (por defecto, el de config.yaml)")
    parser.add_argument("--ultimas", type=int, metavar="N", help="mostrar los últimos N cambios de zona en orden")
    args = parser.parse_args(argv)

    if args.archivo:
        path = Path(args.archivo)
    else:
        try:
            path = load_config(base_dir() / "config.yaml").client_txt
        except YamlFileError as exc:
            print(exc.describe(), file=sys.stderr)
            return 2
    try:
        events = scan(path)
    except OSError as exc:
        print(f"No se puede leer {path}: {exc}", file=sys.stderr)
        return 2

    if not events:
        print("No hay ningún cambio de zona en el archivo.")
        return 0

    if args.ultimas:
        print(f"{'hora':<20} {'id interno':<22} {'nivel':>5}  nombre")
        for event in events[-args.ultimas:]:
            print(f"{event.timestamp or '':<20} {event.area_id:<22} {event.level or '':>5}  {event.name or '(sin nombre)'}")
        return 0

    # Zonas distintas, por orden de primera aparición.
    seen: dict[tuple[str, str | None], list] = {}
    for event in events:
        entry = seen.setdefault((event.area_id, event.name), [event.level, 0])
        entry[1] += 1
    print(f"{'id interno':<22} {'nivel':>5} {'veces':>6}  nombre")
    for (area_id, name), (level, count) in seen.items():
        print(f"{area_id:<22} {level or '':>5} {count:>6}  {name or '(sin nombre)'}")
    print(f"\n{len(events)} cambios de zona, {len(seen)} zonas distintas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
