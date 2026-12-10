"""Simulador de Client.txt para probar el overlay sin abrir el juego.

Escribe en un Client.txt DE PRUEBA líneas con el mismo formato que el juego.
Nunca escribe en el Client.txt real: se niega si la ruta parece la del juego.

Uso (dos terminales):

    python tools\\simulador.py                 # modo interactivo
    python tools\\simulador.py --demo          # reproduce una sesión real, paso a paso

    python -m poe_overlay --client-txt pruebas\\Client.txt --siempre-visible
"""

from __future__ import annotations

import argparse
import sys
import time
import zlib
from pathlib import Path

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "pruebas" / "Client.txt"

# Zonas vistas en el log real: id interno, nombre visible, nivel.
ZONES = [
    ("G1_1", "The Riverbank", 1),
    ("G1_town", "Clearfell Encampment", 15),
    ("G1_2", "Clearfell", 2),
    ("G1_4", "The Grelwood", 4),
    ("G1_5", "The Red Vale", 5),
    ("G1_6", "The Grim Tangle", 6),
    ("G1_7", "Cemetery of the Eternals", 7),
    ("G1_9", "Tomb of the Consort", 8),
    ("G1_8", "Mausoleum of the Praetor", 9),
    ("G1_11", "Hunting Grounds", 10),
    ("G2_town", "The Ardura Caravan", 32),
    ("G2_1", "Vastiri Outskirts", 16),
    ("G2_3", "The Halani Gates", 20),
    ("G2_4_3", "Buried Shrines", 23),
    ("HideoutCanal", "Canal Hideout", 65),
    ("G3_5", "Chimeral Wetlands", 36),
]
BY_ID = {zone[0]: zone for zone in ZONES}

# Orden de zonas de una sesión real (con reentradas, vueltas a la ciudad y revisitas).
DEMO = [
    "G1_1", "G1_town", "G1_2", "G1_2", "G1_4", "G1_4", "G1_5", "G1_town", "G1_4",
    "G1_town", "G1_4", "G1_6", "G1_7", "G1_9", "G1_7", "G1_8", "G1_7", "G1_7",
    "G1_town", "G1_7", "G1_11",
]

_FORBIDDEN = ("path of exile", "steamapps", "grinding gear games")


class RealLogError(Exception):
    pass


class LogWriter:
    """Añade líneas con el formato del Client.txt de PoE2 (CRLF, UTF-8)."""

    def __init__(self, path: Path, pid: int = 20792) -> None:
        resolved = Path(path).resolve()
        lowered = str(resolved).lower()
        if any(word in lowered for word in _FORBIDDEN):
            raise RealLogError(
                f"«{resolved}» parece el Client.txt real del juego. "
                f"El simulador solo escribe en archivos de prueba."
            )
        self.path = resolved
        self.pid = pid
        self._t0 = time.monotonic()
        self._seeds: dict[str, int] = {}
        self._characters = 0
        self.current: tuple[str, str, int] | None = None
        #: Personaje de prueba: nombre, clase y nivel (para las subidas de nivel).
        self.character = ["Simulado", "Monk", 1]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    def _line(self, level: str, code: str, message: str) -> str:
        ms = 6_000_000 + int((time.monotonic() - self._t0) * 1000)
        return f"{time.strftime('%Y/%m/%d %H:%M:%S')} {ms} {code} [{level} Client {self.pid}] {message}"

    def write(self, *lines: str) -> None:
        with open(self.path, "ab") as fh:
            for line in lines:
                fh.write(line.encode("utf-8") + b"\r\n")

    def _seed(self, area_id: str) -> int:
        if area_id.lower().endswith("_town") or area_id.lower().startswith("hideout"):
            return 1
        return self._seeds.setdefault(area_id, 1_000_000_000 + (zlib.crc32(area_id.encode()) & 0x3FFFFFFF))

    def generating(self, area_id: str, level: int) -> str:
        return self._line("DEBUG", "2caa22f9", f'Generating level {level} area "{area_id}" with seed {self._seed(area_id)}')

    def scene(self, name: str) -> str:
        return self._line("INFO", "7fbd1225", f"[SCENE] Set Source [{name}]")

    def enter(self, area_id: str, name: str | None, level: int) -> None:
        """Entrada normal a una zona: Generating, (null), nombre."""
        lines = [self.generating(area_id, level), self.scene("(null)")]
        if name:
            lines.append(self.scene(name))
        self.write(*lines)
        self.current = (area_id, name or "", level)

    def login(self, area_id: str, name: str, level: int) -> None:
        """Pantalla de personajes y entrada: (null), (unknown), (null), Generating, nombre."""
        self.write(self.scene("(null)"), self.scene("(unknown)"))
        self.write(self.scene("(null)"), self.generating(area_id, level), self.scene(name))
        self.current = (area_id, name, level)

    def world_map(self, act: str = "Act 1") -> None:
        """Un [SCENE] que no es zona, como el que sale al abrir el mapa."""
        self.write(self.scene(act))

    def chat(self, text: str) -> None:
        self.write(self._line("INFO", "3ef2336d", f"#Simulador: {text}"))

    def level_up(self, level: int | None = None, name: str | None = None, character_class: str | None = None) -> int:
        """Subida de nivel del personaje de prueba (al nivel indicado o al siguiente)."""
        if name:
            self.character[0] = name
        if character_class:
            self.character[1] = character_class
        self.character[2] = level if level is not None else self.character[2] + 1
        name, character_class, level = self.character
        self.write(self._line("INFO", "3ef2336d", f": {name} ({character_class}) is now level {level}"))
        return level

    def new_character(self, character_class: str = "Monk") -> None:
        """Personaje nuevo: una instancia nueva de The Riverbank (otra semilla), a nivel 1."""
        self._characters += 1
        self.character = [f"Simulado{self._characters}", character_class, 1]
        self._seeds["G1_1"] = 2_000_000_000 + self._characters
        self.enter(*BY_ID["G1_1"])

    def truncate(self) -> None:
        with open(self.path, "wb"):
            pass


HELP = """Comandos:
  <número>               entrar en esa zona de la lista
  z <id> <nivel> <nombre>  entrar en una zona cualquiera, p. ej.:  z G2_1 16 Vastiri Outskirts
  r                      reentrar en la zona actual (como al morir)
  c                      ir a la ciudad (G1_town)
  login                  pantalla de personajes y volver a entrar en la zona actual
  mapa                   escribe un «[SCENE] Set Source [Act 1]» (no es una zona)
  sin-nombre <id> <nivel>  zona cuyo nombre no llega (el overlay sigue con el id a los 3 s)
  chat <texto>           línea de chat (no debe afectar al overlay)
  nivel [n]              el personaje sube de nivel (al siguiente, o al nivel n)
  nuevo [clase]          personaje nuevo en The Riverbank, a nivel 1 (clase: Monk, Ranger...)
  truncar                vacía el archivo, como si se hubiera borrado el log
  lista                  vuelve a mostrar las zonas
  q                      salir"""


def _print_zones() -> None:
    for i, (area_id, name, level) in enumerate(ZONES, start=1):
        print(f"  {i:>2}. {name}  ({area_id}, nv {level})")


def interactive(writer: LogWriter) -> None:
    print(f"Escribiendo en: {writer.path}\n")
    _print_zones()
    print("\n" + HELP + "\n")
    while True:
        try:
            raw = input("simulador> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not raw:
            continue
        command, _, rest = raw.partition(" ")
        rest = rest.strip()
        if command in ("q", "salir"):
            return
        if command.isdigit() and 1 <= int(command) <= len(ZONES):
            writer.enter(*ZONES[int(command) - 1])
        elif command == "z":
            parts = rest.split(maxsplit=2)
            if len(parts) < 3 or not parts[1].isdigit():
                print("Uso: z <id> <nivel> <nombre>")
                continue
            writer.enter(parts[0], parts[2], int(parts[1]))
        elif command == "r":
            if writer.current is None:
                print("Aún no has entrado en ninguna zona.")
                continue
            writer.enter(*writer.current)
        elif command == "c":
            writer.enter(*BY_ID["G1_town"])
        elif command == "login":
            writer.login(*(writer.current or ZONES[0]))
        elif command == "mapa":
            writer.world_map()
        elif command == "sin-nombre":
            parts = rest.split()
            if len(parts) != 2 or not parts[1].isdigit():
                print("Uso: sin-nombre <id> <nivel>")
                continue
            writer.enter(parts[0], None, int(parts[1]))
        elif command == "chat":
            writer.chat(rest or "hola")
        elif command == "nivel":
            if rest and not rest.isdigit():
                print("Uso: nivel [n]")
                continue
            level = writer.level_up(int(rest) if rest else None)
            print(f"  -> {writer.character[0]} ({writer.character[1]}) sube a nivel {level}")
            continue
        elif command == "nuevo":
            writer.new_character(rest or "Monk")
        elif command == "truncar":
            writer.truncate()
        elif command in ("lista", "?", "ayuda"):
            _print_zones()
            print(HELP)
            continue
        else:
            print("No entiendo ese comando. Escribe «ayuda».")
            continue
        if writer.current and command not in ("chat", "mapa", "truncar"):
            area_id, name, level = writer.current
            print(f"  -> {name or '(sin nombre)'} ({area_id}, nv {level})")
        else:
            print("  -> escrito")


def demo(writer: LogWriter, pause: float) -> None:
    print(f"Escribiendo en: {writer.path}")
    print(f"Demo: {len(DEMO)} cambios de zona, uno cada {pause:g} s (Ctrl+C para parar)\n")
    first = True
    for area_id in DEMO:
        zone = BY_ID[area_id]
        if first:
            writer.login(*zone)
            first = False
        else:
            if area_id != "G1_town" and writer.current and writer.current[0] == "G1_town":
                writer.world_map()  # como al viajar desde el mapa
            writer.enter(*zone)
        print(f"  -> {zone[1]} ({zone[0]}, nv {zone[2]})", flush=True)
        time.sleep(pause)
    print("\nFin de la demo.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Simulador de Client.txt para probar el overlay.")
    parser.add_argument("--archivo", default=str(DEFAULT_FILE),
                        help=f"Client.txt de prueba donde escribir (por defecto: {DEFAULT_FILE})")
    parser.add_argument("--demo", action="store_true", help="reproduce una sesión real sin preguntar nada")
    parser.add_argument("--pausa", type=float, default=2.0, help="segundos entre zonas en --demo (por defecto 2)")
    args = parser.parse_args(argv)
    try:
        writer = LogWriter(Path(args.archivo))
    except RealLogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    try:
        if args.demo:
            demo(writer, args.pausa)
        else:
            interactive(writer)
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
