"""Door Shuffle "Full": Die Räume aller Dungeons (D1-D8 und Farb-Dungeon) werden auf diese neun Dungeons verteilt.

Ein Raum, der in einen anderen Dungeon wandert, läuft dort unter dessen Karte (Schlüssel, Karte,
Musik, Grafik), er wird in dessen 8x8-Raster eingetragen und normal per Scrollen erreicht. Liegt der Dungeon in einer
anderen Raumgruppe ($1xx, $2xx, $3xx), bekommt der Raum dort einen neuen Platz (patches/roomMix.py).

- Eingang und Bossweg (Albtraumtür, Boss, Instrument) bleiben im eigenen Dungeon.
- D7: 1F und 2F sind dabei. Fest bleiben 3F und 4F (das Spiel tauscht den Kern beim Einsturz aus), der Raum mit der Kugel
  und die vier Säulenräume. Von der Kugel muss man ohne Etagenwechsel zu jeder Säule kommen, und von jeder Säule zu den
  anderen (ROUTES in d7.py).
- Räume, die über Treppen (Seitenansicht) oder Löcher verbunden sind, wandern zusammen als Block; ihre Warps
  werden auf die neue Karte umgeschrieben.
- Minibossräume mit Portal werden nur 1:1 untereinander getauscht: Jeder Dungeon von D1-D8 hat genau einen. In D7 bleibt
  der eigene (3F), die beiden Minibossräume des Farb-Dungeons (ohne Portal) bleiben dort. Der
  Miniboss selbst wandert nicht mit: Jeder Dungeon behält seinen (siehe miniboss_mapping).
- Miniboss-Portale führen immer zum Eingang des Dungeons, in dem der Raum liegt.
- Die Anzahl der kleinen Schlüssel eines Dungeons ergibt sich aus den Schlössern, die in ihm landen.

Danach wird für jeden Dungeon mit den zusammengesetzten Daten ganz normal ein Layout
erzeugt (layout.generate_data).
"""
import math
import re
from types import SimpleNamespace

from . import d0, d1, d2, d3, d4, d5, d6, d7, d8
from . import layout as L

SOURCES = {1: d1, 2: d2, 3: d3, 4: d4, 5: d5, 6: d6, 7: d7, 8: d8, 0: d0}   # 0 = Farb-Dungeon
HOSTS = (1, 2, 3, 4, 5, 6, 7, 8, 0)
ENTRANCE_ROOM = {1: 0x117, 2: 0x136, 3: 0x152, 4: 0x17A, 5: 0x1A1, 6: 0x1D4, 7: 0x20E, 8: 0x25D, 0: 0x312}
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
    8: [({(0, 0): 0x260, (1, 0): 0x261}, (0x250, 0x239)),
        ({(0, 0): 0x262, (1, 0): 0x263}, (0x251, 0x23B)),
        ({(0, 0): 0x264, (1, 0): 0x265}, (0x243, 0x237)),
        ({(0, 0): 0x266, (1, 0): 0x267}, (0x24B, 0x231)),
        ({(0, 0): 0x268, (1, 0): 0x269}, (0x25E, 0x253)),
        ({(0, 0): 0x26A, (1, 0): 0x26B}, (0x248, 0x25F))],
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
    0x23A, 0x23D,   # D8: Ausgänge nach draußen (Tal Tal)
    0x214, 0x215, 0x216, 0x218, 0x219,   # D7: Kugel und Säulen
    0x126,   # D2: Sauger (nur in D2 auf Sprite-Platz 3) und ein weiterer Gegner bräuchten denselben Sprite-Platz
    0x303, 0x30C,   # Farb-Dungeon: seine beiden Minibosse
}
# Minibossräume mit Portal: genau einer je Dungeon (D7: 228 liegt auf 3F und bleibt dort)
MINIBOSS_ROOMS = {0x111, 0x128, 0x145, 0x164, 0x193, 0x1C5, 0x23F}

# Zellen, die frei bleiben müssen, wenn ihr Original-Raum nicht mehr da ist
# (D6: im Spiel fest eingebaute Schleife bei Rasterposition $1D nach oben)
# (D7: rechte Hälfte = 3F und 4F, beim Einsturz und beim Boss-Shuffle werden dort Räume verschoben)
KEEP_EMPTY = {6: {(5, 3)}, 7: {(x, y) for x in range(4, 8) for y in range(8)}}



def group_of(dungeon):
    """Raumgruppe eines Dungeons: $1xx, $2xx oder $3xx"""
    return 3 if dungeon == 0 else 2 if dungeon in (7, 8) else 1


# Räume, deren Gegner die Sprite-Kacheln der Eisenkugel (Platz 0) belegen: nicht nach D7, sonst sähe die Kugel dort falsch aus
NO_BALL_SPRITE = {
    0x107, 0x109, 0x10F, 0x110, 0x112, 0x113, 0x114, 0x116, 0x121, 0x123, 0x124, 0x126, 0x127, 0x129, 0x12C,
    0x12E, 0x12F, 0x130, 0x132, 0x144, 0x147, 0x14E, 0x150, 0x153, 0x154, 0x157, 0x15B, 0x16B, 0x171, 0x172,
    0x174, 0x175, 0x181, 0x183, 0x19A, 0x19D, 0x19F, 0x1B2, 0x1BB, 0x1BD, 0x1C2, 0x1C3, 0x1C8, 0x1C9, 0x1CA,
    0x1CE, 0x1CF, 0x1D0, 0x1D5, 0x1D6, 0x232, 0x23A, 0x23E, 0x242, 0x243, 0x246, 0x248, 0x24B, 0x24D, 0x250,
    0x256, 0x25A, 0x25C, 0x25F, 0x300, 0x303, 0x307, 0x30C, 0x311, 0x312}
# Räume mit tiefem Wasser oder Lava: nicht nach D7, dort ginge die Kugel verloren
NO_BALL_WATER = {
    0x164, 0x165, 0x167, 0x168, 0x169, 0x16B, 0x16E, 0x16F, 0x171, 0x172, 0x173, 0x174, 0x175, 0x176, 0x177,
    0x178, 0x179, 0x17A, 0x17B, 0x18D, 0x190, 0x19A, 0x19D, 0x19F, 0x1B6, 0x1BE, 0x1C6, 0x1CD, 0x234, 0x235,
    0x238, 0x23A, 0x23B, 0x23C, 0x241, 0x247, 0x248, 0x249, 0x24A, 0x24F, 0x250, 0x256, 0x257, 0x258, 0x259, 0x301}
# Schlüsselblöcke je Einheit, wenn mehrere Übergänge denselben Block beschreiben
UNIT_LOCKS = {"21E": 1}

ORDER = (0, 2, 1, 6, 3, 4, 8, 5, 7)   # Dungeons, bei denen es öfter nicht aufgeht, zuerst; D7 zuletzt, es rechnet am längsten (Kugelweg)
DISTRIBUTE_ITERS = 200000
REPAIR_ITERS = 400   # Reparatur-Versuche je Layout (weniger als bei Basic: lieber neu würfeln)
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


def _load(hosts):
    units = {}
    for src in hosts:
        data = SOURCES[src]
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

        srcs = {un.src for un in units.values()}
        for src, data in SOURCES.items():
            if src not in srcs:
                continue
            for fl in data.FIXED_LINKS:
                union(gname(src, fl[0][0]), gname(src, fl[1][0]))
        for grp in TOGETHER:
            for r in grp[1:]:
                union(room_unit[grp[0]], room_unit[r])
        self.sideviews = []   # (src, cells, Einheit)
        for src, groups in SIDEVIEW.items():
            if src not in srcs:
                continue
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


def _locks(name, u):
    """Schlüsselblöcke einer Einheit"""
    return UNIT_LOCKS.get(name, sum(1 for e in u["inner"] if "LOCK" in (e[2], e[3])))


def _block_info(units, names):
    """(Schlüsselblöcke, umwandelbare Ausgänge je Seite O/U/L/R ohne Wasser, Item-Plätze,
    Einheiten mit Schalterblöcken, Einheiten mit Kristallschalter)"""
    locks = spots = pegs = switches = 0
    conv = [0, 0, 0, 0]
    for n in names:
        un = units[n]
        data = SOURCES[un.src]
        water = set(getattr(data, "WATER_SLOTS", ())) | set(getattr(data, "EXTRA_EXITS", ()))
        locks += _locks(n, un.u)
        spots += sum(1 for c in un.u["checks"] if c[1] in ("chest", "droppedkey", "hookshotdrop"))
        if any(isinstance(r, str) and r.startswith("PEGS") for e in un.u["inner"] for r in e[2:]):
            pegs += 1
        if any(sw[0] == un.orig for sw in getattr(data, "SWITCHES", ())):
            switches += 1
        for s in un.u["slots"]:
            if s[3] in L.CONVERTIBLE and s[0] not in water and data.WIDTHS.get(s[0], 2) != 1:
                conv["OULR".index(s[2])] += 1
    return locks, conv, spots, pegs, switches


def _barred(blocks):
    """Dungeon -> Blöcke, die dort nicht hineindürfen.
    Farb-Dungeon und D7: keine Blöcke mit Seitenansicht (D7 lädt dafür andere Kacheln, im Farb-Dungeon gibt es keine) und
    keine Räume mit Miniboss-Portal.
    Farb-Dungeon: keine Schalterblöcke (in 304 steht ein Kristallschalter, den die Logik nicht als Schalter zählt).
    D7: keine Räume, in denen die Kugel falsch aussähe oder in tiefem Wasser oder Lava verschwinden könnte."""
    result = {0: set(), 7: set()}
    for b, names in blocks.members.items():
        present = set(names)
        units = [blocks.units[n] for n in names]
        if any(sv[2] in present for sv in blocks.sideviews) or \
                any(gname(un.src, p[0][0]) in present for un in units for p in SOURCES[un.src].PORTALS):
            result[0].add(b)
            result[7].add(b)
        if any(isinstance(r, str) and r.startswith("PEGS") for un in units for e in un.u["inner"] for r in e[2:]):
            result[0].add(b)
        if any(un.rooms & (NO_BALL_SPRITE | NO_BALL_WATER) for un in units):
            result[7].add(b)
    return result


def _distribute(blocks, rnd, iters=DISTRIBUTE_ITERS):
    """Ordnet jeden beweglichen Block einem Dungeon zu. Ziel: in jedem Dungeon gehen oben/unten und
    links/rechts (Land und Wasser getrennt) genau auf, und die Raumanzahl bleibt in den Grenzen."""
    units = blocks.units
    hosts = sorted({un.src for un in units.values()})
    vanilla = {d: sum(len(units[n].rooms) for n in units if units[n].src == d) for d in hosts}
    lo = {d: round(vanilla[d] * SIZE_LOW) for d in hosts}
    hi = {d: round(vanilla[d] * SIZE_HIGH) for d in hosts}
    # D7/D8 und der Farb-Dungeon liegen in eigenen Raumgruppen: dort müssen genau so viele Räume landen, wie Plätze frei werden
    places = {d: vanilla[d] + sum(len(cells) for cells, _ in SIDEVIEW.get(d, ())) for d in hosts if group_of(d) != 1}
    barred = _barred(blocks)

    def allowed(b, d):
        return d not in barred or b not in barred[d]
    vec = {b: _vector(units, blocks.members[b]) for b in blocks.members}
    info = {b: _block_info(units, blocks.members[b]) for b in blocks.members}
    size = {b: blocks.room_count(b) for b in blocks.members}
    movable = [b for b in blocks.members if b not in blocks.home]
    assign = {b: blocks.src(b) for b in blocks.home}
    # Minibossräume tauschen nur untereinander, so bleibt es bei einem je Dungeon
    minibosses = [b for b in movable if any(units[n].rooms & MINIBOSS_ROOMS for n in blocks.members[b])]
    assert len(minibosses) == len(MINIBOSS_ROOMS)
    miniboss_hosts = [blocks.src(b) for b in minibosses]
    rnd.shuffle(miniboss_hosts)
    assign.update(zip(minibosses, miniboss_hosts))
    movable = [b for b in movable if b not in minibosses]
    for b in movable:
        assign[b] = rnd.choice(hosts)
        while not allowed(b, assign[b]):
            assign[b] = rnd.choice(hosts)

    # Je Dungeon aufsummiert: Seiten-Überschuss (4), umwandelbare Ausgänge (4), Räume, Schlüsselblöcke, Item-Plätze,
    # Räume mit Schalterblöcken, Räume mit Kristallschalter, Seitenansicht-Räume
    def block_row(b):
        return vec[b] + info[b][1] + [size[b], info[b][0], info[b][2], info[b][3], info[b][4],
                                      sum(len(sv[1]) for sv in blocks.sideviews_of(b))]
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
        if d in places:
            short += abs(n + agg[13] - places[d])
        return 10 * sum(abs(x) for x in v) + 3 * (max(0, lo[d] - n) + max(0, n - hi[d])) + 5 * short

    def plus(agg, b, sign):
        r = row[b]
        return [x + sign * y for x, y in zip(agg, r)]

    agg = {d: [0] * 14 for d in hosts}
    for b, d in assign.items():
        agg[d] = plus(agg[d], b, 1)
    cost = {d: host_cost(d, agg[d]) for d in hosts}
    total = sum(cost.values())
    for _ in range(iters):
        if total == 0:
            return assign
        step = rnd.random()
        if step < 0.5:
            b = rnd.choice(movable)
            d_old, d_new = assign[b], rnd.choice(hosts)
            if d_old == d_new or not allowed(b, d_new):
                continue
            na = plus(agg[d_old], b, -1)
            nb = plus(agg[d_new], b, 1)
            moves = [(b, d_new)]
        else:
            b, c = rnd.sample(minibosses if step > 0.98 else movable, 2)
            d_old, d_new = assign[b], assign[c]
            if d_old == d_new or not allowed(b, d_new) or not allowed(c, d_old):
                continue
            na = plus(plus(agg[d_old], b, -1), c, 1)
            nb = plus(plus(agg[d_new], c, -1), b, 1)
            moves = [(b, d_new), (c, d_old)]
        ca, cb = host_cost(d_old, na), host_cost(d_new, nb)
        delta = ca + cb - cost[d_old] - cost[d_new]
        # Schlechtere Schritte nach ihrer Größe zulassen
        if delta <= 0 or rnd.random() < math.exp(-delta / 4):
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
    for d in sorted(set(assign.values())):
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
           0x1A8: (0, 7), 0x1D8: (0, 0), 0x1DA: (2, 0), 0x1DC: (4, 0), 0x260: (0, 0), 0x262: (6, 0), 0x264: (1, 1),
           0x266: (5, 1), 0x268: (1, 7), 0x26A: (5, 7)}


def _merge(host, units, names, unit_pos):
    """Dungeon-Daten für einen Dungeon aus den Einheiten zusammensetzen."""
    base = SOURCES[host]
    srcs = sorted({units[n].src for n in names})
    out = SimpleNamespace()
    out.DUNGEON = base.DUNGEON
    if host == 0:
        out.DUNGEON_NR, out.MAP_ID = base.DUNGEON_NR, base.MAP_ID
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
        fixed_locks += _locks(n, u)
    present = set(names)

    out.WIDTHS, out.SPAN_EXTEND, out.ARRIVAL_SHIFT = {}, {}, {}
    out.WATER_SLOTS, out.EXTRA_EXITS = [], []
    out.FIXED_LINKS, out.PORTALS = [], []
    out.REQUIRED_AREAS, out.EARLY_AREAS, out.SAME_FLOOR, out.SWITCHES = {}, [], [], []
    out.MOVE_ENTITIES, out.EXTRA_BLOCKS, out.NO_BOMB = {}, {}, set()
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
        out.NO_BOMB |= {x for x in getattr(d, "NO_BOMB", ()) if x in slot_ids}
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
    if hasattr(base, "ROUTES"):   # D7: Wege ohne Etagenwechsel (Kugel, Drei Gleiche); diese Räume bleiben dort
        out.ROUTES, out.DROPS = base.ROUTES, base.DROPS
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

    def __init__(self, unit_pos, sv_pos, units, hosts=HOSTS):
        self.hosts = hosts
        self.slots = {}            # Raum -> Platz (siehe assign_slots)
        self.unit_pos = unit_pos   # Einheit -> (Dungeon, (x, y))
        self.sv_pos = sv_pos       # [(Dungeon, (x, y), {(dx, dy): Raum})]
        self.units = units

    def grids(self):
        """Dungeon -> {Rasterindex: Raum}"""
        out = {d: {} for d in self.hosts}
        for n, (d, (x, y)) in self.unit_pos.items():
            for (cx, cy), r in self.units[n].u["cells"].items():
                out[d][(x + cx) + (y + cy) * 8] = r
        for d, (x, y), cells in self.sv_pos:
            for (cx, cy), r in cells.items():
                out[d][(x + cx) + (y + cy) * 8] = r
        return out

    def host_of_room(self):
        return {r: d for d, g in self.grids().items() for r in g.values()}


    def assign_slots(self):
        """Räume, die in ihrer Raumgruppe bleiben, behalten ihre Nummer. Wer die Gruppe wechselt, bekommt den
        Platz eines Raums, der die neue Gruppe verlässt."""
        host = self.host_of_room()
        self.slots = {r: r for r in host}
        for group in (1, 2, 3):
            coming = sorted(r for r, d in host.items() if group_of(d) == group and r >> 8 != group)
            leaving = sorted(r for r, d in host.items() if group_of(d) != group and r >> 8 == group)
            assert len(coming) == len(leaving), "Raumgruppen gehen nicht auf"
            self.slots.update(zip(coming, leaving))


def full_plan(layouts):
    """FullPlan, wenn die Layouts von "Full" stammen, sonst None"""
    return next((lay.full for lay in layouts.values() if getattr(lay, "full", None) is not None), None)


def miniboss_mapping(layouts, mapping):
    """Die Zuordnung in worldSetup gilt je Raum (0 = 111 in D1 ...). Hier so umgestellt, dass jeder Dungeon den Miniboss
    behält, den er ohne "Full" hätte (normal seinen eigenen, sonst den von der Option "Miniboss shuffle" gewählten),
    egal welcher Minibossraum bei ihm liegt. Logik und Patches richten sich beide nach dieser Zuordnung."""
    from patches.enemies import MINIBOSS_ROOMS as ROOMS
    host = full_plan(layouts).host_of_room()
    return {key: mapping[host[ROOMS[key]] - 1] if isinstance(key, int) else name for key, name in mapping.items()}


def generate(rnd, attempts=400):
    """Erzeugt Layouts für alle Dungeons. Rückgabe: {Dungeon: DoorLayout}; jedes Layout trägt .full (FullPlan)."""
    units = _load(HOSTS)
    blocks = _Blocks(units)
    for attempt in range(attempts):
        assign = _distribute(blocks, rnd)
        if assign is None:
            continue
        placed = None
        for _ in range(20):
            placed = _place(blocks, assign, rnd)
            if placed is not None:
                break
        if placed is None:
            continue
        unit_pos, sv_pos = placed
        plan = FullPlan(unit_pos, sv_pos, units)
        plan.assign_slots()
        layouts = {}
        try:
            for d in ORDER:
                data = _merge(d, units, [n for n in units if unit_pos[n][0] == d], unit_pos)
                lay = L.generate_data(rnd, data, d, attempts=60)
                lay.full = plan
                layouts[d] = lay
        except L.DoorShuffleFailed:
            continue
        return {d: layouts[d] for d in HOSTS}
    raise L.DoorShuffleFailed("Kein gültiges Full-Layout gefunden")
