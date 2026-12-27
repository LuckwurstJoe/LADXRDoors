"""Door Shuffle "Full": Die Räume aller Dungeons (D1-D8 und Farb-Dungeon) werden auf diese neun Dungeons verteilt.

Ein Raum, der in einen anderen Dungeon wandert, läuft dort unter dessen Karte (Schlüssel, Karte,
Musik, Grafik), er wird in dessen 8x8-Raster eingetragen und normal per Scrollen erreicht. Liegt der Dungeon in einer
anderen Raumgruppe ($1xx, $2xx, $3xx), bekommt der Raum dort einen neuen Platz (patches/roomMix.py).

- Die Eingangsräume werden 1:1 untereinander getauscht (LOBBIES, D7 behält seinen). Der Gast bekommt den Platz (Raumnummer im
  Spiel) und die Rasterposition des Eingangsraums, den er ersetzt: Oberwelt, Save & Quit und Portale finden ihn von selbst.
- Der Bossweg (Bossraum, Instrument) bleibt im eigenen Dungeon.
- D7: Fest bleiben die Mitte von 3F und 4F (das Spiel tauscht sie beim Einsturz aus), der Raum mit der Kugel
  und die vier Säulenräume. Von der Kugel muss man ohne Etagenwechsel zu jeder Säule kommen, und von jeder Säule zu den
  anderen (ROUTES in d7.py).
- Räume, die über Treppen (Seitenansicht) oder Löcher verbunden sind, wandern zusammen als Block; ihre Warps
  werden auf die neue Karte umgeschrieben.
- Minibossräume mit Portal werden nur 1:1 untereinander getauscht: Jeder Dungeon von D1-D8 hat genau einen.
  Die beiden Minibossräume des Farb-Dungeons (ohne Portal) bleiben dort. Der
  Miniboss selbst wandert nicht mit: Jeder Dungeon behält seinen (siehe miniboss_mapping).
- Miniboss-Portale führen immer zum Eingang des Dungeons, in dem der Raum liegt.
- Die Anzahl der kleinen Schlüssel eines Dungeons ergibt sich aus den Schlössern, die in ihm landen.

Danach wird für jeden Dungeon mit den zusammengesetzten Daten ganz normal ein Layout
erzeugt (layout.generate_data).
"""
import math
import re
from operator import add, sub
from types import SimpleNamespace

from . import d0, d1, d2, d3, d4, d5, d6, d7, d8
from . import layout as L
from . import dropdown
from . import bossdoor
from . import sidescroll

SOURCES = {1: d1, 2: d2, 3: d3, 4: d4, 5: d5, 6: d6, 7: d7, 8: d8, 0: d0}   # 0 = Farb-Dungeon
HOSTS = (1, 2, 3, 4, 5, 6, 7, 8, 0)
ENTRANCE_ROOM = {1: 0x117, 2: 0x136, 3: 0x152, 4: 0x17A, 5: 0x1A1, 6: 0x1D4, 7: 0x20E, 8: 0x25D, 0: 0x312}
ENTRANCE_ARRIVAL = (80, 124)   # wie beim Betreten von der Oberwelt
COLOR_ARRIVAL = (80, 92)       # 312 hat statt des Ausgangs unten eine Treppe in der Raummitte
LOBBIES = (1, 2, 3, 4, 5, 6, 8, 0)   # Dungeons, deren Eingangsräume untereinander tauschen. D7: 21C fällt in 20E, beide bleiben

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

_SIDEVIEW_ALL = SIDEVIEW   # alle Seitenansichten (für die Platzrechnung, auch wenn SIDEVIEW für einen Seed ersetzt ist)
# Sidescroller Shuffle "Gemischt" (doorshuffle/sidescroll.py): Treppen und Sektionen wandern getrennt. Nur während
# generate gesetzt.
_MIXED = None

# Räume, die zusammen in einem Dungeon bleiben müssen (zusätzlich zu Treppen):
TOGETHER = [
    (0x169, 0x17C),                 # D4: Treppe 169 -> Seitenansicht 17C
    (0x180, 0x184, 0x192, 0x195),   # D5: Master Stalfos (vier Kämpfe hintereinander)
    (0x154, 0x14C, 0x150),          # D3: Schalter in 154 öffnet die Truhen in 14C und 150 (wird beim Betreten eines anderen Dungeons zurückgesetzt)
    (0x163, 0x167),                 # D4: 163 zeigt die Lösung des Kachel-Puzzles in 167 (wird beim Laden der Oberwelt neu gewürfelt)
]
# Boss-Vorräume (Raum mit der Nightmare-Tür oben, direkt unter dem Bossraum; Tür immer in Spalte 4/5): wandern 1:1
# zwischen diesen Dungeons und liegen dort an der Stelle des Vorraums. Die Nightmare-Tür braucht den Nightmare Key des
# Dungeons, in dem der Raum liegt. Je Dungeon: (Einheit des Vorraums, Bereich an der Tür, Ziel im Bossweg,
# Bedingung zurück aus dem Bossraum, Rasterposition). D2/D3: Vorraum wird aus der Bossweg-Einheit gelöst (_split_bossweg).
# D1 (10B) ist nur dabei, wenn Löcher und Treppen gemischt sind (PRE_D1): Sonst endet die Leiter aus dem Keller unter dem
# Bossraum fest in 10B. Nicht dabei: D7 (Bossweg auf 3F/4F fest).
PRE_BOSS = {
    2: ("12D", "predoor", ("bossweg", "boss"), "BOSS", (6, 4)),
    3: ("15B", "start", ("bossweg", "boss"), "BOSS", (6, 7)),
    4: ("16C", "a1", ("bossweg", "start"), None, (1, 4)),
    5: ("18B", "a1", ("bossweg", "boss"), None, (3, 2)),
    6: ("1C4", "a1", ("bossweg", "boss"), None, (4, 4)),
    8: ("23B", "a1", ("bossweg", "boss"), None, (3, 2)),
    0: ("304", "a1", ("bossweg", "boss"), None, (1, 4)),
}
PRE_D1 = ("10B", "fourblade", ("bossweg", "boss"), "BOSS", (6, 4))
_PRE = PRE_BOSS   # die Vorräume, die in diesem Seed wandern (nur während generate geändert)
# Treppen-Enden (Sidescroller), deren Bereich nach dem Lösen in der Vorraum-Einheit liegt
PRE_RENAME = {(2, "bossweg", "start"): "12D", (1, "bossweg", "fourblade"): "10B"}


def pre_boss(connector):
    """Wandernde Boss-Vorräume; connector: Leiter aus dem D1-Keller ist gelöst (dropdown.py, sidescroll.CONNECTOR)"""
    return {**PRE_BOSS, 1: PRE_D1} if connector else PRE_BOSS


_FREE_PRE = False   # Nightmare-Türen gemischt (bossdoor.py): Vorräume sind Räume wie alle anderen, _PRE ist dann leer


def _pre_units():
    """Einheit (eindeutiger Name) -> Herkunfts-Dungeon für alle Boss-Vorräume"""
    return {gname(d, p[0]): d for d, p in _PRE.items()}


def _lobby_units():
    """Einheit (eindeutiger Name) -> Herkunfts-Dungeon für die wandernden Eingangsräume"""
    return {gname(d, SOURCES[d].ENTRANCE[0]): d for d in LOBBIES}


def _split_bossweg(sources, pres=None):
    """Kopien der Dungeon-Daten für "Full": Vorraum von D2/D3 als eigene Einheit, feste Verbindung Vorraum -> Bossweg
    entfernt (setzt _merge für den Gast-Vorraum neu). Die Module selbst bleiben unverändert."""
    out = dict(sources)
    for d, (pre, door, _, _, ppos) in (pres or PRE_BOSS).items():
        src = sources[d]
        data = SimpleNamespace(**{k: v for k, v in vars(src).items() if not k.startswith("_")})
        data.UNITS = dict(src.UNITS)
        # Treppe im Vorraum (D2 12D), solange sie nicht einzeln wandert (Option "sidescrollers": Vanilla, Sections)
        data.FIXED_LINKS = [tuple((PRE_RENAME.get((d,) + e, e[0]), e[1]) for e in fl[:2]) + tuple(fl[2:])
                            for fl in src.FIXED_LINKS if not (fl[0][0] == pre and fl[1][0] == "bossweg")]
        req = dict(getattr(src, "REQUIRED_AREAS", {}))
        if pre not in data.UNITS:   # D1/D2/D3: Vorraum steckt in der Bossweg-Einheit
            bw = data.UNITS["bossweg"]
            room = int(pre, 16)
            cell = [c for c, r in bw["cells"].items() if r == room][0]
            stay = [a for a in bw["areas"] if a in ("boss", "basement")]   # basement: Keller unter dem D1-Bossraum
            pre_areas = [a for a in bw["areas"] if a not in stay]
            data.UNITS["bossweg"] = dict(bw, cells={c: r for c, r in bw["cells"].items() if r != room},
                                         slots=[s for s in bw["slots"] if s[1] != cell], areas=stay,
                                         inner=[e for e in bw["inner"] if e[0] in stay and e[1] in stay],
                                         checks=[c for c in bw["checks"] if c[0] == "boss"])
            data.UNITS[pre] = dict(pos=ppos, cells={(0, 0): room},
                                   slots=[(s[0], (0, 0)) + tuple(s[2:]) for s in bw["slots"] if s[1] == cell],
                                   areas=pre_areas,
                                   inner=[e for e in bw["inner"] if e[0] in pre_areas and e[1] in pre_areas],
                                   checks=[c for c in bw["checks"] if c[0] in pre_areas], notes=["Boss-Vorraum (aus dem Bossweg gelöst)"])
            if "bossweg" in req:
                req["bossweg"] = [a for a in req["bossweg"] if a == "boss"]
                req[pre] = pre_areas
        assert data.UNITS[pre]["pos"] == ppos and len(data.UNITS[pre]["cells"]) == 1, f"D{d}: Vorraum {pre}"
        data.REQUIRED_AREAS = req
        out[d] = data
    return out


# Blöcke, deren Dungeon je Versuch vorab gleichverteilt gewürfelt wird und dann fest bleibt (Raum aus dem Block).
# Master Stalfos: Ohne das landet der Block meist in D7, weil er dort als einziger erlaubter 4-Raum-Block ohne
# Bedingungen die genaue Raumzahl (Raumgruppe $2xx) in einem Schritt auffüllt.
SPREAD_ROOMS = {0x180}
# Räume, die immer im eigenen Dungeon bleiben
HOME_ROOMS = {
    0x1B0,   # D6: Ausgang zur Oberwelt (Truhe draußen); von dort kommt man wieder in Karte 5 hinein
    0x23A, 0x23D,   # D8: Ausgänge nach draußen (Tal Tal)
    0x214, 0x215, 0x216, 0x218, 0x219,   # D7: Kugel und Säulen
    0x126,   # D2: Sauger (nur in D2 auf Sprite-Platz 3) und ein weiterer Gegner bräuchten denselben Sprite-Platz
    0x303, 0x30C,   # Farb-Dungeon: seine beiden Minibosse
}
# Minibossräume mit Portal: genau einer je Dungeon
MINIBOSS_ROOMS = {0x111, 0x128, 0x145, 0x164, 0x193, 0x1C5, 0x228, 0x23F}

# Zellen, die frei bleiben müssen, wenn ihr Original-Raum nicht mehr da ist
# (D6: im Spiel fest eingebaute Schleife bei Rasterposition $1D nach oben)
# (D7: rechte Hälfte = 3F und 4F, dort sind nur die acht Plätze um die Mitte von 3F frei: Beim Einsturz lädt das Spiel ein zweites Raster)
D7_OUTER = {(5, 4), (6, 4), (4, 5), (7, 5), (4, 6), (7, 6), (5, 7), (6, 7)}
KEEP_EMPTY = {6: {(5, 3)}, 7: {(x, y) for x in range(4, 8) for y in range(8)} - D7_OUTER}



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
UNIT_LOCKS = {"21E": 1, "221": 1}

ORDER = (0, 2, 1, 6, 3, 4, 8, 5, 7)   # Dungeons, bei denen es öfter nicht aufgeht, zuerst; D7 zuletzt, es rechnet am längsten (Kugelweg)
DISTRIBUTE_ITERS = 200000
TEMPERATURE = 3.6   # _distribute: wie leicht schlechtere Zwischenschritte angenommen werden. Kleiner = schneller, aber
# unter etwa 3 landen einzelne neutrale Räume (z.B. 1BA) auffällig oft in D7, weil sie dort die genaue Raumzahl auffüllen
GROUPED_ATTEMPTS = 12   # Versuche je Gruppierung (Stufe "Grouped")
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
            grp = [r for r in grp if r in room_unit]   # 17C fehlt, wenn es keine 2D-Sektionen gibt (sidescroll._without_2d)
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
        lobbies = _lobby_units()
        for n, un in units.items():
            data = SOURCES[un.src]
            if n in lobbies:
                continue
            if "fixed" in un.u or un.orig == data.ENTRANCE[0] or un.rooms & HOME_ROOMS or un.rooms & getattr(data, "HOME_EXTRA", set()):
                home.add(find(n))
        self.members = {}
        for n in units:
            self.members.setdefault(find(n), []).append(n)
        self.home = {b for b in self.members if find(b) in home}
        self.units = units
        # Sidescroller Shuffle "Gemischt": Treppen (Enden) je Block: [(Bereich, Sektion, Seite)]
        self.ends = {}
        if _MIXED is not None:
            for d, unit, area, sec, side in _MIXED.pool_ends():
                n = gname(d, PRE_RENAME.get((d, unit, area), unit))
                n = n if n in units else gname(d, unit)
                self.ends.setdefault(find(n), []).append(((n, area), sec, side))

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
DOOR_RESERVE = 2   # umwandelbare Ausgänge über die Schlüsseltüren hinaus
# Stufe "Grouped": In kleinen Gruppen gäbe es mit der vollen Reserve oft gar keine Lösung
GROUPED_SPOT_RESERVE, GROUPED_DOOR_RESERVE = 1, 0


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
            if s[3] == "boss":   # die Nightmare-Tür verbraucht oben einen umwandelbaren Ausgang (bossdoor.py)
                conv[0] -= 1
            if s[3] in L.CONVERTIBLE and s[0] not in water and data.WIDTHS.get(s[0], 2) != 1:
                conv["OULR".index(s[2])] += 1
    return locks, conv, spots, pegs, switches


# Nur direkte Treppen (sidescroll.DIRECT): D7 lädt für die Seitenansicht andere Kacheln, im Farb-Dungeon gibt es keine
DIRECT_ONLY = (7, 0)


def _barred(blocks):
    """Dungeon -> Blöcke, die dort nicht hineindürfen.
    Farb-Dungeon und D7: keine Blöcke, an denen eine Seitenansicht fest hängt (DIRECT_ONLY). Einzelne Treppen schon, im Farb-Dungeon
    nur die aus D7. Dazu
    im Farb-Dungeon keine Räume mit Miniboss-Portal.
    Farb-Dungeon: keine Schalterblöcke (in 304 steht ein Kristallschalter, den die Logik nicht als Schalter zählt).
    D7: keine Räume, in denen die Kugel falsch aussähe oder in tiefem Wasser oder Lava verschwinden könnte."""
    result = {0: set(), 7: set()}
    pres = bossdoor.pre_units() if _FREE_PRE else ()   # Boss-Vorräume auch dann nicht nach D7
    for b, names in blocks.members.items():
        present = set(names)
        units = [blocks.units[n] for n in names]
        if any(sv[2] in present for sv in blocks.sideviews) or any(e[2] == "K" for e in blocks.ends.get(b, ())):
            result[0].add(b)
            result[7].add(b)
        if any(e[1].dungeon != 7 for e in blocks.ends.get(b, ())):
            result[0].add(b)
        if any(gname(un.src, p[0][0]) in present for un in units for p in SOURCES[un.src].PORTALS):
            result[0].add(b)
        if any(isinstance(r, str) and r.startswith("PEGS") for un in units for e in un.u["inner"] for r in e[2:]):
            result[0].add(b)
        if any(un.rooms & (NO_BALL_SPRITE | NO_BALL_WATER) or un.orig in pres for un in units):
            result[7].add(b)
    return result


def _distribute(blocks, rnd, iters=DISTRIBUTE_ITERS, group=None):
    """Ordnet jeden beweglichen Block einem Dungeon zu. Ziel: in jedem Dungeon gehen oben/unten und
    links/rechts (Land und Wasser getrennt) genau auf, und die Raumanzahl bleibt in den Grenzen.
    group: Dungeon -> Dungeons, mit denen er Räume tauscht (Stufe "Grouped"), None = alle mit allen."""
    units = blocks.units
    hosts = sorted({un.src for un in units.values()})
    vanilla = {d: sum(len(units[n].rooms) for n in units if units[n].src == d) for d in hosts}
    lo = {d: round(vanilla[d] * SIZE_LOW) for d in hosts}
    hi = {d: round(vanilla[d] * SIZE_HIGH) for d in hosts}
    # D7/D8 und der Farb-Dungeon liegen in eigenen Raumgruppen: dort müssen genau so viele Räume landen, wie Plätze frei werden
    # (ohne 2D-Sektionen bleiben deren Räume auf ihren Plätzen liegen, unbenutzt)
    no_2d = _MIXED is not None and _MIXED.mode == "none"
    places = {d: vanilla[d] + sum(len(cells) for cells, _ in (SIDEVIEW if no_2d else _SIDEVIEW_ALL).get(d, ())) for d in hosts if group_of(d) != 1}
    direct_only = tuple(places) if no_2d else DIRECT_ONLY
    barred = _barred(blocks)

    home_of = {b: blocks.src(b) for b in blocks.members}
    partners = {b: group[home_of[b]] if group else hosts for b in blocks.members}   # Dungeons, in die der Block darf

    def allowed(b, d):
        return d in partners[b] and (d not in barred or b not in barred[d])

    def deal(some):
        """1:1 tauschen, je Gruppe getrennt. None: ein Block landet, wo er nicht hindarf"""
        result = {}
        for part in sorted({tuple(partners[b]) for b in some}):
            mine = [b for b in some if tuple(partners[b]) == part]
            to = [home_of[b] for b in mine]
            for _ in range(100):
                rnd.shuffle(to)
                if all(allowed(b, d) for b, d in zip(mine, to)):
                    break
            else:
                return None
            result.update(zip(mine, to))
        return result
    vec = {b: _vector(units, blocks.members[b]) for b in blocks.members}
    info = {b: _block_info(units, blocks.members[b]) for b in blocks.members}
    size = {b: blocks.room_count(b) for b in blocks.members}
    movable = [b for b in blocks.members if b not in blocks.home]
    assign = {b: blocks.src(b) for b in blocks.home}
    # Minibossräume tauschen nur untereinander, so bleibt es bei einem je Dungeon
    minibosses = [b for b in movable if any(units[n].rooms & MINIBOSS_ROOMS for n in blocks.members[b])]
    assert len(minibosses) == len(MINIBOSS_ROOMS)
    # Eingangsräume ebenso
    lobby_units = _lobby_units()
    lobbies = [b for b in movable if any(n in lobby_units for n in blocks.members[b])]
    assert len(lobbies) == len(LOBBIES) and all(len(blocks.members[b]) == 1 for b in lobbies), "Eingangsräume hängen an anderen Räumen"
    # Boss-Vorräume: 1:1 zwischen den Dungeons aus PRE_BOSS getauscht (jeder liegt danach unter einem Bossraum)
    pre_units = _pre_units()
    pres = [b for b in movable if any(n in pre_units for n in blocks.members[b])]
    assert len(pres) == len(_PRE), "Boss-Vorräume hängen an anderen Räumen"
    for some in (minibosses, lobbies, pres):
        dealt = deal(some)
        if dealt is None:
            return None
        assign.update(dealt)
    movable = [b for b in movable if b not in assign]
    for b in [b for b in movable if any(units[n].rooms & SPREAD_ROOMS for n in blocks.members[b])]:
        assign[b] = rnd.choice([d for d in hosts if allowed(b, d)])
        movable.remove(b)
    for b in movable:
        assign[b] = rnd.choice(partners[b])
        while not allowed(b, assign[b]):
            assign[b] = rnd.choice(partners[b])

    # Je Dungeon aufsummiert: Seiten-Überschuss (4), umwandelbare Ausgänge (4), Räume, Schlüsselblöcke, Item-Plätze,
    # Räume mit Schalterblöcken, Räume mit Kristallschalter, Seitenansicht-Räume, Treppen-Enden ("Gemischt": je zwei Enden
    # kommt eine Sektion mit zwei Räumen mit oder eine der direkten Verbindungen)
    def block_row(b):
        ends = len(blocks.ends.get(b, ()))
        return vec[b] + info[b][1] + [size[b], info[b][0], info[b][2], info[b][3], info[b][4],
                                      sum(len(sv[1]) for sv in blocks.sideviews_of(b)), ends]
    row = {b: block_row(b) for b in blocks.members}

    row = {b: tuple(r) for b, r in row.items()}
    extra_keys = {d: _extra_keys(d) for d in hosts}
    spot_reserve, door_reserve = (GROUPED_SPOT_RESERVE, GROUPED_DOOR_RESERVE) if group else (SPOT_RESERVE, DOOR_RESERVE)
    key_doors = {d: [_key_doors(d, n) for n in range(80)] for d in hosts}   # nach Zahl der Schlüsselblöcke

    # Direkte Verbindungen gibt es nur in den Gruppen von D7 und D3 (ohne Gruppen überall)
    n_direct = {d: len(_direct_in(group and group[d])) if _MIXED is not None else 0 for d in hosts}

    def direct_need(d, agg):
        """So viele direkte Verbindungen braucht der Dungeon, damit die Raumzahl aufgeht (nur Dungeons in places)"""
        n, side, ends = agg[8], agg[13], agg[14]
        return ends // 2 if d in direct_only else (n + side + ends - places[d]) // 2

    def host_cost(d, agg):
        v0, v1, v2, v3, up, down, left, right, n, locks, spots, pegs, switches, side, ends = agg
        # Genug umwandelbare Ausgänge für die Schlüsseltüren (mit etwas Reserve)
        doors = key_doors[d][locks]
        short = doors + door_reserve - (up if up < down else down) - (left if left < right else right)
        if short < 0:
            short = 0
        # Genug Item-Plätze für die Dungeon-Items (Schlüssel, Nightmare Key, Karte, Kompass, Steinschnabel)
        # plus Reserve
        need = locks + doors + extra_keys[d] + 4 + spot_reserve - spots
        if need > 0:
            short += need
        # Schalterblöcke nur in Dungeons mit Kristallschalter
        if pegs and not switches:
            short += 2
        if d in places:
            most = 2 * min(n_direct[d], ends // 2)
            if d in direct_only:
                short += abs(n + side - places[d]) + (ends - most if ends > most else 0)
            else:
                more = n + side + ends - places[d]   # so viele Räume zu viel, wenn jede Verbindung eine Sektion ist
                short += -more if more < 0 else more % 2 if more <= most else more - most
        short += ends % 2   # "Gemischt": Treppen-Enden gehen paarweise auf
        cost = 10 * (abs(v0) + abs(v1) + abs(v2) + abs(v3)) + 5 * short
        if n < lo[d]:
            cost += 3 * (lo[d] - n)
        elif n > hi[d]:
            cost += 3 * (n - hi[d])
        return cost

    agg = {d: (0,) * 15 for d in hosts}
    for b, d in assign.items():
        agg[d] = tuple(map(add, agg[d], row[b]))
    cost = {d: host_cost(d, agg[d]) for d in hosts}
    random, exp = rnd.random, math.exp

    def anneal(part):
        """Räume innerhalb einer Gruppe von Dungeons tauschen, bis dort alles aufgeht (True) oder die Versuche verbraucht sind"""
        inside = set(part)
        mov, mini, lob, pre = ([b for b in some if home_of[b] in inside] for some in (movable, minibosses, lobbies, pres))
        total = sum(cost[d] for d in part)
        n_movable, n_hosts = len(mov), len(part)
        for _ in range(iters):
            if total == 0:
                return True
            step = random()
            if step < 0.5:
                b = mov[int(random() * n_movable)]
                d_old, d_new = assign[b], part[int(random() * n_hosts)]
                if d_old == d_new or not allowed(b, d_new):
                    continue
                r = row[b]
                na = tuple(map(sub, agg[d_old], r))
                nb = tuple(map(add, agg[d_new], r))
                c = None
            else:
                some = mini if step > 0.98 else pre if step > 0.96 else lob if step > 0.95 else mov
                if not some:
                    continue
                b, c = some[int(random() * len(some))], some[int(random() * len(some))]
                d_old, d_new = assign[b], assign[c]
                if d_old == d_new or not allowed(b, d_new) or not allowed(c, d_old):
                    continue
                r = tuple(map(sub, row[b], row[c]))
                na = tuple(map(sub, agg[d_old], r))
                nb = tuple(map(add, agg[d_new], r))
            ca, cb = host_cost(d_old, na), host_cost(d_new, nb)
            delta = ca + cb - cost[d_old] - cost[d_new]
            # Schlechtere Schritte nach ihrer Größe zulassen
            if delta <= 0 or random() < exp(-delta / TEMPERATURE):
                agg[d_old], agg[d_new] = na, nb
                cost[d_old], cost[d_new] = ca, cb
                total += delta
                assign[b] = d_new
                if c is not None:
                    assign[c] = d_old
        return False

    parts = sorted({tuple(p) for p in group.values()}) if group else [tuple(hosts)]
    if not all(anneal(part) for part in parts):
        return None
    blocks.direct = {}
    if _MIXED is not None:
        blocks.direct = {d: direct_need(d, agg[d]) for d in places}
        for part in parts:
            rest = n_direct[part[0]] - sum(blocks.direct.get(d, 0) for d in part)
            if not 0 <= rest <= sum(agg[d][14] // 2 for d in part if d not in places):
                return None
    return assign


def _place(blocks, assign, rnd, free=None):
    """Rasterpositionen: Einheiten, die zu Hause bleiben, behalten ihre Position; alles andere kommt
    auf freie Zellen (Form der Einheit bleibt erhalten, Seitenansicht-Paare nebeneinander).
    Ergebnis: (Einheit -> (Dungeon, Position), [(Dungeon, Position, cells)] für Seitenansichten) oder None."""
    units = blocks.units
    unit_pos = {}
    sv_pos = []
    pre_units = _pre_units()
    lobby_units = _lobby_units()
    for d in sorted(set(assign.values())):
        used = set()
        todo = []
        for b, h in assign.items():
            if h != d:
                continue
            for n in blocks.members[b]:
                un = units[n]
                if n in pre_units:   # Boss-Vorraum: immer an der Stelle des Vorraums dieses Dungeons
                    x, y = _PRE[d][4]
                    unit_pos[n] = (d, (x, y))
                    used.add((x, y))
                elif n in lobby_units:   # Eingangsraum: an der Stelle des Eingangsraums dieses Dungeons
                    x, y = SOURCES[d].UNITS[SOURCES[d].ENTRANCE[0]]["pos"]
                    unit_pos[n] = (d, (x, y))
                    used.add((x, y))
                elif un.src == d:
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
        # "Gemischt": Sektionen, die keinem Block gehören (siehe _pair)
        todo += [(None, cells) for cells in (free or {}).get(d, ())]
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


def _direct_in(part):
    """Direkte Verbindungen, die in diese Gruppe von Dungeons gehören (None: alle)"""
    return [sec for sec in _MIXED.direct() if part is None or sec.dungeon in part]


def _pair(blocks, assign, rnd, group=None):
    """Sidescroller Shuffle "Gemischt": In jedem Dungeon die Treppen-Enden zu Paaren verbinden und jedem Paar eine
    Sektion aus dem Pool aller Dungeons (group: nur denen seiner Gruppe) geben. Die erste Treppe eines Paars führt ins linke Ende.
    Dazu kommen die sieben direkten Verbindungen (sidescroll.DIRECT, Sektionen ohne Räume): blocks.direct sagt, wie viele davon D7, D8 und
    der Farb-Dungeon brauchen (_distribute), der Rest landet irgendwo in den übrigen Dungeons (group: je Gruppe die von D7 und D3).
    Ergebnis: ([(Dungeon, (Sektion, Seite), (Sektion, Seite), Sektion)], {Dungeon: [cells]}, {Dungeon: [feste Verbindungen]})"""
    by_host = {}
    for b, ends in sorted(blocks.ends.items(), key=lambda kv: str(kv[0])):
        by_host.setdefault(assign[b], []).extend(ends)
    pool = _MIXED.pool()
    rnd.shuffle(pool)
    direct = list(_MIXED.direct())
    rnd.shuffle(direct)
    stair = lambda e: (e[1].dungeon,) + (e[1].stair_l if e[2] == "L" else e[1].stair_r)
    pairs, free, links, connector = [], {}, {}, None
    todo = []   # [Dungeon, Ende, Ende, direkt?]
    for d in sorted(by_host):
        ends = by_host[d]
        assert len(ends) % 2 == 0, f"D{d}: ungerade Anzahl Treppen"
        basement = next((e for e in ends if e[2] == "K"), None)
        if basement is not None:   # Verbinder unter dem D1-Bossraum: an irgendeine Treppe außer seiner eigenen (10B)
            # Von dort gibt es kein Zurück: nur Treppen, von denen man in jeder Stellung der Schalterblöcke weg kommt
            others = [e for e in ends if e[1] is not basement[1] and sidescroll.stair_ways(stair(e))[1] == {0, 1}]
            if not others:
                return None
            exit_ = rnd.choice(others)
            ends = [e for e in ends if e is not basement and e is not exit_]
            connector = exit_[1:]
            links.setdefault(d, []).append((basement[0], exit_[0], None, None))
        for n in range(100):   # möglichst keine Sektion, deren beide Enden im selben Raum herauskommen
            rnd.shuffle(ends)
            two = [(ends[i], ends[i + 1]) for i in range(0, len(ends), 2)]
            if all(sidescroll.pair_ok(stair(a), stair(b)) and (a[0][0] != b[0][0] or n > 50) for a, b in two):
                break
        else:
            return None
        todo += [[d, a, b, False] for a, b in two]
    # Direkte Verbindungen verteilen
    for d, count in blocks.direct.items():
        for t in rnd.sample([t for t in todo if t[0] == d], count):
            t[3] = True
    for part in sorted({tuple(p) for p in group.values()}) if group else [None]:
        rest = len(_direct_in(part)) - sum(n for d, n in blocks.direct.items() if part is None or d in part)
        for t in rnd.sample([t for t in todo if t[0] not in blocks.direct and (part is None or t[0] in part)], rest):
            t[3] = True
    # Treppe, von der man je nach Stellung nicht mehr weg kommt (202): hinüber ohne Items, also direkt oder durch eine Sektion ohne Bedingung
    todo.sort(key=lambda t: not any(sidescroll.trap(stair(e)) for e in t[1:3]))
    for t in todo:
        d, a, b, is_direct = t
        if is_direct:
            sec = direct.pop()
        else:
            some = [s for s in pool if group is None or s.dungeon in group[d]]
            if any(sidescroll.trap(stair(e)) for e in (a, b)):
                ways = [(s, x, y) for s in some for x, y in ((a, b), (b, a))
                        if not (sidescroll.trap(stair(x)) and s.l_to_r) and not (sidescroll.trap(stair(y)) and s.r_to_l)]
                if not ways:
                    return None
                sec, a, b = rnd.choice(ways)
            else:
                sec = some[-1]
            pool.remove(sec)
            free.setdefault(d, []).append({(0, 0): sec.left, (1, 0): sec.right})
        pairs.append((d, a[1:], b[1:], sec))
        links.setdefault(d, []).append((a[0], b[0], sec.l_to_r, sec.r_to_l))
    assert not pool and not direct
    return pairs, free, links, connector


def _merge(host, units, names, unit_pos, extra_links=()):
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
    lobby_units = _lobby_units()
    lobby = [n for n in names if n in lobby_units]
    assert len(lobby) == (host in LOBBIES), f"D{host}: {len(lobby)} Eingangsräume"
    out.ENTRANCE = _area(lobby_units[lobby[0]], SOURCES[lobby_units[lobby[0]]].ENTRANCE) if lobby else _area(host, base.ENTRANCE)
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

    out.WIDTHS, out.SPAN_EXTEND, out.ARRIVAL_SHIFT, out.ARRIVAL_ROOM = {}, {}, {}, {}
    out.WATER_SLOTS, out.EXTRA_EXITS = [], []
    out.FIXED_LINKS, out.PORTALS = [], []
    out.REQUIRED_AREAS, out.EARLY_AREAS, out.SAME_FLOOR, out.SWITCHES = {}, [], [], []
    out.MOVE_ENTITIES, out.EXTRA_BLOCKS, out.NO_BOMB = {}, {}, set()
    out.ARRIVAL_EXACT, out.PEG_LANES = set(), set()
    slot_ids = {s[0] for n in names for s in units[n].u["slots"]}
    rooms = {r for n in names for r in units[n].rooms}
    for s in srcs:
        d = SOURCES[s]
        for k, v in getattr(d, "WIDTHS", {}).items():
            if k in slot_ids:
                out.WIDTHS[k] = v
        for attr in ("SPAN_EXTEND", "ARRIVAL_SHIFT", "ARRIVAL_ROOM"):
            for k, v in getattr(d, attr, {}).items():
                if k in slot_ids:
                    getattr(out, attr)[k] = v
        out.WATER_SLOTS += [x for x in getattr(d, "WATER_SLOTS", ()) if x in slot_ids]
        out.NO_BOMB |= {x for x in getattr(d, "NO_BOMB", ()) if x in slot_ids}
        out.ARRIVAL_EXACT |= {x for x in getattr(d, "ARRIVAL_EXACT", ()) if x in slot_ids}
        out.PEG_LANES |= {x for x in getattr(d, "PEG_LANES", ()) if x in slot_ids}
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
    out.FIXED_LINKS += list(extra_links)   # "Gemischt": Treppen über Sektionen (_pair)
    if hasattr(base, "BOSS_BACK"):   # Nightmare-Tür gemischt (bossdoor.py)
        out.BOSS_BACK = base.BOSS_BACK
    if hasattr(base, "BOSS_EXIT"):
        out.BOSS_EXIT = base.BOSS_EXIT
    if host in _PRE:   # Nightmare-Tür: Vorraum (aus welchem Dungeon auch immer) -> Bossweg dieses Dungeons
        pre_units = _pre_units()
        pre = [n for n in names if n in pre_units]
        assert len(pre) == 1, f"D{host}: {len(pre)} Boss-Vorräume"
        door = _PRE[pre_units[pre[0]]][1]
        _, _, (bu, ba), back, _ = _PRE[host]
        out.FIXED_LINKS.append(((pre[0], door), (gname(host, bu), ba), "NIGHTMARE", back))
    out.STAIR_HOLE = any(getattr(SOURCES[units[n].src], "STAIR_HOLE", False) for n in names if n == "21A")
    if hasattr(base, "ROUTES"):   # D7: Wege ohne Etagenwechsel (Kugel, Drei Gleiche); diese Räume bleiben dort
        out.ROUTES, out.DROPS = base.ROUTES, base.DROPS
        out.ALT_ROOMS = base.ALT_ROOMS
        out.GATE = (gname(host, base.GATE[0]),) + base.GATE[1:]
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
        Platz eines Raums, der die neue Gruppe verlässt. Minibossräume bekommen den Platz eines Minibossraums: Der Magpie-Autotracker
        liest dort den Miniboss aus der ROM und bricht ab, wenn der Raum keine Gegner hat."""
        from patches.enemies import MINIBOSS_ROOMS
        mini = set(MINIBOSS_ROOMS.values())
        host = self.host_of_room()
        self.slots = {r: r for r in host}
        rooms = [ENTRANCE_ROOM[d] for d in LOBBIES]
        self.lobbies = {host[r]: r for r in rooms}   # Dungeon -> sein Eingangsraum (Original-Nummer)
        self.slots.update((r, ENTRANCE_ROOM[d]) for d, r in self.lobbies.items())
        for group in (1, 2, 3):
            def order(r):
                return r not in mini, r
            coming = sorted((r for r, d in host.items() if group_of(d) == group and r >> 8 != group and r not in rooms), key=order)
            leaving = sorted((r for r, d in host.items() if group_of(d) != group and r >> 8 == group and r not in rooms), key=order)
            assert len(coming) == len(leaving), "Raumgruppen gehen nicht auf"
            assert all((a in mini) == (b in mini) for a, b in zip(coming, leaving)), "Minibossräume gehen nicht auf"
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


def _groups(rnd):
    """Stufe "Grouped": drei Dreiergruppen. Dungeon -> alle Dungeons seiner Gruppe"""
    order = list(HOSTS)
    rnd.shuffle(order)
    return {d: sorted(part) for part in (order[:3], order[3:6], order[6:]) for d in part}


def generate(rnd, attempts=400, sources=None, sideview=None, mixed=None, dropdowns=False, grouped=False,
             bossdoors=False, instruments=False):
    """Erzeugt Layouts für alle Dungeons. Rückgabe: {Dungeon: DoorLayout}; jedes Layout trägt .full (FullPlan).
    sources/sideview: geänderte Dungeon-Daten und Seitenansicht-Zuordnung (Sidescroller Shuffle, doorshuffle/sidescroll.py);
    gelten nur während dieses Aufrufs. dropdowns: Löcher mischen (doorshuffle/dropdown.py). grouped: Räume nur innerhalb
    zufälliger Gruppen tauschen (_groups). bossdoors: Nightmare-Türen mischen, instruments: auch die Instrumente-Räume
    (doorshuffle/bossdoor.py)."""
    global SOURCES, SIDEVIEW, _MIXED, _PRE, _FREE_PRE
    saved = SOURCES, SIDEVIEW, _MIXED, _PRE, _FREE_PRE
    connector = dropdowns and mixed is not None and mixed.mode == "mixed"
    _FREE_PRE = bossdoors
    if bossdoors:
        _PRE = {}
        SOURCES = bossdoor.split_sources(sources or SOURCES, connector, instruments)
    else:
        _PRE = pre_boss(connector)
        SOURCES = _split_bossweg(sources or SOURCES, _PRE)   # Boss-Vorräume als eigene, wandernde Einheiten
    if dropdowns:
        SOURCES = dropdown.split_sources(SOURCES, connector)
    if mixed is not None:
        mixed.with_connector = connector
        # Treppen von D7: kommen zu allen anderen (_pair)
        mixed.free7 = True
        data = SimpleNamespace(**{k: v for k, v in vars(SOURCES[7]).items() if not k.startswith("_")})
        data.FIXED_LINKS = [fl for fl in data.FIXED_LINKS if fl[0][1] != "treppe" or fl[1][1] != "treppe"]
        SOURCES = {**SOURCES, 7: data}
    SIDEVIEW = sideview or SIDEVIEW
    if connector:   # 11A/11B hängt nur noch am Bossraum
        SIDEVIEW = {**SIDEVIEW, 1: [(cells, (0x106,) if 0x106 in rooms else rooms) for cells, rooms in SIDEVIEW[1]]}
    _MIXED = mixed
    try:
        return _generate(rnd, attempts, dropdowns, grouped)
    finally:
        SOURCES, SIDEVIEW, _MIXED, _PRE, _FREE_PRE = saved


def _generate(rnd, attempts, dropdowns=False, grouped=False):
    units = _load(HOSTS)
    blocks = _Blocks(units)
    group = None
    for attempt in range(attempts):
        if grouped and attempt % GROUPED_ATTEMPTS == 0:   # geht eine Gruppierung nicht auf, neue würfeln
            group = _groups(rnd)
        assign = _distribute(blocks, rnd, group=group)
        if assign is None:
            continue
        stairs = _pair(blocks, assign, rnd, group) if _MIXED is not None else ([], {}, {}, None)
        if stairs is None:
            continue
        pairs, free, links, connector = stairs
        placed = None
        for _ in range(20):
            placed = _place(blocks, assign, rnd, free)
            if placed is not None:
                break
        if placed is None:
            continue
        unit_pos, sv_pos = placed
        plan = FullPlan(unit_pos, sv_pos, units)
        plan.sidescroll_pairs = pairs
        plan.sidescroll_connector = connector
        plan.groups = group
        plan.assign_slots()
        layouts = {}
        try:
            for d in ORDER:
                names = [n for n in units if unit_pos[n][0] == d]
                holes = dropdown.assign(rnd, d, names, units, gname) if dropdowns else []
                data = _merge(d, units, names, unit_pos, tuple(links.get(d, ())) + tuple(dropdown.links(holes)))
                data.HOLES = holes
                data.SQ_AREAS = sorted({h.target[:2] for h in holes})
                if d == 1 and dropdowns and not (_MIXED is not None and _MIXED.mode == "none"):
                    data.BOSS_HOLES = True   # die Löcher im Bossraum führen bei jedem Boss in den Verbinder
                    if connector is not None:
                        data.SQ_AREAS.append(("D1_bossweg", "basement"))
                # Instrumente-Räume gemischt: öfter versuchen (der Teil hinter dem Boss schränkt ein)
                lay = L.generate_data(rnd, data, d, attempts=130 if hasattr(data, "BOSS_EXIT") else 50)
                lay.full = plan
                layouts[d] = lay
        except L.DoorShuffleFailed:
            continue
        return {d: layouts[d] for d in HOSTS}
    raise L.DoorShuffleFailed("Kein gültiges Full-Layout gefunden")

# Gebietsnamen der Dungeons wie in checkMetadata.py
DUNGEON_AREA = {1: "Tail Cave", 2: "Bottle Grotto", 3: "Key Cavern", 4: "Angler's Tunnel", 5: "Catfish's Maw",
                6: "Face Shrine", 7: "Eagle's Tower", 8: "Turtle Rock", 0: "Color Dungeon"}


def fix_metadata(layouts, iteminfo_list):
    """Hinweise und Spoiler-Log nennen das Gebiet eines Checks (checkMetadata.py, nach Original-Raum). Bei "Full" liegt
    ein Dungeon-Raum oft in einem anderen Dungeon: dann dessen Namen nehmen. Die Tabelle selbst bleibt unverändert
    (die Web-Oberfläche erzeugt mehrere Seeds im selben Prozess), jeder betroffene Check bekommt eigene Metadaten."""
    from checkMetadata import CheckMetadata
    plan = full_plan(layouts)
    if plan is None:
        return
    host = plan.host_of_room()
    names = set(DUNGEON_AREA.values())
    for ii in iteminfo_list:
        md = ii.metadata
        if md.area not in names or not ii.nameId.startswith("0x"):
            continue
        try:
            room = int(ii.nameId[2:].split("-")[0], 16)
        except ValueError:
            continue
        d = host.get(room)
        if d is not None and DUNGEON_AREA[d] != md.area:
            ii.metadata = CheckMetadata(md.name, DUNGEON_AREA[d])

