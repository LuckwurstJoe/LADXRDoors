"""Sidescroller Shuffle: die 2D-Sektionen (Seitenansichten unter Treppen) werden neu verteilt.

Eine Sektion besteht aus zwei Seitenansicht-Räumen nebeneinander (Ende L und Ende R). Jedes Ende hat genau einen Warp
hinaus zu seinem Treppenraum, und der Treppenraum hat genau einen Warp hinein. Ein "Platz" ist das Treppenpaar einer
Original-Sektion: Treppe L führt ins linke Ende, Treppe R ins rechte. Beim Mischen bekommt jeder Platz eine andere
Sektion; die Treppe L führt dann ins linke Ende der neuen Sektion (Stufe 1: Ausrichtung bleibt).

Wer was mitbringt:
  - Sektion: ihre Räume, die Einstiegsposition in jedes Ende (aus dem Warp des Original-Treppenraums) und die
    Bedingung je Laufrichtung (L->R, R->L).
  - Treppenraum: die Ankunftsposition beim Herauskommen (aus dem Warp des Original-Endes) und die Bedingungen
    bis zur Treppe (stehen schon als Bereiche in den Dungeon-Daten, z.B. D4 167 "treppe": Kachel-Puzzle). Einzige
    Ausnahme: D8 25E, dort steckt der Mimic in der festen Verbindung; er wird hier als eigener Bereich "treppe"
    herausgezogen (STAIR_REQ).

Nicht gemischt werden:
  - Bosswege: D1 11A/11B, D4 1EF/1FF (Angler Fish). D2 13A/13B (Weg zum Boss) wird dagegen gemischt.
  - Sonderenden: D5 1A2/1A3 (Abtauchen aus 18D), D4 17C/17D (Loch in 169)
D7 hat keine Sektionen, seine fünf Treppenpaare führen direkt von Raum zu Raum, in D3 gibt es zwei solche Paare. Bei "mixed" werden sie in
"Basic" im eigenen Dungeon neu verbunden (D7: STAIRS7, D3: zusammen mit der einen Sektion). Bei "Grouped" und "Full" kommen sie zu den
übrigen Treppen: Es gibt dann neben den Sektionen sieben direkte Verbindungen (DIRECT), die irgendwo zwei Treppen verbinden (bei "Grouped"
in der Gruppe, aus der sie stammen). In D7 und im Farb-Dungeon gibt es nur direkte, dort lädt das Spiel keine Seitenansicht.
"none": Alle Sektionen fallen weg, jede Treppe führt direkt zu einer anderen (UNDER). Damit das überall aufgeht, ändern sich einige Räume
(_without_2d für die Logik, _remove_2d für die ROM): Die Löcher bei Moldorm (106) sind normale Gruben und die Leiter in 10B ist weg. In D4 169
sind die Löcher fester Boden, der Schlüssel bleibt dort liegen, und die Leiter in 16A ist weg. D5 18D hat nur seichtes Wasser und statt der
Tauchstelle eine Treppe. In 2D bleiben nur die Kämpfe gegen Angler Fish und Evil Eagle.
D1 118/119 und D3 1AA/1AB sind dabei, aber allein in ihrem Dungeon: Bei "Im Dungeon" bleiben sie liegen.

Fest eingebaute Abfragen auf Seitenansicht-Räume (patches/roomMix.py ROOM_CHECKS: 02:6CD1, 02:6D1F, 02:6DCC,
02:507A, 03:4943) betreffen nur 1A3, 13B, 265 und Räume außerhalb der Dungeons. 13B und 265 (Plattformen) bleiben Teil ihrer
Sektion und nehmen die Abfrage mit; 1A3 wird nicht gemischt.

Die Dungeon-Daten (d1.py ... d8.py) werden nie verändert: Für einen Seed entstehen Kopien mit neuen FIXED_LINKS
(sources()). Ohne die Option wird keine Zufallszahl gezogen, Seeds bleiben gleich.
"""
from types import SimpleNamespace

from . import d0, d1, d2, d3, d4, d5, d6, d7, d8

MODULES = {1: d1, 2: d2, 3: d3, 4: d4, 5: d5, 6: d6, 7: d7, 8: d8, 0: d0}
# Option "sidescrollers": Vanilla = alles wie im Original, Sections ("dungeon") = Treppenpaare bleiben, nur
# die Sektionen darunter tauschen im eigenen Dungeon, Mixed = Treppen und Sektionen frei über alle Dungeons (bei Basic: im eigenen Dungeon, basic.py)
# None = wie Mixed, nur ohne Sektionen: jede Treppe führt direkt zu einer anderen
MODES = ("vanilla", "dungeon", "mixed", "none")
FREE_STAIRS = ("mixed", "none")   # Stufen, bei denen die Treppen einzeln wandern
# Merker in der ROM ($37:7FFF) für den Tracker: nur die Stufe, keine Verbindungen. 0 (ältere ROM) = Mixed
ROM_FLAG = 0x3FFF
ROM_MODE = {"vanilla": 1, "dungeon": 2, "mixed": 3, "none": 4}


class Section:
    def __init__(self, dungeon, name, left, right, stair_l, stair_r, l_to_r, r_to_l, stair_rooms=None):
        self.dungeon = dungeon
        self.name = name
        self.left, self.right = left, right        # Seitenansicht-Räume (Ende L, Ende R)
        self.stair_l, self.stair_r = stair_l, stair_r   # (Einheit, Bereich) der Original-Treppen
        self.l_to_r, self.r_to_l = l_to_r, r_to_l  # Bedingung je Laufrichtung (None = keine)
        # Treppenräume; nur anzugeben, wenn die Einheit nicht wie der Raum heißt (z.B. D2 "bossweg" = 12D)
        self.stair_rooms = stair_rooms or (int(stair_l[0], 16), int(stair_r[0], 16))

    @property
    def rooms(self):
        return self.left, self.right

    def stair_room(self, end):
        return self.stair_rooms[0 if end == "L" else 1]

    def __repr__(self):
        return f"D{self.dungeon} {self.name}" + ("" if self.direct else f" ({self.left:03X}/{self.right:03X})")

    @property
    def direct(self):
        return self.left is None


# Mischbare Sektionen je Dungeon. Treppen L/R sind gegen die Warps der ROM geprüft (check_rom).
SECTIONS = {
    1: [Section(1, "A", 0x118, 0x119, ("101", "room"), ("103", "stairs"), None, None)],
    2: [Section(2, "A", 0x13C, 0x13D, ("129", "a4"), ("127", "a1"), "FEATHER", "FEATHER"),
        Section(2, "B", 0x13E, 0x13F, ("12C", "a1"), ("12F", "a1"), "FEATHER", "FEATHER"),
        Section(2, "C", 0x13A, 0x13B, ("bossweg", "start"), ("125", "treppe"), None, "BRACELET",   # Weg zum Boss
                stair_rooms=(0x12D, 0x125))],
    3: [Section(3, "A", 0x1AA, 0x1AB, ("14A", "a3"), ("15C", "a2"), "FEATHER_BOOTS", "FEATHER_BOOTS")],
    4: [Section(4, "A", 0x11E, 0x11F, ("172", "a2"), ("167", "treppe"), "FEATHER_BOOTS", "FEATHER_BOOTS"),   # Thwomps (ohne Stiefel Schaden)
        Section(4, "B", 0x15E, 0x15F, ("16D", "a2"), ("16E", "a1"), "FLIPPERS", "FLIPPERS")],       # unter Wasser
    5: [Section(5, "A", 0x1A8, 0x1A9, ("181", "a2"), ("19E", "a1"), "FEATHER", "FEATHER"),          # Gewichte
        Section(5, "C", 0x1A4, 0x1A5, ("18C", "a3"), ("194", "a1"), "FEATHER", "HOOKSHOT_FEATHER"),  # Goombas
        Section(5, "D", 0x1A6, 0x1A7, ("189", "a1"), ("196", "a1"), "FEATHER", "FEATHER")],         # Cheep Cheeps
    6: [Section(6, "A", 0x1D8, 0x1D9, ("1D2", "a2"), ("1C2", "treppe"), "FEATHER", "FEATHER"),
        Section(6, "B", 0x1DA, 0x1DB, ("1C3", "a2"), ("1BD", "treppe"), "FEATHER", "FEATHER"),
        Section(6, "C", 0x1DC, 0x1DD, ("1B9", "a3"), ("1BF", "a1"), "BOOTS", "BOOTS")],             # Thwimps
    8: [Section(8, "A", 0x268, 0x269, ("25E", "treppe"), ("253", "a1"), "FEATHER", "FEATHER"),
        Section(8, "B", 0x260, 0x261, ("239", "a1"), ("250", "a9"), "ROD", "FEATHER_ROD"),          # Eisblöcke
        Section(8, "C", 0x262, 0x263, ("23B", "a1"), ("251", "a2"), "ROD", "FEATHER_ROD"),          # Eisblöcke
        Section(8, "D", 0x264, 0x265, ("243", "a5"), ("237", "a2"), "FEATHER", "FEATHER"),
        Section(8, "E", 0x26A, 0x26B, ("248", "a2"), ("25F", "a6"), "FEATHER", "FEATHER"),
        Section(8, "G", 0x266, 0x267, ("231", "a1"), ("24B", "a1"), "FEATHER_AND_HOOKSHOT", "FEATHER_AND_HOOKSHOT")],
}
# Verbinder unter dem Bossraum von D1: Man fällt aus 106 in 11A, läuft nach 11B und kommt über die Leiter im Vorraum 10B
# heraus. Mit gemischten Löchern (doorshuffle/dropdown.py) und Mixed führt die Leiter an eine beliebige andere Treppe in D1, und die
# Treppe in 10B kommt zu den gemischten Treppen. Ende R = Treppe 10B, Ende "K" = Verbinder (nur full._pair).
CONNECTOR = Section(1, "Boss", 0x11A, 0x11B, ("bossweg", "basement"), ("bossweg", "fourblade"), None, None,
                    stair_rooms=(0x106, 0x10B))
# Direkte Treppen in D7 (Einheit = Raum, Bereich immer "treppe"), Paare wie im Original
STAIRS7 = (("202", "211"), ("203", "212"), ("209", "217"), ("20C", "21A"), ("21D", "22A"))
# Dieselben Treppen als "Sektionen" ohne Räume, für die gemeinsame Verteilung bei Grouped/Full
DIRECT = [Section(7, f"{a}/{b}", None, None, (a, "treppe"), (b, "treppe"), None, None) for a, b in STAIRS7] + [
    Section(3, "14C/156", None, None, ("14C", "a2"), ("156", "a1"), None, None),
    Section(3, "14D/157", None, None, ("14D", "a1"), ("157", "a2"), None, None)]


# "none": alle Treppenpaare ohne Sektion dazwischen. 18D bekommt dafür eine Treppe (_remove_2d)
DIVE = Section(5, "18D/186", None, None, ("18D", "a1"), ("186", "a2"), None, None)
DIVE_STAIR = (5, 4)   # Kachel der neuen Treppe in 18D
UNDER = [Section(s.dungeon, s.name, None, None, s.stair_l, s.stair_r, None, None, s.stair_rooms) for secs in SECTIONS.values() for s in secs] + \
    DIRECT + [DIVE]


# Bedingungen, die zur Treppe gehören und im Original in der festen Verbindung stecken:
# (Dungeon, Einheit) -> (Bereich mit der Treppe, Bereich davor, Bedingung bis zur Treppe)
STAIR_REQ = {(8, "25E"): ("treppe", "a1", "MIMIC"),     # Treppe erscheint erst nach dem Mimic
             (2, "125"): ("treppe", "a1", "POTROOM")}   # Topfraum: Gegner besiegen (das Armband gehört zur Sektion)


def _original_link(data, sec):
    """Die feste Verbindung einer Sektion in den Original-Daten (Index, Treppe L zuerst?)"""
    ends = {sec.stair_l, sec.stair_r}
    for d, extra in STAIR_REQ.items():
        if d[0] == sec.dungeon:
            ends = {(d[1], extra[1]) if e == (d[1], extra[0]) else e for e in ends}
    for i, fl in enumerate(data.FIXED_LINKS):
        if {fl[0], fl[1]} == ends:
            return i
    raise AssertionError(f"Keine feste Verbindung für {sec}")


class SidescrollPlan:
    """Ergebnis.
    "vanilla", "dungeon": placement, je Dungeon Platz (Original-Sektion) -> Sektion, die jetzt dort liegt.
    "mixed": pairs (setzt full.generate), je Paar Dungeon, die beiden Treppen-Enden (Original-Sektion, Seite) für das
    linke und rechte Ende und die Sektion, die dazwischen liegt."""

    def __init__(self, mode, placement):
        self.mode = mode
        self.placement = placement   # Dungeon -> [(Platz, Sektion)]
        self.with_connector = False  # Verbinder unter dem D1-Bossraum gelöst (nur "mixed", setzt full.generate)
        self.connector = None        # (Sektion, Seite) der Treppe, an der er herauskommt
        self.stairs7 = list(STAIRS7)  # Treppenpaare von D7 (nur "Basic", sonst stecken sie in pairs)
        self.free7 = False           # Treppen von D7 gemeinsam mit allen anderen verteilt (setzt full.generate)
        self.pairs = []              # "mixed": [(Dungeon, (Sektion, Seite), (Sektion, Seite), Sektion)]

    @property
    def free_stairs(self):
        return self.mode in FREE_STAIRS

    def direct(self):
        """Alle direkten Verbindungen (Sektionen ohne Räume)"""
        return UNDER if self.mode == "none" else DIRECT

    def direct_of(self, dungeon):
        """Direkte Verbindungen, die bei "Basic" zu den Treppen dieses Dungeons kommen (D7 hat nur solche: pair_stairs)"""
        return [] if dungeon == 7 else [sec for sec in self.direct() if sec.dungeon == dungeon]

    def pool(self):
        """Sektionen, die zwischen den Treppen verteilt werden"""
        return [] if self.mode == "none" else [sec for d in sorted(SECTIONS) for sec in SECTIONS[d]]

    def pool_ends(self):
        """[(Dungeon, Einheit, Bereich, Sektion, Seite)] aller Treppen, die zu einer Pool-Sektion führen, und der direkten aus D7"""
        ends = [(sec.dungeon, stair[0], stair[1], sec, side) for sec in self.pool() + self.direct()
                for side, stair in (("L", sec.stair_l), ("R", sec.stair_r))]
        if self.with_connector:
            ends += [(1,) + CONNECTOR.stair_r + (CONNECTOR, "R"), (1,) + CONNECTOR.stair_l + (CONNECTOR, "K")]
        return ends

    def all_pairs(self):
        if self.free_stairs:
            return list(self.pairs)
        return [(d, (slot, "L"), (slot, "R"), sec) for d in sorted(self.placement) for slot, sec in self.placement[d]]

    def moved(self):
        return [(slot, sec) for d in sorted(self.placement) for slot, sec in self.placement[d] if slot is not sec]

    def sources(self):
        """Dungeon -> Daten (Kopie mit neuen festen Verbindungen; unveränderte Dungeons: das Modul selbst)"""
        out = dict(MODULES)
        for d, pairs in self.placement.items():
            # Auch ohne Tausch neu aufbauen: Bedingungen der Sektionen gelten immer (z.B. D4 11E/11F mit Stiefeln)
            mod = MODULES[d]
            # Ohne "_"-Attribute: dort liegen zwischengespeicherte Kanten (layout._static_edges) alter Seeds
            data = SimpleNamespace(**{k: v for k, v in vars(mod).items() if not k.startswith("_")})
            data.UNITS = dict(mod.UNITS)
            links = list(mod.FIXED_LINKS)
            drop = set()
            for slot, sec in pairs + ([(sec, sec) for sec in self.direct_of(d) if sec is not DIVE] if self.free_stairs else []):
                drop.add(_original_link(mod, slot))
            for (dd, unit), (area, before, req) in STAIR_REQ.items():
                if dd == d and area not in data.UNITS[unit]["areas"]:
                    u = dict(data.UNITS[unit])
                    u["areas"] = list(u["areas"]) + [area]
                    u["inner"] = list(u["inner"]) + [(before, area, req, None)]
                    data.UNITS[unit] = u
            links = [fl for i, fl in enumerate(links) if i not in drop]
            if not self.free_stairs:   # sonst: die Verbindungen setzt full._pair je Dungeon neu
                for slot, sec in pairs:
                    links.append((slot.stair_l, slot.stair_r, sec.l_to_r, sec.r_to_l))
            data.FIXED_LINKS = links
            if self.mode == "none":
                _without_2d(d, data)
            out[d] = data
        if self.free_stairs:
            out[7] = self.stair_data(d7)
        return out

    def stair_data(self, src):
        """Kopie der Daten von D7 mit den neuen Treppenpaaren"""
        data = SimpleNamespace(**{k: v for k, v in vars(src).items() if not k.startswith("_")})
        data.FIXED_LINKS = [fl for fl in src.FIXED_LINKS if fl[0][1] != "treppe"] + \
            [((a, "treppe"), (b, "treppe"), None, None) for a, b in self.stairs7]
        data.STAIR_HOLE = True   # das Loch in 21A benutzt im Original den Warp der Treppe (dropdown.apply)
        return data

    def sideview(self, sideview):
        """full.SIDEVIEW mit den neuen Treppenräumen je Sektion. "mixed": ohne die Pool-Sektionen, die wandern
        getrennt von ihren Treppen (full._pair). "none": nur noch der Kampf gegen den Angler Fish."""
        if self.mode == "none":
            return {d: [g for g in groups if 0x1EF in g[0].values()] for d, groups in sideview.items()}
        if self.mode == "mixed":
            pool = {sec.left for sec in self.pool()}
            return {d: [g for g in groups if min(g[0].values()) not in pool] for d, groups in sideview.items()}
        stairs = {}
        for d, pairs in self.placement.items():
            for slot, sec in pairs:
                stairs[min(sec.rooms)] = (slot.stair_room("L"), slot.stair_room("R"))
        return {d: [(cells, stairs.get(min(cells.values()), rooms)) for cells, rooms in groups]
                for d, groups in sideview.items()}

    def lines(self, dungeon):
        """Spoiler-Zeilen für einen Dungeon"""
        out = []
        if self.mode == "vanilla":
            return out
        if self.free_stairs:
            for d, (sa, ea), (sb, eb), sec in self.pairs:
                if d == dungeon and sec.direct:
                    out.append("Stairs: D%d stairs %03X (from D%d) <-> stairs %03X (from D%d)" % (d, sa.stair_room(ea), sa.dungeon, sb.stair_room(eb), sb.dungeon))
                elif d == dungeon:
                    out.append("Sidescroller: D%d stairs %03X (from D%d) -> section %03X/%03X (from D%d) -> stairs %03X (from D%d)" % (
                        d, sa.stair_room(ea), sa.dungeon, sec.left, sec.right, sec.dungeon, sb.stair_room(eb), sb.dungeon))
            if dungeon == 1 and self.connector is not None:
                sec, end = self.connector
                out.append("Hole: D1 106 (boss room) -> section 11A/11B -> stairs %03X (from D%d)" % (sec.stair_room(end), sec.dungeon))
            return out
        for slot, sec in self.placement.get(dungeon, ()):
            out.append("Sidescroller: D%d stairs %03X / %03X -> section %03X/%03X%s" % (
                dungeon, slot.stair_room("L"), slot.stair_room("R"), sec.left, sec.right,
                "" if slot is sec else " (vanilla %03X/%03X)" % (slot.left, slot.right)))
        return out


def shuffle(rnd, mode):
    """Stufe 1 ("dungeon"): Sektionen innerhalb ihres Dungeons mischen.
    Stufe 2+3 ("mixed"): Treppen und Sektionen wandern getrennt, die Paare entstehen erst in full.generate (_pair), bei Basic
    in basic.generate. Hier werden dafür nur die Treppenpaare von D7 gewürfelt."""
    assert mode in MODES, mode
    if mode != "dungeon":   # Vanilla: jede Sektion auf ihrem Platz, ebenfalls ohne Zufallszahl
        plan = SidescrollPlan(mode, {d: [(sec, sec) for sec in secs] for d, secs in SECTIONS.items()})
        if mode in FREE_STAIRS and rnd is not None:
            plan.stairs7 = pair_stairs(rnd)
        return plan
    placement = {}
    for d in sorted(SECTIONS):
        secs = SECTIONS[d]
        order = list(secs)
        rnd.shuffle(order)
        placement[d] = list(zip(secs, order))
    return SidescrollPlan(mode, placement)


def _without_2d(dungeon, data):
    """"none": Dungeon-Daten (Kopie) ohne die übrigen Seitenansichten, passend zu _remove_2d"""
    units = data.UNITS
    if dungeon == 1:     # Löcher unter dem Boss sind normale Gruben, in 10B keine Leiter
        u = units["bossweg"]
        units["bossweg"] = dict(u, areas=[a for a in u["areas"] if a != "basement"], inner=[e for e in u["inner"] if "basement" not in e[:2]])
    elif dungeon == 4:   # Der Schlüssel aus 169 bleibt in 169
        del units["seite17C"]
        u = units["169"]
        units["169"] = dict(u, checks=u["checks"] + [("a1", "droppedkey", 0x169, "ZOL")])
        data.FIXED_LINKS = [fl for fl in data.FIXED_LINKS if "seite17C" not in (fl[0][0], fl[1][0])]
    elif dungeon == 5:   # 18D: überall seicht, eine Treppe statt der Tauchstelle
        units["18D"] = dict(units["18D"], areas=["a1"], inner=[])
        data.FIXED_LINKS = [fl for fl in data.FIXED_LINKS if ("18D", "w2") not in fl[:2]]


def _remove_2d(rom):
    """"none": Räume umbauen, die sonst in eine Seitenansicht führen"""
    from roomEditor import RoomEditor, Object, ObjectWarp

    def edit(room, change, extra=()):
        re = RoomEditor(rom, room)
        found = set()
        objects = []
        for obj in re.objects:
            if isinstance(obj, ObjectWarp):
                continue
            if obj.type_id in change:
                found.add(obj.type_id)
                if change[obj.type_id] is None:
                    continue
                obj.type_id = change[obj.type_id]
            objects.append(obj)
        assert found == set(change), f"Raum {room:03X}: unerwartete Objekte"
        re.objects = objects + list(extra)
        re.store(rom)
    edit(0x106, {0x1C: 0x01, 0x1E: 0xAF, 0x1F: 0xB0})   # normale Gruben wie in patches/enemies.getCleanBossRoom
    edit(0x10B, {0xBE: 0x0D})
    edit(0x16A, {0xBE: 0x0F})
    edit(0x169, {0x10: None, 0x11: None, 0x12: None, 0x13: None, 0x1C: None})
    x, y = DIVE_STAIR
    edit(0x18D, {0x0E: None}, [Object(x, y, 0xBE), ObjectWarp(1, 4, 0x186, 136, 32)])
    # Schlüssel in 169: Im Original gilt der Raum schon als erledigt, wenn der Schlüssel erscheint (er liegt dann in 17C). Jetzt wie überall
    # erst beim Aufheben.
    rom.patch(0x02, 0x1E0A, "2009", "1809")


def pair_stairs(rnd):
    """D7: Treppen zu neuen Paaren verbinden. Nicht erlaubt sind Paare, bei denen man in einer Stellung der Schalterblöcke an eine Treppe
    herankommt, dann aber auf keiner Seite wieder weg (202 mit 209 oder 212)."""
    while True:
        rooms = [r for pair in STAIRS7 for r in pair]
        rnd.shuffle(rooms)
        pairs = sorted(tuple(sorted(rooms[i:i + 2])) for i in range(0, len(rooms), 2))
        if all(pair_ok((7, a, "treppe"), (7, b, "treppe")) for a, b in pairs):
            return pairs


_ways = {}


def stair_ways(stair):
    """(Dungeon, Einheit, Bereich) -> (Stellungen der Schalterblöcke, in denen man an die Treppe kommt; Stellungen, in denen man von ihr
    weg kommt). Ohne Schalterblöcke an der Treppe beide Male alle."""
    from .layout import peg_split
    if stair not in _ways:
        d, unit, area = stair
        come, leave, pegs = set(), set(), False
        if any(s[5] == area for s in MODULES[d].UNITS.get(unit, {"slots": ()})["slots"]):   # Ausgang gleich an der Treppe (D3 14C)
            _ways[stair] = ({0, 1}, {0, 1})
            return _ways[stair]
        for a, b, fwd, back in MODULES[d].UNITS[unit]["inner"]:
            for x, y, req in ((a, b, fwd), (b, a, back)):
                if req is not False and area in (x, y):
                    peg = peg_split(req)[0]
                    pegs |= peg is not None
                    (come if y == area else leave).update((0, 1) if peg is None else (peg,))
        _ways[stair] = (come, leave) if pegs else ({0, 1}, {0, 1})
    return _ways[stair]


def pair_ok(a, b):
    """Dürfen diese beiden Treppen verbunden sein? (siehe pair_stairs)"""
    (come_a, leave_a), (come_b, leave_b) = stair_ways(a), stair_ways(b)
    return come_a | come_b <= leave_a | leave_b


def trap(stair):
    """Treppe, von der man in einer Stellung nicht wieder weg kommt (202): Der Weg hinüber darf dann keine Items brauchen"""
    come, leave = stair_ways(stair)
    return not come <= leave


def check_rom(rom):
    """Prüft, dass die Warps der ROM zu SECTIONS passen (je Treppenraum und Ende genau ein Warp, Ziele wie erwartet)."""
    for d, secs in SECTIONS.items():
        for sec in secs:
            for end, room in (("L", sec.left), ("R", sec.right)):
                stair = sec.stair_room(end)
                assert _warp(rom, stair)[1] == room, f"{sec}: Treppe {stair:03X} führt nicht nach {room:03X}"
                assert _warp(rom, room)[1] == stair, f"{sec}: Ende {room:03X} führt nicht nach {stair:03X}"


def _raw(rom, room):
    from patches.roomMix import _rooms_raw
    return _rooms_raw(rom, room)


def _warp(rom, room):
    """(Offset, Zielraum, Rohbytes) des einzigen Warps eines Raums"""
    from patches.roomMix import _warp_offsets, _group_of_map
    table, index = _raw(rom, room)
    raw = table[index]
    offs = list(_warp_offsets(raw))
    assert len(offs) == 1, f"Raum {room:03X}: {len(offs)} Warps statt einem"
    o = offs[0]
    return o, _group_of_map(raw[o + 1]) | raw[o + 2], bytes(raw[o:o + 5])


def apply(rom, plan):
    """Warps umschreiben. Muss vor patches.roomMix.apply_plan laufen (das zieht die Warps bei "Full" auf die neuen
    Plätze nach)."""
    check_rom(rom)
    rom.banks[0x37][ROM_FLAG] = ROM_MODE[plan.mode]
    if plan.mode == "vanilla":
        return
    # Erst alles lesen, dann schreiben
    entry = {}    # (Sektion, Ende) -> Warp des Original-Treppenraums (Einstiegsposition im Ende)
    exit_ = {}    # (Sektion, Ende) -> Warp des Endes (Ankunftsposition im Original-Treppenraum)
    for secs in SECTIONS.values():
        for sec in secs:
            for end, room in (("L", sec.left), ("R", sec.right)):
                entry[sec, end] = _warp(rom, sec.stair_room(end))[2]
                exit_[sec, end] = _warp(rom, room)[2]
    if plan.free_stairs:   # direkte Treppen: Ankunft wie beim Original-Partner der Treppe, zu der es geht
        arrive = {}
        for sec in DIRECT:
            for x, y in ((sec.stair_l[0], sec.stair_r[0]), (sec.stair_r[0], sec.stair_l[0])):
                w = _warp(rom, int(x, 16))
                assert w[1] == int(y, 16), f"Treppe {x} führt nicht nach {y}"
                arrive[y] = w[2]
        for a, b in () if plan.free7 else plan.stairs7:
            for x, y in ((a, b), (b, a)):
                _write(rom, int(x, 16), arrive[y])
        for sec in DIRECT:
            for end in "LR":
                exit_[sec, end] = arrive["%03X" % sec.stair_room(end)]
    if plan.mode == "none":
        originals = [sec for secs in SECTIONS.values() for sec in secs]
        for sec, old in zip(UNDER, originals):
            for end in "LR":
                exit_[sec, end] = exit_[old, end]
        exit_[DIVE, "R"] = _warp(rom, 0x1A2)[2]
        w = _warp(rom, 0x1A3)[2]
        exit_[DIVE, "L"] = bytes([w[0], w[1], w[2], DIVE_STAIR[0] * 16 + 8, DIVE_STAIR[1] * 16 + 16])
        _remove_2d(rom)
    if plan.connector is not None:
        entry[CONNECTOR, "R"] = _warp(rom, 0x10B)[2]
        exit_[CONNECTOR, "R"] = _warp(rom, 0x11B)[2]
        sec, end = plan.connector
        stair, w = sec.stair_room(end), exit_[sec, end]
        for room in CONNECTOR.rooms:   # auch 11A hat einen Warp, er wird nie benutzt
            _write(rom, room, bytes([w[0], w[1], stair & 0xFF, w[3], w[4]]))
        w = entry[CONNECTOR, "R"]
        _write(rom, stair, bytes([w[0], w[1], 0x1B, w[3], w[4]]))
    # Die Karten-Bytes bleiben die der Original-Warps: Sie passen zur Raumgruppe des Ziels (Treppe und Sektion stammen
    # im Original aus demselben Dungeon). Bei "Full" setzt roomMix danach Karte und Platz des Gastdungeons ein.
    for d, (sa, ea), (sb, eb), sec in plan.all_pairs():
        if sec.direct:   # von Treppe zu Treppe, Ankunft wie beim Verlassen der Sektion
            for (s1, e1), (s2, e2) in (((sa, ea), (sb, eb)), ((sb, eb), (sa, ea))):
                w = exit_[s2, e2]
                _write(rom, s1.stair_room(e1), bytes([w[0], w[1], s2.stair_room(e2) & 0xFF, w[3], w[4]]))
            continue
        for (stair_sec, stair_end), end, room in (((sa, ea), "L", sec.left), ((sb, eb), "R", sec.right)):
            stair = stair_sec.stair_room(stair_end)
            # Treppe -> Ende der Sektion, Einstieg wie in dieser Sektion üblich
            w = entry[sec, end]
            _write(rom, stair, bytes([w[0], w[1], room & 0xFF, w[3], w[4]]))
            # Ende -> Treppe, Ankunft wie beim Original-Ende dieser Treppe
            w = exit_[stair_sec, stair_end]
            _write(rom, room, bytes([w[0], w[1], stair & 0xFF, w[3], w[4]]))


def _write(rom, room, warp):
    table, index = _raw(rom, room)
    o = _warp(rom, room)[0]
    raw = bytearray(table[index])
    raw[o:o + 5] = warp
    table[index] = raw


def from_rom(rom, mode, with_connector=False):
    """Plan aus den Warps einer fertigen ROM (Basic) zurücklesen. mode: aus ROM_FLAG"""
    if mode == "vanilla":
        return shuffle(None, mode)
    stairs = {sec.stair_room(end): (sec, end) for secs in SECTIONS.values() for sec in secs for end in "LR"}
    if mode == "dungeon":
        by_left = {sec.left: sec for secs in SECTIONS.values() for sec in secs}
        return SidescrollPlan(mode, {d: [(slot, by_left[_warp(rom, slot.stair_room("L"))[1]]) for slot in secs] for d, secs in SECTIONS.items()})
    if mode == "none":
        stairs = {}
    plan = shuffle(None, mode)
    plan.stairs7 = sorted({tuple(sorted((r, "%03X" % _warp(rom, int(r, 16))[1]))) for pair in STAIRS7 for r in pair})
    for d in SECTIONS:   # auch die Treppen ohne eigene Sektion: An ihnen kann ebenso eine hängen (z.B. D3 14C)
        stairs.update({sec.stair_room(end): (sec, end) for sec in plan.direct_of(d) for end in "LR"})
    if with_connector and mode == "mixed":
        plan.with_connector = True
        stairs[0x10B] = (CONNECTOR, "R")
        plan.connector = stairs[_warp(rom, CONNECTOR.right)[1]]
    plan.pairs = [(d, stairs[_warp(rom, sec.left)[1]], stairs[_warp(rom, sec.right)[1]], sec) for d, secs in SECTIONS.items() for sec in secs if mode == "mixed"]
    # direkte Verbindungen: Treppen, die gleich zu einer anderen Treppe führen
    for d in SECTIONS:
        mine = sorted(r for r, (sec, _) in stairs.items() if sec.dungeon == d)
        found = [(r, t) for r, t in ((r, _warp(rom, r)[1]) for r in mine) if t in stairs and r < t]
        plan.pairs += [(d, stairs[a], stairs[b], sec) for (a, b), sec in zip(found, plan.direct_of(d))]
    return plan
