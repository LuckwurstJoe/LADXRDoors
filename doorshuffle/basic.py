"""Sidescrollers und Dropdowns bei Door Shuffle "Basic".

Die Räume bleiben in ihrem Dungeon und an ihrer Rasterposition. Nur die festen Verbindungen ändern sich, immer innerhalb des Dungeons:
- sidescrollers (sidescroll.py): "dungeon" = die 2D-Sektionen unter den Treppen tauschen, "mixed" = jede Treppe kann über jede
  Sektion zu jeder anderen Treppe führen. D1 hat nur ein Treppenpaar, der Farb-Dungeon keins. D3 hat drei Paare, aber nur
  eine Sektion: Zwei der neuen Paare führen direkt von Treppe zu Treppe.
  D7 hat keine Sektionen, bei "mixed" werden seine fünf direkten Treppen untereinander neu verbunden.
  "none" = wie "mixed", aber ganz ohne Sektionen: alle Treppen führen direkt zu einer anderen.
- dropdowns (dropdown.py): Die Löcher von D7 2F landen an zufälligen Stellen in D7 1F und 2F, die Löcher im D1-Bossraum führen bei
  jedem Boss in den 2D-Verbinder (nicht bei "none", dort sind sie normale Gruben). Sind auch die Treppen gemischt, kommt der an einer beliebigen anderen Treppe von D1 heraus.

Sind beide Optionen "vanilla", wird dieses Modul nicht benutzt (worldSetup.py).
"""
from types import SimpleNamespace

from . import layout as L
from . import bossdoor, dropdown, sidescroll
from .full import PRE_RENAME

TRIES = 200     # so oft neue Ziele für Treppen und Löcher würfeln ...
ATTEMPTS_D7 = 10   # D7 rechnet am längsten: bald neue Treppenpaare und Löcher
ATTEMPTS = 150  # ... und je Mal so viele Layouts versuchen


def base_data(plan, dropdowns, instruments):
    """Dungeon -> Daten, noch ohne die Ziele der gemischten Treppen ("mixed") und Löcher"""
    sources = dict(L.DATA) if plan.mode == "vanilla" else plan.sources()
    connector = plan.with_connector
    out = bossdoor.split_sources(sources, connector, instruments)
    return dropdown.split_sources(out, connector) if dropdowns else out


def finish(data, dungeon, pairs=(), connector=None, holes=(), boss_holes=False):
    """Kopie der Daten mit den gewürfelten Zielen. pairs: wie SidescrollPlan.pairs, connector: Treppe des Verbinders unter dem
    D1-Bossraum, holes: Liste von dropdown.Hole"""
    out = SimpleNamespace(**{k: v for k, v in vars(data).items() if not k.startswith("_")})
    links = list(data.FIXED_LINKS)
    for _, a, b, sec in pairs:
        links.append((_stair(*a), _stair(*b), sec.l_to_r, sec.r_to_l))
    out.HOLES = list(holes)
    out.SQ_AREAS = sorted({h.target[:2] for h in holes})
    if connector is not None:
        links.append((("bossweg", "basement"), _stair(*connector), None, None))
        out.SQ_AREAS.append(("bossweg", "basement"))
    if dungeon == 1 and boss_holes:
        out.BOSS_HOLES = True
    out.FIXED_LINKS = links + dropdown.links(holes)
    return out


def _stair(sec, end):
    """Bereich einer Treppe. Treppen im Boss-Vorraum: Der ist eine eigene Einheit (bossdoor.split_sources)"""
    unit, area = sec.stair_l if end == "L" else sec.stair_r
    return PRE_RENAME.get((sec.dungeon, unit, area), unit), area


def _pair(rnd, plan, dungeon):
    """"mixed": Treppen dieses Dungeons zu Paaren verbinden, jedes Paar bekommt eine Sektion oder ist direkt (D3). Die erste führt ins
    linke Ende."""
    secs = [sec for sec in plan.pool() if sec.dungeon == dungeon] + plan.direct_of(dungeon)
    ends = [(sec, end) for sec in secs for end in "LR"]
    connector = None
    if dungeon == 1 and plan.with_connector:   # Leiter des Verbinders: an irgendeine Treppe außer seiner eigenen (10B), die dafür mitgemischt wird
        connector = ends.pop(rnd.randrange(len(ends)))
        ends.append((sidescroll.CONNECTOR, "R"))
    rnd.shuffle(ends)
    rnd.shuffle(secs)
    return [(dungeon, ends[2 * i], ends[2 * i + 1], sec) for i, sec in enumerate(secs)], connector


def generate(rnd, plan, dropdowns, instruments):
    """{Dungeon: DoorLayout}; trägt bei "mixed" die Treppenpaare in plan ein"""
    mixed = plan.free_stairs
    plan.with_connector = plan.mode == "mixed" and dropdowns
    result = {}
    for d, data in base_data(plan, dropdowns, instruments).items():
        for attempt in range(TRIES):
            if d == 7 and mixed and attempt:   # auch die Treppenpaare neu würfeln
                plan.stairs7 = sidescroll.pair_stairs(rnd)
                data = base_data(plan, dropdowns, instruments)[7]
            pairs, connector = _pair(rnd, plan, d) if mixed else ([], None)
            holes = dropdown.assign(rnd, d, data.UNITS, data.UNITS, lambda src, un: un) if d == 7 and dropdowns else []
            try:
                lay = L.generate_data(rnd, finish(data, d, pairs, connector, holes, dropdowns and plan.mode != "none"), d,
                                      attempts=ATTEMPTS_D7 if d == 7 else ATTEMPTS)
            except L.DoorShuffleFailed:
                continue
            break
        else:
            raise L.DoorShuffleFailed(f"Kein gültiges Layout für D{d} gefunden")
        plan.pairs += pairs
        if connector is not None:
            plan.connector = connector
        result[d] = lay
    return result


def from_rom(rom, instruments):
    """(Plan, {Dungeon: Daten}) einer fertigen Basic-ROM mit diesen Optionen, sonst None"""
    mode = {v: k for k, v in sidescroll.ROM_MODE.items()}.get(rom.banks[0x37][sidescroll.ROM_FLAG])
    if mode is None:
        return None
    dropdowns = dropdown.in_rom(rom)
    plan = sidescroll.from_rom(rom, mode, dropdowns)
    holes = dropdown.from_rom(rom) if dropdowns else []
    out = {}
    for d, data in base_data(plan, dropdowns, instruments).items():
        pairs = [p for p in plan.pairs if p[0] == d]
        out[d] = finish(data, d, pairs, plan.connector if d == 1 else None, holes if d == 7 else (), dropdowns and plan.mode != "none")
    return plan, out
