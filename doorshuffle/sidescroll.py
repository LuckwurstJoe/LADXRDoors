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
MODES = ("vanilla", "dungeon", "mixed")
# Merker in der ROM ($37:7FFF) für den Tracker: nur die Stufe, keine Verbindungen. 0 (ältere ROM) = Mixed
ROM_FLAG = 0x3FFF
ROM_MODE = {"vanilla": 1, "dungeon": 2, "mixed": 3}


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
        return f"D{self.dungeon} {self.name} ({self.left:03X}/{self.right:03X})"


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
        self.pairs = []              # "mixed": [(Dungeon, (Sektion, Seite), (Sektion, Seite), Sektion)]

    def pool(self):
        return [sec for d in sorted(SECTIONS) for sec in SECTIONS[d]]

    def pool_ends(self):
        """[(Dungeon, Einheit, Bereich, Sektion, Seite)] aller Treppen, die zu einer Pool-Sektion führen"""
        ends = [(sec.dungeon, stair[0], stair[1], sec, side) for sec in self.pool()
                for side, stair in (("L", sec.stair_l), ("R", sec.stair_r))]
        if self.with_connector:
            ends += [(1,) + CONNECTOR.stair_r + (CONNECTOR, "R"), (1,) + CONNECTOR.stair_l + (CONNECTOR, "K")]
        return ends

    def all_pairs(self):
        if self.mode == "mixed":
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
            for slot, sec in pairs:
                drop.add(_original_link(mod, slot))
            for (dd, unit), (area, before, req) in STAIR_REQ.items():
                if dd == d and area not in data.UNITS[unit]["areas"]:
                    u = dict(data.UNITS[unit])
                    u["areas"] = list(u["areas"]) + [area]
                    u["inner"] = list(u["inner"]) + [(before, area, req, None)]
                    data.UNITS[unit] = u
            links = [fl for i, fl in enumerate(links) if i not in drop]
            if self.mode != "mixed":   # "mixed": die Verbindungen setzt full._pair je Dungeon neu
                for slot, sec in pairs:
                    links.append((slot.stair_l, slot.stair_r, sec.l_to_r, sec.r_to_l))
            data.FIXED_LINKS = links
            out[d] = data
        return out

    def sideview(self, sideview):
        """full.SIDEVIEW mit den neuen Treppenräumen je Sektion. "mixed": ohne die Pool-Sektionen, die wandern
        getrennt von ihren Treppen (full._pair)."""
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
        if self.mode == "mixed":
            for d, (sa, ea), (sb, eb), sec in self.pairs:
                if d == dungeon:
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
    in basic.generate. Hier wird dafür nichts gewürfelt."""
    assert mode in MODES, mode
    if mode != "dungeon":   # Vanilla: jede Sektion auf ihrem Platz, ebenfalls ohne Zufallszahl
        return SidescrollPlan(mode, {d: [(sec, sec) for sec in secs] for d, secs in SECTIONS.items()})
    placement = {}
    for d in sorted(SECTIONS):
        secs = SECTIONS[d]
        order = list(secs)
        rnd.shuffle(order)
        placement[d] = list(zip(secs, order))
    return SidescrollPlan(mode, placement)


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
    plan = shuffle(None, mode)
    if with_connector:
        plan.with_connector = True
        stairs[0x10B] = (CONNECTOR, "R")
        plan.connector = stairs[_warp(rom, CONNECTOR.right)[1]]
    plan.pairs = [(d, stairs[_warp(rom, sec.left)[1]], stairs[_warp(rom, sec.right)[1]], sec) for d, secs in SECTIONS.items() for sec in secs]
    return plan
