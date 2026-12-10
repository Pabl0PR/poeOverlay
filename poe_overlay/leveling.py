"""Nivel del personaje frente a la zona. Sin interfaz: solo datos y decisiones.

Tres cosas, todas a partir de lo que ya dice ``Client.txt``:

* **Penalización de exp.** Un monstruo da toda su exp si su nivel está a
  ``3 + nivel_del_personaje // 16`` niveles o menos del tuyo. Cada nivel que se
  sale de ese margen recorta la exp con la fórmula de ``exp_multiplier``.
* **Ritmo de la guía.** ``guia_nivel.yaml`` dice a qué nivel conviene entrar en
  cada zona; comparándolo con tu nivel sale «underlevel», «normal» u
  «overlevel». En las zonas que la guía no lista se usa el nivel mínimo sin
  penalización, que es el criterio del que salen los números de la guía.
* **Armas del vendor.** Cada tipo de arma tiene bases nuevas a ciertos niveles;
  al alcanzarlos se avisa hasta que pasas por una ciudad.

El nivel del personaje sale de las líneas «Nombre (Clase) is now level N».
"""

from __future__ import annotations

import fnmatch
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import yaml_lines as yl
from .log_parser import RE_GENERATING, LevelEvent, ZoneEvent, parse_level_up
from .log_tailer import iter_chunks_backwards
from .route import _a, _de, normalize
from .yaml_lines import Problems, YamlFileError

#: Zona donde nace todo personaje nuevo (The Riverbank).
START_AREA = "G1_1"
#: Ids de las zonas de campaña (actos e interludios). Fuera de ellas (mapas,
#: hideouts...) no tiene sentido hablar de ir por encima o por debajo de nivel.
CAMPAIGN_PATTERNS = ("g[0-9]*_*", "c_g[0-9]*_*", "p[0-9]*_*")
#: «Underlevel» si te falta al menos esto para el nivel de entrada de la guía.
UNDER_MARGIN = 1.0
#: «Overlevel» si superas al menos en esto el nivel con el que la guía sale de la zona.
OVER_MARGIN = 1.0

NO_WEAPON = "ninguna"
AUTO_WEAPON = "auto"

UNDER = "under"
NORMAL = "normal"
OVER = "over"

MAX_LEVEL = 100
_BAR_MIN_CELLS = 9
_BAR_MAX_CELLS = 13


def log_time() -> str:
    """La hora de ahora con el formato de las marcas de tiempo de Client.txt."""
    return time.strftime("%Y/%m/%d %H:%M:%S")


# ------------------------------------------------------------- penalización


def penalty_threshold(player_level: int) -> int:
    """Niveles de diferencia con el monstruo que no recortan la exp."""
    return 3 + player_level // 16


def effective_difference(player_level: int, monster_level: int) -> int:
    """Niveles que el monstruo se sale del margen sin penalización."""
    return max(0, abs(player_level - monster_level) - penalty_threshold(player_level))


def exp_multiplier(player_level: int, monster_level: int) -> float:
    """Parte de la exp base de un monstruo que recibes (1.0 = toda)."""
    diff = effective_difference(player_level, monster_level)
    if diff <= 0:
        return 1.0
    base = player_level + 5
    return (base / (base + diff ** 2.5)) ** 1.3


def full_exp_range(zone_level: int) -> tuple[int, int]:
    """Niveles de personaje (mínimo, máximo) que reciben toda la exp en una zona."""
    levels = [p for p in range(1, MAX_LEVEL + 1) if effective_difference(p, zone_level) == 0]
    if not levels:
        return zone_level, zone_level
    return levels[0], levels[-1]


def is_campaign_zone(area_id: str | None) -> bool:
    if not area_id:
        return False
    folded = area_id.casefold()
    return any(fnmatch.fnmatchcase(folded, pattern) for pattern in CAMPAIGN_PATTERNS)


def is_town(area_id: str | None) -> bool:
    """Las ciudades (donde están los vendors) acaban en ``_town``."""
    return bool(area_id) and area_id.casefold().endswith("_town")


# -------------------------------------------------------------------- guía


@dataclass(frozen=True)
class GuideZone:
    """Una zona de la guía, por id interno (admite «*» y «?») o por nombre."""

    name: str | None = None
    id_pattern: str | None = None
    level: float | None = None  # nivel recomendado al entrar
    exp: str | None = None  # "buena", "mala" o None
    note: str | None = None

    def matches(self, area_id: str | None, name: str | None) -> bool:
        if self.id_pattern is not None:
            return area_id is not None and fnmatch.fnmatchcase(normalize(area_id), normalize(self.id_pattern))
        if self.name is not None:
            return name is not None and normalize(name) == normalize(self.name)
        return False


@dataclass(frozen=True)
class GuideAct:
    name: str
    ids: str | None = None  # patrón de los ids de las zonas del acto
    end_level: float | None = None  # nivel recomendado al terminarlo
    note: str | None = None
    zones: tuple[GuideZone, ...] = ()

    def matches(self, area_id: str | None) -> bool:
        if self.ids is None or not area_id:
            return False
        return fnmatch.fnmatchcase(normalize(area_id), normalize(self.ids))


@dataclass(frozen=True)
class WeaponBase:
    level: int
    name: str
    key: bool = False  # arma en la que la guía recomienda gastar la currency
    note: str | None = None


@dataclass(frozen=True)
class WeaponType:
    key: str
    name: str
    bases: tuple[WeaponBase, ...] = ()


@dataclass
class LevelGuide:
    name: str = ""
    acts: list[GuideAct] = field(default_factory=list)
    weapons: dict[str, WeaponType] = field(default_factory=dict)
    #: clase (normalizada) -> tipo de arma, o ``NO_WEAPON`` si no usa armas marciales
    classes: dict[str, str] = field(default_factory=dict)
    path: Path | None = None

    def locate(self, area_id: str | None, name: str | None) -> tuple[GuideAct | None, GuideZone | None, float | None]:
        """Acto y zona de la guía para la zona actual, y el nivel con el que
        la guía sale de ella: el de entrada de la siguiente zona del acto o,
        si es la última, el de fin de acto."""
        for act in self.acts:
            for i, zone in enumerate(act.zones):
                if not zone.matches(area_id, name):
                    continue
                following = next((z.level for z in act.zones[i + 1:] if z.level is not None), act.end_level)
                return act, zone, following
        for act in self.acts:
            if act.matches(area_id):
                return act, None, None
        return None, None, None

    def weapon_for(self, setting: str, character_class: str | None) -> tuple[WeaponType | None, str | None]:
        """Tipo de arma a seguir y, si no se puede saber, una pista para el usuario."""
        wanted = normalize(setting or AUTO_WEAPON)
        source = self.path.name if self.path else "la guía de nivel"
        if wanted == NO_WEAPON:
            return None, None
        if wanted != AUTO_WEAPON:
            weapon = self.weapons.get(wanted)
            if weapon is None:
                kinds = ", ".join(self.weapons) or "ninguno"
                return None, f"nivel.arma: «{setting}» no está en {source} (tipos: {kinds})"
            return weapon, None
        if not character_class:
            return None, None
        key = self.classes.get(normalize(character_class))
        if key is None:
            return None, (f"No sé qué arma usa la clase «{character_class}»: añádela en «clases» de "
                          f"{source} o pon nivel.arma en config.yaml")
        if key == NO_WEAPON:
            return None, None
        return self.weapons.get(key), None


_ROOT_KEYS = ("nombre", "actos", "armas", "clases")
_ACT_KEYS = ("nombre", "ids", "fin", "nota", "zonas")
_ZONE_KEYS = ("zona", "id", "nivel", "exp", "nota")
_WEAPON_KEYS = ("nombre", "bases")
_BASE_KEYS = ("nivel", "base", "clave", "nota")
_EXP_VALUES = ("buena", "mala")


def _optional_text(items, key: str, problems: Problems, what: str) -> str | None:
    if key not in items or yl.is_null(items[key][1]):
        return None
    return yl.text(items[key][1], problems, f"«{key}» {_de(what)}")


def _optional_level(items, key: str, problems: Problems, what: str) -> float | None:
    if key not in items or yl.is_null(items[key][1]):
        return None
    return yl.number(items[key][1], problems, f"«{key}» {_de(what)}", minimum=1, maximum=MAX_LEVEL)


def _parse_zone(node, problems: Problems, what: str) -> GuideZone | None:
    items = yl.mapping(node, problems, what, allowed=_ZONE_KEYS)
    if items is None:
        return None
    name = _optional_text(items, "zona", problems, what)
    id_pattern = _optional_text(items, "id", problems, what)
    if "zona" not in items and "id" not in items:
        if not items.guessed & {"zona", "id"}:
            problems.add(node, f"{_a(what)} le falta la zona: pon «zona:» (nombre visible) o «id:» (id interno)")
        return None
    level = _optional_level(items, "nivel", problems, what)
    exp = _optional_text(items, "exp", problems, what)
    if exp is not None:
        exp = normalize(exp)
        if exp not in _EXP_VALUES:
            problems.add(items["exp"][1], f"«exp» {_de(what)} debe ser «buena» o «mala»")
            exp = None
    note = _optional_text(items, "nota", problems, what)
    if name is None and id_pattern is None:
        return None
    return GuideZone(name=name, id_pattern=id_pattern, level=level, exp=exp, note=note)


def _parse_act(node, problems: Problems, number: int) -> GuideAct | None:
    what = f"el acto {number}"
    items = yl.mapping(node, problems, what, allowed=_ACT_KEYS)
    if items is None:
        return None
    name = _optional_text(items, "nombre", problems, what) or f"Acto {number}"
    zones: list[GuideZone] = []
    if "zonas" in items and not yl.is_null(items["zonas"][1]):
        nodes = yl.sequence(items["zonas"][1], problems, f"«zonas» de «{name}»")
        for i, zone_node in enumerate(nodes or [], start=1):
            zone = _parse_zone(zone_node, problems, f"la zona {i} de «{name}»")
            if zone is not None:
                zones.append(zone)
    return GuideAct(
        name=name,
        ids=_optional_text(items, "ids", problems, what),
        end_level=_optional_level(items, "fin", problems, what),
        note=_optional_text(items, "nota", problems, what),
        zones=tuple(zones),
    )


def _parse_weapon(key: str, node, problems: Problems) -> WeaponType | None:
    what = f"el arma «{key}»"
    items = yl.mapping(node, problems, what, allowed=_WEAPON_KEYS)
    if items is None:
        return None
    name = _optional_text(items, "nombre", problems, what) or key
    bases: list[WeaponBase] = []
    if "bases" not in items:
        if "bases" not in items.guessed:
            problems.add(node, f"{_a(what)} le falta la lista «bases»")
    else:
        nodes = yl.sequence(items["bases"][1], problems, f"«bases» {_de(what)}")
        for i, base_node in enumerate(nodes or [], start=1):
            base_what = f"la base {i} {_de(what)}"
            fields = yl.mapping(base_node, problems, base_what, allowed=_BASE_KEYS)
            if fields is None:
                continue
            level = base_name = None
            if "nivel" not in fields:
                if "nivel" not in fields.guessed:
                    problems.add(base_node, f"a {base_what} le falta «nivel»")
            else:
                level = yl.integer(fields["nivel"][1], problems, f"«nivel» de {base_what}", minimum=1, maximum=MAX_LEVEL)
            if "base" not in fields:
                if "base" not in fields.guessed:
                    problems.add(base_node, f"a {base_what} le falta «base» (el nombre del arma)")
            else:
                base_name = yl.text(fields["base"][1], problems, f"«base» de {base_what}")
            key_weapon = False
            if "clave" in fields:
                key_weapon = bool(yl.boolean(fields["clave"][1], problems, f"«clave» de {base_what}"))
            note = _optional_text(fields, "nota", problems, base_what)
            if level is not None and base_name is not None:
                bases.append(WeaponBase(level=level, name=base_name, key=key_weapon, note=note))
    bases.sort(key=lambda base: base.level)
    return WeaponType(key=key, name=name, bases=tuple(bases))


def parse_level_guide(text: str, source: str = "") -> LevelGuide:
    """Convierte el YAML de la guía de nivel. Lanza ``YamlFileError`` con la
    línea y el motivo de cada problema."""
    root = yl.compose(text, source)
    problems = Problems()
    if root is None or yl.is_null(root):
        raise YamlFileError([yl.Problem(1, "el archivo está vacío: faltan «actos» y «armas»")], source)
    top = yl.mapping(root, problems, "la guía de nivel", allowed=_ROOT_KEYS)
    if top is None:
        raise YamlFileError(problems.items, source)

    guide = LevelGuide()
    if "nombre" in top and not yl.is_null(top["nombre"][1]):
        guide.name = yl.text(top["nombre"][1], problems, "«nombre»") or ""

    if "actos" in top and not yl.is_null(top["actos"][1]):
        nodes = yl.sequence(top["actos"][1], problems, "«actos»")
        for number, node in enumerate(nodes or [], start=1):
            act = _parse_act(node, problems, number)
            if act is not None:
                guide.acts.append(act)

    if "armas" in top and not yl.is_null(top["armas"][1]):
        items = yl.mapping(top["armas"][1], problems, "«armas»") or {}
        for key, (key_node, node) in items.items():
            folded = normalize(key)
            if folded in (NO_WEAPON, AUTO_WEAPON):
                problems.add(key_node, f"«{key}» no vale como tipo de arma: es una palabra reservada")
                continue
            weapon = _parse_weapon(key, node, problems)
            if weapon is not None:
                guide.weapons[folded] = weapon

    if "clases" in top and not yl.is_null(top["clases"][1]):
        items = yl.mapping(top["clases"][1], problems, "«clases»") or {}
        for character_class, (_, node) in items.items():
            value = yl.text(node, problems, f"«clases.{character_class}»")
            if value is None:
                continue
            weapon_key = normalize(value)
            if weapon_key != NO_WEAPON and weapon_key not in guide.weapons:
                kinds = ", ".join((*guide.weapons, NO_WEAPON))
                problems.add(node, f"«clases.{character_class}»: no hay ningún arma «{value}» en «armas» (valen: {kinds})")
                continue
            guide.classes[normalize(character_class)] = weapon_key

    if problems:
        problems.items.sort(key=lambda p: p.line or 0)
        raise YamlFileError(problems.items, source)
    return guide


def load_level_guide(path: str | os.PathLike) -> LevelGuide:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise YamlFileError([yl.Problem(None, "no existe el archivo")], path.name) from None
    except UnicodeDecodeError:
        raise YamlFileError([yl.Problem(None, "no está en UTF-8: guárdalo con codificación UTF-8")], path.name) from None
    except OSError as exc:
        raise YamlFileError([yl.Problem(None, f"no se puede leer: {exc}")], path.name) from None
    guide = parse_level_guide(text, path.name)
    guide.path = path
    return guide


# --------------------------------------------------------------- personaje


@dataclass
class Character:
    name: str | None = None
    character_class: str | None = None
    level: int | None = None
    #: Marca de tiempo (formato del log) del último cambio de nivel aplicado.
    updated: str | None = None
    #: Los avisos de armas de bases hasta este nivel ya están atendidos.
    weapons_seen: int = 0
    #: Has entrado en una ciudad y aún no has salido de ella.
    town_visited: bool = False
    #: Semilla de The Riverbank con la que se creó (distingue un personaje
    #: nuevo de una reentrada tras morir).
    start_seed: int | None = None


class CharacterTracker:
    """Sigue el nivel del personaje con el que se juega.

    Pensado para jugar en solitario: el personaje activo es el último que sube
    de nivel, y entrar en una instancia nueva de The Riverbank es crear uno.
    """

    def __init__(self, character: Character | None = None) -> None:
        self.character = character or Character()

    def on_level_up(self, event: LevelEvent) -> bool:
        """Aplica una subida de nivel. Devuelve True si cambia algo."""
        c = self.character
        before = (c.name, c.character_class, c.level)
        if c.name != event.name and (c.name is not None or c.level is None):
            # Otro personaje (o el primero que se ve): no hay avisos pendientes
            # de niveles que no se le han visto subir.
            c.weapons_seen = event.level - 1
            c.town_visited = False
            c.start_seed = None
        c.name = event.name
        c.character_class = event.character_class
        c.level = event.level
        c.updated = event.timestamp or log_time()
        return before != (c.name, c.character_class, c.level)

    def on_zone(self, event: ZoneEvent) -> bool:
        """Aplica una entrada a una zona. Devuelve True si cambia algo."""
        c = self.character
        if (event.area_id == START_AREA and event.level == 1 and event.seed is not None
                and event.seed != c.start_seed):
            self.character = Character(
                level=1, updated=event.timestamp or log_time(), weapons_seen=1, start_seed=event.seed,
            )
            return True
        if is_town(event.area_id):
            if not c.town_visited:
                c.town_visited = True
                return True
            return False
        if c.town_visited:
            # Sales de la ciudad: los avisos de armas hasta tu nivel ya están vistos.
            c.town_visited = False
            if c.level is not None:
                c.weapons_seen = max(c.weapons_seen, c.level)
            return True
        return False

    def adjust(self, delta: int) -> bool:
        """Corrección a mano del nivel (por si el log no lo ha dicho aún)."""
        c = self.character
        level = min(MAX_LEVEL, max(1, (c.level if c.level is not None else 1) + delta))
        if level == c.level:
            return False
        if c.level is None:
            c.weapons_seen = level - 1
        c.level = level
        c.updated = log_time()
        return True


#: Textos que llevan las únicas líneas que interesan al buscar hacia atrás:
#: los mensajes del sistema (entre ellos las subidas de nivel) y la entrada a
#: The Riverbank. Buscar texto fijo es lo que permite repasar un log de cientos
#: de megas en un momento.
_NEEDLES = (b"] : ", f'Generating level 1 area "{START_AREA}"'.encode())


def _candidate_lines_backwards(chunk: bytes):
    """Líneas del trozo que contienen alguno de ``_NEEDLES``, de la última a la primera."""
    found = [chunk.rfind(needle) for needle in _NEEDLES]
    while True:
        pos = max(found)
        if pos < 0:
            return
        start = chunk.rfind(b"\n", 0, pos) + 1
        stop = chunk.find(b"\n", pos)
        yield chunk[start:len(chunk) if stop < 0 else stop]
        for i, needle in enumerate(_NEEDLES):
            if found[i] >= start:
                found[i] = chunk.rfind(needle, 0, start)


def find_last_character_event(path: str | os.PathLike) -> LevelEvent | ZoneEvent | None:
    """Lo último que dice el log sobre el personaje: su última subida de nivel
    o, si es posterior, la entrada a The Riverbank de un personaje nuevo.
    Se busca desde el final del archivo y se para en el primer acierto."""
    for chunk in iter_chunks_backwards(path):
        for raw in _candidate_lines_backwards(chunk):
            line = raw.rstrip(b"\r").decode("utf-8", errors="replace")
            level_up = parse_level_up(line)
            if level_up is not None:
                return level_up
            m = RE_GENERATING.match(line)
            if m is not None and m["area"] == START_AREA and int(m["level"]) == 1:
                return ZoneEvent(area_id=m["area"], level=1, seed=int(m["seed"]), timestamp=m["ts"])
    return None


def catch_up(tracker: CharacterTracker, event: LevelEvent | ZoneEvent | None) -> bool:
    """Al arrancar: pone al día el personaje guardado con lo último del log,
    si es más reciente que lo que ya se sabía. Devuelve True si cambia algo."""
    if event is None:
        return False
    known = tracker.character.updated
    if known is not None and event.timestamp is not None and event.timestamp <= known:
        return False
    if isinstance(event, LevelEvent):
        return tracker.on_level_up(event)
    return tracker.on_zone(event)


# ------------------------------------------------------------------- vista


@dataclass(frozen=True)
class BarCell:
    level: int
    multiplier: float  # exp que recibiría un personaje de ese nivel en la zona


@dataclass
class LevelView:
    """Todo lo que la ventana de nivel necesita pintar."""

    level: int | None = None
    character_class: str | None = None
    zone_level: int | None = None
    status: str | None = None  # UNDER, NORMAL, OVER o None (sin veredicto)
    diff: float = 0.0  # niveles que faltan (negativo) o sobran (positivo)
    entry_level: float | None = None  # nivel de referencia al entrar en la zona
    exit_level: float | None = None  # nivel de referencia al salir
    from_guide: bool = False  # la referencia viene de la guía (si no, del margen de exp)
    multiplier: float | None = None  # exp que recibes ahora en la zona
    full_exp: tuple[int, int] | None = None  # niveles (mín, máx) sin penalización en la zona
    exp: str | None = None  # "buena" / "mala"
    zone_note: str | None = None
    act_name: str | None = None
    act_end: float | None = None
    act_note: str | None = None
    weapon_name: str | None = None
    weapon_new: WeaponBase | None = None
    weapon_next: WeaponBase | None = None
    weapon_hint: str | None = None
    cells: list[BarCell] = field(default_factory=list)


def _bar_cells(level: int, zone_level: int, entry: float, exit_level: float) -> list[BarCell]:
    low_full, _ = full_exp_range(zone_level)
    entry_floor, exit_ceil = math.floor(entry), math.ceil(exit_level)
    low = min(level, entry_floor, low_full) - 1
    high = max(level, exit_ceil, low_full + 1) + 2
    if high - low + 1 > _BAR_MAX_CELLS:
        # El personaje queda lejos de la zona: la barra se centra en la referencia.
        low = entry_floor - 3
        high = low + _BAR_MAX_CELLS - 1
    while high - low + 1 < _BAR_MIN_CELLS:
        high += 1
    if low < 1:
        low, high = 1, high + (1 - low)
    high = min(high, MAX_LEVEL)
    return [BarCell(p, exp_multiplier(p, zone_level)) for p in range(low, high + 1)]


def build_level_view(
    character: Character,
    zone,
    guide: LevelGuide | None,
    *,
    weapon: str = AUTO_WEAPON,
    neutral: bool = False,
) -> LevelView:
    """Compara el personaje con la zona actual (``zone``: lo que haya en
    ``RouteTracker.zone``, o None). ``neutral``: la zona es ciudad u hideout."""
    level = character.level
    view = LevelView(level=level, character_class=character.character_class)
    area_id = zone.area_id if zone else None
    zone_name = zone.name if zone else None
    zone_level = zone.level if zone else None

    act = guide_zone = following = None
    if guide is not None:
        act, guide_zone, following = guide.locate(area_id, zone_name)
    if act is not None:
        view.act_name, view.act_end, view.act_note = act.name, act.end_level, act.note

    fights = zone_level is not None and not neutral and (guide_zone is not None or is_campaign_zone(area_id))
    if fights:
        view.zone_level = zone_level
        view.full_exp = full_exp_range(zone_level)
        if guide_zone is not None:
            view.exp, view.zone_note = guide_zone.exp, guide_zone.note
    if fights and level is not None:
        if guide_zone is not None and guide_zone.level is not None:
            entry = guide_zone.level
            exit_level = max(entry, following if following is not None else entry + 1)
            view.from_guide = True
        else:
            entry = float(view.full_exp[0])
            exit_level = entry + 1
        view.entry_level, view.exit_level = entry, exit_level
        view.multiplier = exp_multiplier(level, zone_level)
        if entry - level >= UNDER_MARGIN:
            view.status, view.diff = UNDER, level - entry
        elif level - exit_level >= OVER_MARGIN:
            view.status, view.diff = OVER, level - exit_level
        else:
            view.status = NORMAL
        view.cells = _bar_cells(level, zone_level, entry, exit_level)

    if guide is not None:
        weapon_type, view.weapon_hint = guide.weapon_for(weapon, character.character_class)
        if weapon_type is not None and level is not None:
            view.weapon_name = weapon_type.name
            reached = [base for base in weapon_type.bases if base.level <= level]
            if reached and reached[-1].level > character.weapons_seen:
                view.weapon_new = reached[-1]
            view.weapon_next = next((base for base in weapon_type.bases if base.level > level), None)
    return view
