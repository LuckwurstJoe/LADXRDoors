"""Logik der Oberwelt bei Overworld Shuffle.

Statt der großen Gebiete der normalen Logik gibt es hier einen Ort je zusammenhängendem Stück eines Bildschirms (aus data.GRID).
Büsche, Steine und Figuren, die im Weg stehen, sind eigene Felder mit Bedingung. Höhlen, Häuser und Dungeons kommen unverändert aus
logic.overworld.World, neu ist nur, wo ihre Eingänge und die Checks im Freien liegen.

Regeln für Löcher: 1 Feld = Feder, 2 oder 3 Felder = Feder und Stiefel (mit Anlauf), Hahn immer. Der Hahn wird nur innerhalb eines
Bildschirms verlangt. Alle Logik-Stufen ab Hard benutzen im Freien diese Regeln, ihre Tricks gelten nur drinnen.
"""
from logic.overworld import World
from logic.location import Location
from logic.requirements import AND, OR, COUNT, FOUND
from locations.items import *
from .data import CONNECTIONS, GRID

CURRENT_ROOMS = {0x3C, 0x3D, 0x3E, 0x3F}        # Strömung nach links: schwimmend kommt man nicht nach rechts
SLIME_MAZE = {0xC6, 0xC7, 0xD6, 0xD7}           # Büsche, unter vielen davon ist ein Loch
CASUAL_NO_LEDGE = {0x07, 0x0E, 0x0F, 0x11, 0x12, 0x13}   # Sprünge von Kanten, die Casual auch sonst nicht verlangt
OPPOSITE = {"R": "L", "U": "O"}

# Figuren, die ein Feld versperren: Raum -> [(x, y, Breite, Höhe, Art)]
BLOCKERS = {
    0x22: [(8, 3, 1, 1, "flower"), (7, 6, 1, 1, "flower")],
    0x23: [(5, 3, 2, 2, "giant")],
    0x24: [(2, 2, 1, 1, "flower"), (4, 2, 1, 1, "flower"), (2, 3, 1, 1, "flower"), (4, 3, 1, 1, "flower"), (3, 4, 1, 1, "flower")],
    0x33: [(7, 1, 2, 2, "giant"), (5, 2, 1, 1, "flower")],
    0xAC: [(3, 6, 1, 1, "armos"), (7, 6, 1, 1, "armos")],
    0xAD: [(3, 2, 1, 1, "armos"), (7, 2, 1, 1, "armos")],
    0xAE: [(4, 3, 1, 1, "armos"), (6, 3, 1, 1, "armos"), (4, 5, 1, 1, "armos"), (6, 5, 1, 1, "armos")],
    0xBC: [(2, 1, 1, 1, "armos"), (4, 6, 1, 1, "armos")],
    0xBD: [(2, 2, 1, 1, "armos"), (6, 2, 1, 1, "armos"), (4, 4, 1, 1, "armos"), (7, 5, 1, 1, "armos")],
    0xBE: [(2, 1, 1, 1, "armos"), (4, 1, 1, 1, "armos"), (6, 4, 1, 1, "armos")],
    0xBF: [(1, 3, 1, 1, "armos"), (5, 3, 1, 1, "armos"), (3, 5, 1, 1, "armos")],
    0xE1: [(3, 2, 1, 1, "urchin"), (6, 4, 1, 1, "urchin"), (7, 4, 1, 1, "urchin")],
    0xE2: [(2, 5, 1, 1, "urchin"), (2, 6, 1, 1, "urchin")],
    0xF2: [(2, 3, 1, 1, "urchin")],
}

# Eingänge, vor denen man auf diesem Feld steht (die übrigen findet _entrance_cell über ihre Kachel)
ENTRANCE_CELLS = {
    "madbatter_taltal": (7, 5), "forest_madbatter": (7, 3), "rooster_grave": (5, 5), "d1": (6, 2), "d3": (6, 2), "d4": (4, 3), "d6": (3, 2),
    "d7": (3, 5), "d0": (3, 2), "graveyard_cave_right": (6, 4), "castle_jump_cave": (9, 6), "mamu": (1, 0), "armos_temple": (5, 4),
}


class WildWorld(World):
    def __init__(self, options, world_setup, r):
        super().__init__(options, world_setup, r)
        self.__options = options
        self.__r = r
        self.__items = self.__detach()
        self.nodes = {}     # (Raum, x, y) -> Location
        self.__air = {}
        self.__req = {
            "b": r.bush, "r": POWER_BRACELET,
            "flower": r.enemy_requirements["GOPONGA_FLOWER"], "giant": r.enemy_requirements["GIANT_GOPONGA_FLOWER"],
            "armos": OR(r.enemy_requirements["ARMOS_STATUE"], SWORD, BOOMERANG, HOOKSHOT, SHIELD),
            "urchin": OR(r.bush, SHIELD, r.enemy_requirements["URCHIN"]),
            "maze": OR(SWORD, AND(MAGIC_POWDER, MAX_POWDER_UPGRADE), MAGIC_ROD, POWER_BRACELET, BOOMERANG),
        }
        self.__layout = world_setup.overworld_layout
        self.kinds = [self.__kinds(room) for room in range(256)]
        for room in range(256):
            self.__build_room(room)
        for room in range(256):
            self.__ledges(room)
        self.__connections(world_setup.overworld_layout)
        self.__events()
        self.__entrances()
        self.__checks()

    # ------------------------------------------------------------------ Umbau der normalen Logik
    def __detach(self):
        """Löst alle Orte im Freien aus der normalen Logik und gibt ihre Checks zurück: (Klasse, Raum) -> ItemInfo"""
        inside = {id(e.location) for n, e in self.entrances.items() if n.endswith(":inside") and e.location}
        outside, todo = {}, []
        for name, e in self.entrances.items():
            if not name.endswith(":inside") and e.location and id(e.location) not in outside:
                outside[id(e.location)] = e.location
                todo.append(e.location)
        while todo:
            for target, _ in todo.pop().connections:
                if id(target) not in inside and id(target) not in outside:
                    outside[id(target)] = target
                    todo.append(target)
        items = {}
        for loc in outside.values():
            for ii in loc.items:
                items[type(ii).__name__, getattr(ii, "room", None)] = ii
            loc.items = []
            loc.connections = []
        # Wege von drinnen nach draußen (z.B. Lied vor Crazy Tracys Haus) kommen in __events neu
        seen, todo = set(), [e.location for n, e in self.entrances.items() if n.endswith(":inside") and e.location]
        while todo:
            loc = todo.pop()
            if id(loc) in seen:
                continue
            seen.add(id(loc))
            loc.connections = [c for c in loc.connections if id(c[0]) not in outside]
            todo += [c[0] for c in loc.connections]
        return items

    # ------------------------------------------------------------------ Felder und Orte
    def __kinds(self, room):
        cells = list(GRID[room])
        for x, y, w, h, kind in BLOCKERS.get(room, ()):
            for cx in range(x, x + w):
                for cy in range(y, y + h):
                    if cells[cx + cy * 10] in ".bE":
                        cells[cx + cy * 10] = kind
        if room in SLIME_MAZE:
            cells = ["maze" if c == "b" else c for c in cells]
        return cells

    def __build_room(self, room):
        kinds = self.kinds[room]
        for i, kind in enumerate(kinds):
            if (room, i % 10, i // 10) in self.nodes or kind in ("#", "h", "o", "s", "S", "E", "B", "K", "v", "<", ">"):
                continue
            loc = Location("OW %02X %d,%d" % (room, i % 10, i // 10))
            if kind in self.__req:
                self.nodes[room, i % 10, i // 10] = loc
                continue
            for x, y in self.__fill(room, i % 10, i // 10, kind):
                self.nodes[room, x, y] = loc
        for i, kind in enumerate(kinds):
            x, y = i % 10, i // 10
            if kind == ".":
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    self.__neighbour(room, x, y, x + dx, y + dy)
                    self.__jump(room, x, y, dx, dy)
                    self.__hook(room, x, y, dx, dy)
            elif kind in self.__req:
                here = self.nodes[room, x, y]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    other = self.kind(room, x + dx, y + dy)
                    if other == ".":
                        here.connect(self.nodes[room, x + dx, y + dy], None, back=self.__req[kind])
                    elif other == "~":
                        here.connect(self.nodes[room, x + dx, y + dy], FLIPPERS, back=False)
                    elif other in self.__req:
                        here.connect(self.nodes[room, x + dx, y + dy], self.__req[other], back=self.__req[kind])
        if self.__options.rooster:
            self.__rooster(room)

    def kind(self, room, x, y):
        return self.kinds[room][x + y * 10] if 0 <= x < 10 and 0 <= y < 8 else None

    def __fill(self, room, x, y, allowed):
        seen, todo = {(x, y)}, [(x, y)]
        while todo:
            cx, cy = todo.pop()
            for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if n not in seen and (self.kind(room, *n) or "#") in allowed:
                    seen.add(n)
                    todo.append(n)
        return seen

    def __neighbour(self, room, x, y, nx, ny):
        if self.kind(room, nx, ny) == "~":
            self.nodes[room, x, y].connect(self.nodes[room, nx, ny], FLIPPERS, back=None)

    def __jump(self, room, x, y, dx, dy):
        n = 0
        while self.kind(room, x + dx * (n + 1), y + dy * (n + 1)) == "o":
            n += 1
        if n == 0 and self.kind(room, x + dx, y + dy) == "~":   # schmaler Graben
            n = 1
        tx, ty = x + dx * (n + 1), y + dy * (n + 1)
        if not 1 <= n <= 3 or self.kind(room, tx, ty) != ".":
            return
        a, b = self.nodes[room, x, y], self.nodes[room, tx, ty]
        if a is b:
            return
        if n == 1:
            a.connect(b, FEATHER, back=False)
        elif self.kind(room, x - dx, y - dy) == ".":   # Anlauf
            a.connect(b, AND(FEATHER, PEGASUS_BOOTS), back=False)

    def __hook(self, room, x, y, dx, dy):
        """Fanghaken über Löcher oder Wasser bis zu etwas, woran er hält"""
        gap = False
        for n in range(1, 9):
            kind = self.kind(room, x + dx * n, y + dy * n)
            if kind == "h":
                px, py = x + dx * (n - 1), y + dy * (n - 1)
                if gap and self.kind(room, px, py) == "." and self.nodes[room, px, py] is not self.nodes[room, x, y]:
                    self.nodes[room, x, y].connect(self.nodes[room, px, py], HOOKSHOT, back=False)
                return
            if kind is None or kind not in (".", "o", "~", "<", ">"):
                return
            gap = gap or kind != "."

    def __rooster(self, room):
        done = set()
        for i, kind in enumerate(self.kinds[room]):
            if kind not in ("o", "~") or (i % 10, i // 10) in done:
                continue
            area = self.__fill(room, i % 10, i // 10, "o~")
            done |= area
            air = None
            for x, y in sorted(area):
                for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if self.kind(room, *n) == ".":
                        air = air or Location("OW %02X Hahn" % room)
                        self.nodes[(room,) + n].connect(air, ROOSTER, back=None)

    def __ledges(self, room):
        if self.__options.logic == "casual" and room in CASUAL_NO_LEDGE:
            return
        for i, kind in enumerate(self.kinds[room]):
            if kind not in ("v", "<", ">"):
                continue
            x, y = i % 10, i // 10
            dx, dy = {"v": (0, 1), "<": (-1, 0), ">": (1, 0)}[kind]
            start = self.kind(room, x - dx, y - dy)
            if start != ".":
                continue
            r, cx, cy = room, x, y
            while True:
                cx, cy = cx + dx, cy + dy
                if cy == 8:
                    r, cy = self.__layout.falls_into(r), 0
                    if r is None:
                        r = 256
                target = self.kind(r, cx, cy) if r < 256 else None
                if target not in ("#", "v"):
                    break
            if target in (".", "~") and self.nodes[r, cx, cy] is not self.nodes[room, x - dx, y - dy]:
                self.nodes[room, x - dx, y - dy].connect(self.nodes[r, cx, cy], FLIPPERS if target == "~" else None, back=False)

    # ------------------------------------------------------------------ Übergänge
    def __cell(self, room, side, i):
        return self.nodes.get((room,) + {"O": (i, 0), "U": (i, 7), "L": (0, i), "R": (9, i)}[side])

    def __connections(self, layout):
        for connection in CONNECTIONS:
            if layout.keeps(connection):
                a, side, first, count, b = connection[:5]
                for i in range(first, first + count):
                    self.__one_way(a, side, self.__cell(a, side, i), b, self.__cell(b, OPPOSITE[side], i))
                    self.__one_way(b, OPPOSITE[side], self.__cell(b, OPPOSITE[side], i), a, self.__cell(a, side, i))
        for i, j in layout.links:
            a, side, _, _, _, kind, land_a, _, _, _, _ = CONNECTIONS[i]
            swim = kind == "W" or not layout.grid
            _, _, _, _, b, _, _, land_b, _, _, _ = CONNECTIONS[j]
            other = OPPOSITE[side]
            for n in range(land_a[1]):
                self.__one_way(a, side, self.__cell(a, side, land_a[0] + n), b, self.__cell(b, other, land_b[0] + min(n, land_b[1] - 1)), swim)
            for n in range(land_b[1]):
                self.__one_way(b, other, self.__cell(b, other, land_b[0] + n), a, self.__cell(a, side, land_a[0] + min(n, land_a[1] - 1)), swim)

    def __one_way(self, room, side, source, target_room, target, swim=True):
        if source is None or target is None:
            return
        if swim and target_room in CURRENT_ROOMS and side == "R":
            return
        # Waschbär: Ohne Zauberpulver führt der Weg nach oben zurück in den Wald
        source.connect(target, MAGIC_POWDER if room == 0x51 and side == "O" else None, back=False)

    # ------------------------------------------------------------------ Besonderheiten
    def __events(self):
        n = self.nodes
        opened = ANGLER_TUNNEL_OPENED
        # D4: Ist der Eingang offen, fließt kein Wasser mehr (Wasserfall von 1B nach 2B, Gang von D4 nach unten)
        self.d4_open = Location("OW 2B trocken")
        n[0x1B, 1, 5].connect(n[0x2B, 4, 3], None, back=False)
        n[0x1B, 0, 5].connect(n[0x1B, 9, 5], opened)
        n[0x1B, 0, 5].connect(self.d4_open, opened, back=False)
        self.d4_door = Location("OW 2B Eingang D4")
        self.d4_door.connect(n[0x2B, 4, 3], FLIPPERS, back=None)
        self.d4_door.connect(self.d4_open, opened)
        self.d4_open.connect(n[0x2B, 4, 6], None, back=False)
        self.d7_tower = Location("OW 0E Turm")
        n[0x0E, 3, 5].connect(self.d7_tower, EAGLE_TOWER_OPENED, back=None)
        # Steine auf beiden Seiten des Flusses halten den Fanghaken
        n[0xFA, 7, 3].connect(n[0xFA, 2, 3], HOOKSHOT)
        # Bucht beim Mad Batter: über die Löcher in die Büsche, die man vorher von drüben zerschlägt
        over = OR(AND(FEATHER, PEGASUS_BOOTS), ROOSTER)
        n[0xF9, 2, 2].connect(n[0xF9, 5, 2], AND(over, OR(SWORD, MAGIC_ROD, BOOMERANG)), back=AND(over, self.__r.bush))
        # D5: Tauchstellen am Eingang
        n[0xD9, 5, 4].connect(n[0xD9, 0, 7], None)
        # Affenbrücke: nur von unten aus
        if self.__options.tradequest:
            n[0x7B, 4, 5].connect(n[0x7B, 4, 0], TRADING_ITEM_BANANAS, back=False)
        else:
            n[0x7B, 4, 5].connect(n[0x7B, 4, 0], None)
        n[0x79, 4, 0].connect(n[0x79, 4, 3], CASTLE_GATE_OPENED)
        # Manbos Mambo führt in den Teich vor Crazy Tracys Haus
        self.start = self.start_house = self.entrances["start_house:inside"].location
        self.start.connect(n[0x45, 8, 4], AND(OCARINA, SONG2), back=False)
        # Floßfahrt
        self.raft = Location("Raft Game")
        n[0x3F, 2, 2].connect(self.raft, "RAFT", back=False)
        if self.__options.logic != "casual":
            self.raft.connect(n[0x8F, 0, 2], None, back=False)
            self.raft.connect(n[0x8F, 0, 6], None, back=False)
        # Treibsand in der Wüste
        n[0xCE, 4, 2].connect(self.entrances["desert_cave:inside"].location, None, back=False)
        self.egg = n[0x06, 5, 5]

    def __entrance_cell(self, name):
        from entranceInfo import ENTRANCE_INFO
        info = ENTRANCE_INFO[name]
        if name in ENTRANCE_CELLS:
            return ENTRANCE_CELLS[name]
        cells = [(i % 10, i // 10) for i, c in enumerate(GRID[info.room]) if c in "EBS"] \
            or [(i % 10, i // 10) for i, c in enumerate(GRID[info.room]) if c == "s"]
        if info.x is not None:
            cells = [min(cells, key=lambda c: abs(c[0] * 16 + 8 - info.x) + abs(c[1] * 16 + 20 - info.y))]
        assert len(cells) == 1, (name, cells)
        x, y = cells[0]
        if GRID[info.room][x + y * 10] in "EB":
            assert (info.room, x, y + 1) in self.nodes, "Kein Feld vor dem Eingang " + name
            return x, y + 1
        # Treppe im Boden: von jeder Seite aus erreichbar, und wer herauskommt, kann nach jeder Seite weg
        here = self.nodes[info.room, x, y] = Location("OW %02X %d,%d" % (info.room, x, y))
        for cell in ((x, y + 1), (x - 1, y), (x + 1, y), (x, y - 1)):
            kind = self.kind(info.room, *cell)
            if kind == ".":
                here.connect(self.nodes[(info.room,) + cell], None)
            elif kind in self.__req:
                here.connect(self.nodes[(info.room,) + cell], self.__req[kind], back=None)
        return x, y

    def __entrances(self):
        from entranceInfo import ENTRANCE_INFO
        for name, e in self.entrances.items():
            if not name.endswith(":inside"):
                e.location = self.nodes[(ENTRANCE_INFO[name].room,) + self.__entrance_cell(name)]
        self.entrances["d4"].location = self.d4_door
        self.entrances["d7"].location = self.d7_tower

    def __checks(self):
        r, n = self.__r, self.nodes

        def check(kind, room, where, req=None):
            """where: Felder (Raum, x, y), von denen aus man herankommt"""
            ii = self.__items.pop((kind, room), None)
            if ii is None:
                return None
            loc = Location().add(ii)
            for cell in where if isinstance(where, list) else [where]:
                n[cell].connect(loc, req, back=False)
            return loc

        bush = r.bush
        check("Song", 0x92, [(0x92, 1, 4), (0xDC, 5, 4)], OCARINA)
        check("BeachSword", 0xF2, (0xF2, 5, 5))
        # Truhen: von unten
        for room, x, y in ((0x04, 5, 5), (0x18, 4, 2), (0x1D, 5, 2), (0x34, 1, 2), (0x41, 4, 4), (0x71, 4, 6), (0xE5, 7, 3)):
            check("Chest", room, self.__below(room, x, y))
        for kind, room in (("Chest", 0x5C), ("Chest", 0x5D), ("OwlStatue", 0x5D)):
            if (kind, room) in self.__items:
                self.raft.add(self.__items.pop((kind, room)))
        # Muscheln: im Busch, unter dem Stein, vergraben oder im Baum
        for room, x, y, req in ((0xA3, 5, 3, None), (0xD2, 2, 3, PEGASUS_BOOTS), (0x0C, 8, 2, None), (0x74, 6, 3, SHOVEL), (0x8B, 4, 4, None),
                                (0xA4, 7, 1, PEGASUS_BOOTS), (0xA5, 5, 4, SHOVEL), (0xA6, 6, 4, None), (0xA8, 3, 5, SHOVEL), (0xB9, 4, 3, None),
                                (0xDA, 4, 5, SHOVEL), (0xE9, 2, 6, None), (0xF8, 4, 4, None), (0xFF, 5, 4, None)):
            check("Seashell", room, (room, x, y), AND(bush, req) if room == 0x74 else req)
        for room, x, y in ((0x11, 1, 6), (0x35, 3, 6), (0xA8, 4, 5), (0xDA, 4, 4), (0xCF, 3, 2), (0x1E, 1, 5), (0x8F, 7, 5), (0xC6, 7, 2)):
            check("OwlStatue", room, (room, x, y))
        check("HeartPiece", 0x2A4, (0xA0, 5, 2))                  # Brunnen: von oben hineinspringen
        check("HeartPiece", 0x78, (0x78, 1, 3))
        near = [(0x44,) + c for c in ((1, 4), (7, 4), (4, 1), (4, 7)) if (0x44,) + c in n]
        loc = check("HeartPiece", 0x44, (0x44, 4, 4))
        for cell in near:
            n[cell].connect(loc, OR(BOOMERANG, HOOKSHOT), back=False)
        check("FishingMinigame", 0x2B1, (0x81, 6, 6), AND(bush, FOUND("RUPEES", 50)))
        toadstool = check("Toadstool", 0x50, (0x50, 2, 3))
        for key in [k for k in self.__items if k[0] == "KeyLocation"]:
            Location("Backup Toadstool").add(self.__items.pop(key)).connect(toadstool, TOADSTOOL)
        # Tauschgeschäfte
        check("TradeSequenceItem", 0x2F5, (0xEA, 6, 2), AND(TRADING_ITEM_FISHING_HOOK, FEATHER, FLIPPERS))
        check("TradeSequenceItem", 0xC9, (0xC9, 7, 4), AND(TRADING_ITEM_NECKLACE, FLIPPERS))
        check("TradeSequenceItem", 0x19, (0x19, 6, 2), TRADING_ITEM_PINEAPPLE)
        check("TradeSequenceItem", 0xCD, (0xCD, 6, 5), TRADING_ITEM_BROOM)
        check("TradeSequenceItem", 0x297, (0xE9, 7, 3), AND(TRADING_ITEM_SCALE, HOOKSHOT))
        check("TradeSequenceItem", 0x7B, (0x7B, 4, 5), TRADING_ITEM_BANANAS)
        check("TradeSequenceItem", 0x87, (0x87, 5, 4), TRADING_ITEM_STICK)
        # Schlüssellöcher, Schlüssel, goldene Blätter
        check("KeyHole", 0x2B, (0x2B, 4, 6), ANGLER_KEY)
        check("KeyHole", 0x0E, (0x0E, 1, 5), BIRD_KEY)
        check("KeyHole", 0x8C, (0x8C, 7, 3), FACE_KEY)
        check("KeyHole", 0xB5, (0xB5, 6, 6), SLIME_KEY)
        check("KeyHole", 0xD3, (0xD3, 6, 6), TAIL_KEY)
        check("AnglerKey", 0xCE, (0xCE, 4, 2), r.enemy_requirements["DESERT_LANMOLA"])
        check("SlimeKey", 0xC6, (0xC6, 7, 2), SHOVEL)
        check("GoldLeaf", 0x5A, (0x5A, 4, 1), r.enemy_requirements["MAD_BOMBER"])
        check("GoldLeaf", 0x58, (0x58, 5, 5), AND(OR(POWER_BRACELET, BOMB), r.enemy_requirements["CROW"]))
        assert not self.__items, "Checks im Freien ohne Platz: %s" % list(self.__items)

    def __below(self, room, x, y):
        while (room, x, y) not in self.nodes:
            y += 1
        return room, x, y
