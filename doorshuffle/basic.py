"""Sidescrollers und Dropdowns bei Door Shuffle "Basic".

Die Räume bleiben in ihrem Dungeon und an ihrer Rasterposition. Nur die festen Verbindungen ändern sich, immer innerhalb des Dungeons:
- sidescrollers (sidescroll.py): "dungeon" = die 2D-Sektionen unter den Treppen tauschen, "mixed" = jede Treppe kann über jede
  Sektion zu jeder anderen Treppe führen. D1 und D3 haben nur ein Treppenpaar, der Farb-Dungeon keins.
  D7 hat keine Sektionen, bei "mixed" werden seine fünf direkten Treppen untereinander neu verbunden.
- dropdowns (dropdown.py): Die Löcher von D7 2F landen an zufälligen Stellen in D7 1F und 2F, die Löcher im D1-Bossraum führen bei
  jedem Boss in den 2D-Verbinder. Sind auch die Treppen gemischt, kommt der an einer beliebigen anderen Treppe von D1 heraus.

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
    connector = dropdowns and plan.mode == "mixed"
    out = bossdoor.split_sources(sources, connector, instruments)
    return dropdown.split_sources(out, connector) if dropdowns else out


def finish(data, dungeon, pairs=(), connector=None, holes=(), dropdowns=False):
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
    if dungeon == 1 and dropdowns:
        out.BOSS_HOLES = True
    out.FIXED_LINKS = links + dropdown.links(holes)
    return out


def _stair(sec, end):
    """Bereich einer Treppe. Treppen im Boss-Vorraum: Der ist eine eigene Einheit (bossdoor.split_sources)"""
    unit, area = sec.stair_l if end == "L" else sec.stair_r
    return PRE_RENAME.get((sec.dungeon, unit, area), unit), area


def _pair(rnd, dungeon, with_connector):
    """"mixed": Treppen dieses Dungeons zu Paaren verbinden, jedes Paar bekommt eine Sektion. Die erste führt ins linke Ende."""
    secs = list(sidescroll.SECTIONS.get(dungeon, ()))
    ends = [(sec, end) for sec in secs for end in "LR"]
    connector = None
    if with_connector:   # Leiter des Verbinders: an irgendeine Treppe außer seiner eigenen (10B), die dafür mitgemischt wird
        connector = ends.pop(rnd.randrange(len(ends)))
        ends.append((sidescroll.CONNECTOR, "R"))
    rnd.shuffle(ends)
    rnd.shuffle(secs)
    return [(dungeon, ends[2 * i], ends[2 * i + 1], sec) for i, sec in enumerate(secs)], connector


def generate(rnd, plan, dropdowns, instruments):
    """{Dungeon: DoorLayout}; trägt bei "mixed" die Treppenpaare in plan ein"""
    mixed = plan.mode == "mixed"
    plan.with_connector = mixed and dropdowns
    result = {}
    for d, data in base_data(plan, dropdowns, instruments).items():
        for attempt in range(TRIES):
            if d == 7 and mixed and attempt:   # auch die Treppenpaare neu würfeln
                plan.stairs7 = sidescroll.pair_stairs(rnd)
                data = base_data(plan, dropdowns, instruments)[7]
            pairs, connector = _pair(rnd, d, d == 1 and dropdowns) if mixed else ([], None)
            holes = dropdown.assign(rnd, d, data.UNITS, data.UNITS, lambda src, un: un) if d == 7 and dropdowns else []
            try:
                lay = L.generate_data(rnd, finish(data, d, pairs, connector, holes, dropdowns), d,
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
        out[d] = finish(data, d, pairs, plan.connector if d == 1 else None, holes if d == 7 else (), dropdowns)
    return plan, out
