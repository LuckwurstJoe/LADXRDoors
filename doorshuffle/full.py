"""Door Shuffle "Full": Räume von D1-D6 werden auf diese sechs Dungeons verteilt.

Ein Raum, der in einen anderen Dungeon wandert, läuft dort unter dessen Karte (Schlüssel, Karte,
Musik, Grafik), er wird in dessen 8x8-Raster eingetragen und normal per Scrollen erreicht.

- Eingang und Bossweg (Albtraumtür, Boss, Instrument) bleiben im eigenen Dungeon.
- Räume, die über Treppen (Seitenansicht) verbunden sind, wandern zusammen als Block; ihre Warps
  werden auf die neue Karte umgeschrieben.
- Miniboss-Portale führen immer zum Eingang des Dungeons, in dem der Raum liegt.
- Die Anzahl der kleinen Schlüssel eines Dungeons ergibt sich aus den Schlössern, die in ihm landen.

Danach wird für jeden der sechs Dungeons mit den zusammengesetzten Daten ganz normal ein Layout
erzeugt (layout.generate_data).
"""
import re
from types import SimpleNamespace

from . import d1, d2, d3, d4, d5, d6
from . import layout as L

SOURCES = {1: d1, 2: d2, 3: d3, 4: d4, 5: d5, 6: d6}
ENTRANCE_ROOM = {1: 0x117, 2: 0x136, 3: 0x152, 4: 0x17A, 5: 0x1A1, 6: 0x1D4}
ENTRANCE_ARRIVAL = (80, 124)   # wie beim Betreten von der Oberwelt

# Seitenansicht-Räume (über Treppen erreicht): Zellen relativ zur linken oberen Ecke und die Räume,
# deren Treppen hineinführen bzw. in die man herauskommt.
SIDEVIEW = {
    1: [({(0, 0): 0x118, (1, 0): 0x119}, (0x101, 0x103)),
        ({(0, 0): 0x11A, (1, 0): 0x11B}, (0x106, 0x10B))],
    2: [({(0, 0): 0x13A, (1, 0): 0x13B}, (0x12D, 0x125)),
        ({(0, 0): 0x13C, (1, 0): 0x13D}, (0x129, 0x127)),
        ({(0, 0): 0x13E, (1, 0): 0x13F}, (0x12C, 0x12F))],
    3: [({(0, 0): 0x1AA, (1, 0): 0x1AB}, (0x14A, 0x15C))],
    4: [({(0, 0): 0x11E, (1, 0): 0x11F}, (0x172, 0x167)),
        ({(0, 0): 0x15E, (1, 0): 0x15F}, (0x16D, 0x16E)),
        ({(0, 0): 0x1EF, (0, 1): 0x1FF}, (0x166,))],
    5: [({(0, 0): 0x1A2, (1, 0): 0x1A3}, (0x186, 0x18D)),
        ({(0, 0): 0x1A4, (1, 0): 0x1A5}, (0x18C, 0x194)),
        ({(0, 0): 0x1A6, (1, 0): 0x1A7}, (0x189, 0x196)),
        ({(0, 0): 0x1A8, (1, 0): 0x1A9}, (0x181, 0x19E))],
    6: [({(0, 0): 0x1D8, (1, 0): 0x1D9}, (0x1D2, 0x1C2)),
        ({(0, 0): 0x1DA, (1, 0): 0x1DB}, (0x1C3, 0x1BD)),
        ({(0, 0): 0x1DC, (1, 0): 0x1DD}, (0x1B9, 0x1BF))],
}

# Räume, die zusammen in einem Dungeon bleiben müssen (zusätzlich zu Treppen):
TOGETHER = [
    (0x169, 0x17C),                 # D4: Treppe 169 -> Seitenansicht 17C
    (0x180, 0x184, 0x192, 0x195),   # D5: Master Stalfos (vier Kämpfe hintereinander)
    (0x154, 0x14C, 0x150),          # D3: Schalter in 154 öffnet die Truhen in 14C und 150 (wird beim Betreten eines anderen Dungeons zurückgesetzt)
    (0x163, 0x167),                 # D4: 163 zeigt die Lösung des Kachel-Puzzles in 167 (wird beim Laden der Oberwelt neu gewürfelt)
]
# Räume, die immer im eigenen Dungeon bleiben
HOME_ROOMS = {
    0x1B0,   # D6: Ausgang zur Oberwelt (Truhe draußen); von dort kommt man wieder in Karte 5 hinein
    0x126,   # D2: Sauger (nur in D2 auf Sprite-Platz 3) und ein weiterer Gegner bräuchten denselben Sprite-Platz
}

# Gegner, deren Sprite-Platz von der Karte abhängt (z.B. Spiney: in D4 Platz 2, sonst Platz 3), werden nach
# den Regeln des Dungeons geladen, in dem der Raum liegt. Für entityData.SPRITE_DATA steht dafür ein Raum
# aus diesem Dungeon.
SPRITE_ROOM = {1: 0x101, 2: 0x121, 3: 0x141, 4: 0x161, 5: 0x181, 6: 0x1B1}


def sprite_room_alias(layouts):
    """Raum -> Raum-Nummer, nach der seine Sprites gewählt werden (nur Räume in einem fremden Dungeon)."""
    plan = next((lay.full for lay in layouts.values() if getattr(lay, "full", None) is not None), None)
    if plan is None:
        return {}
    src = {r: un.src for un in plan.units.values() for r in un.rooms}
    for d, groups in SIDEVIEW.items():
        for cells, _ in groups:
            for r in cells.values():
                src[r] = d
    return {room: SPRITE_ROOM[d] for room, d in plan.host_of_room().items() if src.get(room, d) != d}
# Zellen, die frei bleiben müssen, wenn ihr Original-Raum nicht mehr da ist
# (D6: im Spiel fest eingebaute Schleife bei Rasterposition $1D nach oben)
KEEP_EMPTY = {6: {(5, 3)}}

REPAIR_ITERS = 1500   # Reparatur-Versuche je Layout (weniger als bei Basic: lieber neu würfeln)
SIZE_LOW = 0.8    # Raumanzahl eines Dungeons: mindestens 80 % ...
SIZE_HIGH = 1.25  # ... und höchstens 125 % des Originals

HEX = re.compile(r"^[0-9A-F]{3}$")


def gname(src, uname):
    """Eindeutiger Einheiten-Name über alle Dungeons: Raum-Nummern bleiben, sonst D<n>_<Name>."""
    return uname if HEX.match(uname) else f"D{src}_{uname}"


def _req(src, req):
    """Miniboss-Bedingungen hängen am Raum (Miniboss des Herkunfts-Dungeons)."""
    if req == "MINIBOSS":
        return f"MINIBOSS@{src}"
    if isinstance(req, str) and req.startswith("PEGS") and req.endswith(":MINIBOSS"):
        return req[:-len("MINIBOSS")] + f"MINIBOSS@{src}"
    return req


def _area(src, key):
    return (gname(src, key[0]),) + tuple(key[1:])


class _Unit:
    def __init__(self, src, uname, u):
        self.src = src
        self.name = gname(src, uname)
        self.orig = uname
        self.u = u
        self.rooms = set(u["cells"].values())


def _load():
    units = {}
    for src, data in SOURCES.items():
        for uname, u in data.UNITS.items():
            un = _Unit(src, uname, u)
            units[un.name] = un
    return units


class _Blocks:
    """Einheiten und Seitenansicht-Gruppen, die zusammen wandern."""

    def __init__(self, units):
        parent = {n: n for n in units}
        room_unit = {r: n for n, un in units.items() for r in un.rooms}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            parent[find(a)] = find(b)

        for src, data in SOURCES.items():
            for fl in data.FIXED_LINKS:
                union(gname(src, fl[0][0]), gname(src, fl[1][0]))
        for grp in TOGETHER:
            for r in grp[1:]:
                union(room_unit[grp[0]], room_unit[r])
        self.sideviews = []   # (src, cells, Einheit)
        for src, groups in SIDEVIEW.items():
            for cells, rooms in groups:
                for r in rooms[1:]:
                    union(room_unit[rooms[0]], room_unit[r])
                self.sideviews.append((src, cells, room_unit[rooms[0]]))
        home = set()
        for n, un in units.items():
            data = SOURCES[un.src]
            if "fixed" in un.u or un.orig == data.ENTRANCE[0] or un.rooms & HOME_ROOMS:
                home.add(find(n))
        self.members = {}
        for n in units:
            self.members.setdefault(find(n), []).append(n)
        self.home = {b for b in self.members if find(b) in home}
        self.units = units

    def src(self, b):
        return self.units[self.members[b][0]].src

    def room_count(self, b):
        return sum(len(self.units[n].rooms) for n in self.members[b])

    def sideviews_of(self, b):
        return [sv for sv in self.sideviews if sv[2] in self.members[b]]


def _vector(units, names):
    """Überschuss je Seite (oben-unten, links-rechts), getrennt für Land und Wasser."""
    v = [0, 0, 0, 0]
    for n in names:
        un = units[n]
        data = SOURCES[un.src]
        water = set(getattr(data, "WATER_SLOTS", ()))
        extra = set(getattr(data, "EXTRA_EXITS", ()))
        for s in un.u["slots"]:
            if s[0] in extra:
                continue
            i = 2 if s[0] in water else 0
            if s[2] == "O": v[i] += 1
            elif s[2] == "U": v[i] -= 1
            elif s[2] == "L": v[i + 1] += 1
            else: v[i + 1] -= 1
    return v


def _key_doors(host, fixed_locks):
    """Anzahl Schlüsseltüren: insgesamt so viele Schlösser wie im Original-Dungeon; fehlende Schlüsselblöcke
    werden zu zusätzlichen Schlüsseltüren (höchstens zwei mehr als im Original), mindestens eine."""
    base = SOURCES[host]
    return max(1, min(base.MAX_KEY_DOORS + 2, base.FIXED_LOCKS + base.MAX_KEY_DOORS - fixed_locks))


SPOT_RESERVE = 3   # Item-Plätze über die Dungeon-Items hinaus


def _extra_keys(host):
    """Schlüssel mehr als Schlösser im Original (D3: einer)"""
    base = SOURCES[host]
    return base.KEYS - base.FIXED_LOCKS - base.MAX_KEY_DOORS


def _block_info(units, names):
    """(Schlüsselblöcke, umwandelbare Ausgänge je Seite O/U/L/R ohne Wasser, Item-Plätze,
    Einheiten mit Schalterblöcken, Einheiten mit Kristallschalter)"""
    locks = spots = pegs = switches = 0
    conv = [0, 0, 0, 0]
    for n in names:
        un = units[n]
        data = SOURCES[un.src]
        water = set(getattr(data, "WATER_SLOTS", ())) | set(getattr(data, "EXTRA_EXITS", ()))
        locks += sum(1 for e in un.u["inner"] if "LOCK" in (e[2], e[3]))
        spots += sum(1 for c in un.u["checks"] if c[1] in ("chest", "droppedkey", "hookshotdrop"))
        if any(isinstance(r, str) and r.startswith("PEGS") for e in un.u["inner"] for r in e[2:]):
            pegs += 1
        if any(sw[0] == un.orig for sw in getattr(data, "SWITCHES", ())):
            switches += 1
        for s in un.u["slots"]:
            if s[3] in L.CONVERTIBLE and s[0] not in water and data.WIDTHS.get(s[0], 2) != 1:
                conv["OULR".index(s[2])] += 1
    return locks, conv, spots, pegs, switches


def _distribute(blocks, rnd, iters=20000):
    """Ordnet jeden beweglichen Block einem Dungeon zu. Ziel: in jedem Dungeon gehen oben/unten und
    links/rechts (Land und Wasser getrennt) genau auf, und die Raumanzahl bleibt in den Grenzen."""
    units = blocks.units
    vanilla = {d: sum(len(units[n].rooms) for n in units if units[n].src == d) for d in SOURCES}
    lo = {d: round(vanilla[d] * SIZE_LOW) for d in SOURCES}
    hi = {d: round(vanilla[d] * SIZE_HIGH) for d in SOURCES}
    vec = {b: _vector(units, blocks.members[b]) for b in blocks.members}
    info = {b: _block_info(units, blocks.members[b]) for b in blocks.members}
    size = {b: blocks.room_count(b) for b in blocks.members}
    movable = [b for b in blocks.members if b not in blocks.home]
    assign = {b: blocks.src(b) for b in blocks.home}
    for b in movable:
        assign[b] = rnd.choice(list(SOURCES))

    # Je Dungeon aufsummiert: Seiten-Überschuss (4), umwandelbare Ausgänge (4), Räume, Schlüsselblöcke, Item-Plätze,
    # Räume mit Schalterblöcken, Räume mit Kristallschalter
    def block_row(b):
        return vec[b] + info[b][1] + [size[b], info[b][0], info[b][2], info[b][3], info[b][4]]
    row = {b: block_row(b) for b in blocks.members}

    def host_cost(d, agg):
        v, conv = agg[0:4], agg[4:8]
        n, locks, spots, pegs, switches = agg[8], agg[9], agg[10], agg[11], agg[12]
        # Genug umwandelbare Ausgänge für die Schlüsseltüren (mit etwas Reserve)
        pairs = min(conv[0], conv[1]) + min(conv[2], conv[3])
        doors = _key_doors(d, locks)
        short = max(0, doors + 2 - pairs)
        # Genug Item-Plätze für die Dungeon-Items (Schlüssel, Albtraumschlüssel, Karte, Kompass, Steinschnabel)
        # plus Reserve
        keys = locks + doors + _extra_keys(d)
        short += max(0, keys + 4 + SPOT_RESERVE - spots)
        # Schalterblöcke nur in Dungeons mit Kristallschalter
        if pegs and not switches:
            short += 2
        return 10 * sum(abs(x) for x in v) + 3 * (max(0, lo[d] - n) + max(0, n - hi[d])) + 5 * short

    def plus(agg, b, sign):
        r = row[b]
        return [x + sign * y for x, y in zip(agg, r)]

    hosts = list(SOURCES)
    agg = {d: [0] * 13 for d in hosts}
    for b, d in assign.items():
        agg[d] = plus(agg[d], b, 1)
    cost = {d: host_cost(d, agg[d]) for d in hosts}
    total = sum(cost.values())
    for _ in range(iters):
        if total == 0:
            return assign
        if rnd.random() < 0.5:
            b = rnd.choice(movable)
            d_old, d_new = assign[b], rnd.choice(hosts)
            if d_old == d_new:
                continue
            na = plus(agg[d_old], b, -1)
            nb = plus(agg[d_new], b, 1)
            moves = [(b, d_new)]
        else:
            b, c = rnd.sample(movable, 2)
            d_old, d_new = assign[b], assign[c]
            if d_old == d_new:
                continue
            na = plus(plus(agg[d_old], b, -1), c, 1)
            nb = plus(plus(agg[d_new], c, -1), b, 1)
            moves = [(b, d_new), (c, d_old)]
        ca, cb = host_cost(d_old, na), host_cost(d_new, nb)
        delta = ca + cb - cost[d_old] - cost[d_new]
        if delta <= 0 or rnd.random() < 0.02:
            agg[d_old], agg[d_new] = na, nb
            cost[d_old], cost[d_new] = ca, cb
            total += delta
            for x, d in moves:
                assign[x] = d
    return None


def _place(blocks, assign, rnd):
    """Rasterpositionen: Einheiten, die zu Hause bleiben, behalten ihre Position; alles andere kommt
    auf freie Zellen (Form der Einheit bleibt erhalten, Seitenansicht-Paare nebeneinander).
    Ergebnis: (Einheit -> (Dungeon, Position), [(Dungeon, Position, cells)] für Seitenansichten) oder None."""
    units = blocks.units
    unit_pos = {}
    sv_pos = []
    for d in SOURCES:
        used = set()
        todo = []
        for b, h in assign.items():
            if h != d:
                continue
            for n in blocks.members[b]:
                un = units[n]
                if un.src == d:
                    unit_pos[n] = (d, un.u["pos"])
                    used |= {(un.u["pos"][0] + x, un.u["pos"][1] + y) for x, y in un.u["cells"]}
                else:
                    todo.append((n, un.u["cells"]))
            for src, cells, owner in blocks.sideviews_of(b):
                if src == d:
                    # Original-Position aus dem Raster: über die Treppen-Einheit nicht bekannt, daher fest hinterlegt
                    pos = _SV_POS[min(cells.values())]
                    sv_pos.append((d, pos, cells))
                    used |= {(pos[0] + x, pos[1] + y) for x, y in cells}
                else:
                    todo.append((None, cells))
        used |= KEEP_EMPTY.get(d, set())   # ist der Original-Raum da, ist die Zelle ohnehin belegt
        # Große Formen zuerst
        todo.sort(key=lambda t: -len(t[1]))
        for n, cells in todo:
            opts = [(x, y) for x in range(8) for y in range(8)
                    if all(0 <= x + cx < 8 and 0 <= y + cy < 8 and (x + cx, y + cy) not in used for cx, cy in cells)]
            if not opts:
                return None
            x, y = rnd.choice(opts)
            used |= {(x + cx, y + cy) for cx, cy in cells}
            if n is None:
                sv_pos.append((d, (x, y), cells))
            else:
                unit_pos[n] = (d, (x, y))
    return unit_pos, sv_pos


# Original-Rasterposition der Seitenansicht-Gruppen (Schlüssel: kleinste Raum-Nummer der Gruppe)
_SV_POS = {0x118: (5, 0), 0x11A: (5, 1), 0x13A: (3, 3), 0x13C: (3, 4), 0x13E: (3, 5), 0x1AA: (5, 0),
           0x11E: (0, 6), 0x15E: (0, 7), 0x1EF: (0, 3), 0x1A2: (0, 4), 0x1A4: (0, 5), 0x1A6: (0, 6),
           0x1A8: (0, 7), 0x1D8: (0, 0), 0x1DA: (2, 0), 0x1DC: (4, 0)}


def _merge(host, units, names, unit_pos):
    """Dungeon-Daten für einen Dungeon aus den Einheiten zusammensetzen."""
    base = SOURCES[host]
    srcs = sorted({units[n].src for n in names})
    out = SimpleNamespace()
    out.DUNGEON = base.DUNGEON
    out.ALL_CONNECTED = True
    out.REPAIR = any(getattr(SOURCES[s], "REPAIR", False) for s in srcs)
    out.REPAIR_ITERS = REPAIR_ITERS
    out.ENTRANCE = _area(host, base.ENTRANCE)
    out.UNITS = {}
    out.SOURCE = {}   # Einheit -> Herkunfts-Dungeon
    fixed_locks = 0
    for n in names:
        un = units[n]
        u = un.u
        nu = dict(u)
        nu["pos"] = unit_pos[n][1]
        nu["inner"] = [(a, b, _req(un.src, f), _req(un.src, k)) for a, b, f, k in u["inner"]]
        nu["checks"] = [(a, kind, room, _req(un.src, rq)) for a, kind, room, rq in u["checks"]]
        out.UNITS[n] = nu
        out.SOURCE[n] = un.src
        fixed_locks += sum(1 for e in u["inner"] if "LOCK" in (e[2], e[3]))
    present = set(names)

    out.WIDTHS, out.SPAN_EXTEND, out.ARRIVAL_SHIFT = {}, {}, {}
    out.WATER_SLOTS, out.EXTRA_EXITS = [], []
    out.FIXED_LINKS, out.PORTALS = [], []
    out.REQUIRED_AREAS, out.EARLY_AREAS, out.SAME_FLOOR, out.SWITCHES = {}, [], [], []
    out.MOVE_ENTITIES, out.EXTRA_BLOCKS = {}, {}
    slot_ids = {s[0] for n in names for s in units[n].u["slots"]}
    rooms = {r for n in names for r in units[n].rooms}
    for s in srcs:
        d = SOURCES[s]
        for k, v in getattr(d, "WIDTHS", {}).items():
            if k in slot_ids:
                out.WIDTHS[k] = v
        for attr in ("SPAN_EXTEND", "ARRIVAL_SHIFT"):
            for k, v in getattr(d, attr, {}).items():
                if k in slot_ids:
                    getattr(out, attr)[k] = v
        out.WATER_SLOTS += [x for x in getattr(d, "WATER_SLOTS", ()) if x in slot_ids]
        out.EXTRA_EXITS += [x for x in getattr(d, "EXTRA_EXITS", ()) if x in slot_ids]
        for fl in d.FIXED_LINKS:
            if gname(s, fl[0][0]) in present:
                out.FIXED_LINKS.append((_area(s, fl[0]), _area(s, fl[1])) + tuple(_req(s, r) for r in fl[2:]))
        for p in d.PORTALS:
            if gname(s, p[0][0]) in present:
                # Portale führen zum Eingang des Dungeons, in dem der Raum jetzt liegt
                out.PORTALS.append((_area(s, p[0]), out.ENTRANCE, _req(s, p[2])))
        for un, areas in getattr(d, "REQUIRED_AREAS", {}).items():
            if gname(s, un) in present:
                out.REQUIRED_AREAS[gname(s, un)] = list(areas)
        out.EARLY_AREAS += [_area(s, a) for a in getattr(d, "EARLY_AREAS", ()) if gname(s, a[0]) in present]
        for start, targets, killreq, room in getattr(d, "SAME_FLOOR", ()):
            if gname(s, start[0]) in present:
                out.SAME_FLOOR.append((_area(s, start), [_area(s, t) for t in targets], _req(s, killreq), room))
        out.SWITCHES += [_area(s, a) for a in getattr(d, "SWITCHES", ()) if gname(s, a[0]) in present]
        for attr in ("MOVE_ENTITIES", "EXTRA_BLOCKS"):
            for room, v in getattr(d, attr, {}).items():
                if room in rooms:
                    getattr(out, attr)[room] = v
    out.PEG_STATES = bool(out.SWITCHES) or any(
        isinstance(r, str) and r.startswith("PEGS")
        for n in names for e in out.UNITS[n]["inner"] for r in e[2:])
    out.FIXED_LOCKS = fixed_locks
    # Ein Schlüssel mehr, wo das Original einen mehr hat (D3)
    out.MAX_KEY_DOORS = _key_doors(host, fixed_locks)
    out.KEYS = fixed_locks + out.MAX_KEY_DOORS + _extra_keys(host)
    return out


class FullPlan:
    """Ergebnis der Verteilung: welcher Raum in welchem Dungeon an welcher Rasterposition liegt."""

    def __init__(self, unit_pos, sv_pos, units):
        self.unit_pos = unit_pos   # Einheit -> (Dungeon, (x, y))
        self.sv_pos = sv_pos       # [(Dungeon, (x, y), {(dx, dy): Raum})]
        self.units = units

    def grids(self):
        """Dungeon -> {Rasterindex: Raum}"""
        out = {d: {} for d in SOURCES}
        for n, (d, (x, y)) in self.unit_pos.items():
            for (cx, cy), r in self.units[n].u["cells"].items():
                out[d][(x + cx) + (y + cy) * 8] = r
        for d, (x, y), cells in self.sv_pos:
            for (cx, cy), r in cells.items():
                out[d][(x + cx) + (y + cy) * 8] = r
        return out

    def host_of_room(self):
        return {r: d for d, g in self.grids().items() for r in g.values()}


def generate(rnd, attempts=200):
    """Erzeugt Layouts für D1-D6. Rückgabe: {Dungeon: DoorLayout}; jedes Layout trägt .full (FullPlan)."""
    units = _load()
    blocks = _Blocks(units)
    for attempt in range(attempts):
        assign = _distribute(blocks, rnd)
        if assign is None:
            continue
        placed = _place(blocks, assign, rnd)
        if placed is None:
            continue
        unit_pos, sv_pos = placed
        plan = FullPlan(unit_pos, sv_pos, units)
        layouts = {}
        try:
            for d in SOURCES:
                names = [n for n in units if unit_pos[n][0] == d]
                data = _merge(d, units, names, unit_pos)
                lay = L.generate_data(rnd, data, d, attempts=60)
                lay.full = plan
                layouts[d] = lay
        except L.DoorShuffleFailed:
            continue
        return layouts
    raise L.DoorShuffleFailed("Kein gültiges Full-Layout gefunden")
