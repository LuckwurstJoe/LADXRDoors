# Door-Shuffle-Daten für D1 (Tail Cave).
# Einheit = Räume, die zusammenbleiben. pos: Position im Original-Raster, cells: (dx, dy) -> Raum-ID.
# Slot = möglicher Ausgang an der Außenkante einer Einheit:
#   (id, Zelle, Seite, Art, erlaubte Offsets, Bereich)
#   Seite: O/U/L/R, Art: door/key/bomb/oneway (umwandelbar, oneway wird immer ersetzt), shutter/opening (fest)
#   Offset = erste Kachel des Durchgangs entlang der Kante (Türen sind 2 Kacheln breit).
# Bereiche und inner: Verbindungen innerhalb der Einheit mit Anforderung (siehe logic.py: REQ).
# checks: (Bereich, Art, Raum, Anforderung)

DUNGEON = 0
KEYS = 3            # kleine Schlüssel im Dungeon
FIXED_LOCKS = 1     # Schlüsselblock in der großen Halle
MAX_KEY_DOORS = KEYS - FIXED_LOCKS
ALL_CONNECTED = True   # jeder Ausgang wird verbunden, keine Mauern (oben/unten und links/rechts gehen genau auf)

# Zellen, die nicht belegt werden dürfen (Seitenansicht-Räume 118-11B)
RESERVED = {(5, 0): 0x118, (6, 0): 0x119, (5, 1): 0x11A, (6, 1): 0x11B}

UNITS = {
    "eingang": dict(fixed=(3, 7), pos=(3, 7), cells={(0, 0): 0x117},
        slots=[("117.O", (0, 0), "O", "opening", [4], "room"),
               ("117.L", (0, 0), "L", "opening", [3], "room")],
        areas=["room"], inner=[], checks=[]),
    "miniboss": dict(pos=(6, 5), cells={(0, 0): 0x111},
        slots=[("111.L", (0, 0), "L", "shutter", [3], "west"), ("111.O", (0, 0), "O", "shutter", [4], "after")],
        areas=["west", "mb", "after"],
        inner=[("west", "mb", None, "MINIBOSS"), ("mb", "after", "MINIBOSS", None)],
        checks=[]),
    "bossweg": dict(fixed=(6, 2), pos=(6, 2), cells={(0, 2): 0x10B, (0, 1): 0x106, (0, 0): 0x102},
        slots=[("10B.U", (0, 2), "U", "door", [4], "fourblade")], areas=["fourblade", "boss", "basement"],
        inner=[("fourblade", "boss", "NIGHTMARE", "BOSS"), ("boss", "basement", None, False), ("basement", "fourblade", None, None)],
        checks=[("boss", "heart", 0x106, "BOSS"), ("boss", "instrument", 0x102, "BOSS")]),

    "116": dict(pos=(2, 7), cells={(0, 0): 0x116},
        slots=[("116.L", (0, 0), "L", "door", [3], "room"), ("116.R", (0, 0), "R", "opening", [3], "room")],
        areas=["room"], inner=[], checks=[("room", "droppedkey", 0x116, "HARDHAT")]),
    "115": dict(pos=(1, 7), cells={(0, 0): 0x115},
        slots=[("115.R", (0, 0), "R", "shutter", [3], "door")],
        areas=["door", "room"], inner=[("door", "room", None, "GEL")],
        checks=[("room", "chest", 0x115, None)]),
    "113": dict(pos=(3, 6), cells={(0, 0): 0x113},
        slots=[("113.L", (0, 0), "L", "door", [3], "room"), ("113.R", (0, 0), "R", "opening", [3], "room"),
               ("113.U", (0, 0), "U", "opening", [4], "room")],
        areas=["room"], inner=[], checks=[("room", "chest", 0x113, None)]),
    "114": dict(pos=(4, 6), cells={(0, 0): 0x114},
        slots=[("114.L", (0, 0), "L", "opening", [3], "room"), ("114.O", (0, 0), "O", "oneway", [4], "room")],
        areas=["room"], inner=[], checks=[("room", "chest", 0x114, "MAPCHEST")]),
    "112": dict(pos=(2, 6), cells={(0, 0): 0x112},
        slots=[("112.O", (0, 0), "O", "shutter", [4], "o"), ("112.R", (0, 0), "R", "shutter", [3], "r")],
        areas=["o", "r", "room"], inner=[("o", "room", None, "KEESE"), ("r", "room", None, "KEESE")], checks=[]),
    # 107 + 108 bleiben zusammen (Übergang über die Fallgrube in Reihe 5 bei Glitch-Logik)
    "halle_nord": dict(pos=(2, 4), cells={(0, 0): 0x107, (1, 0): 0x108},
        slots=[("107.O", (0, 0), "O", "key", [4], "main"), ("107.U", (0, 0), "U", "opening", [1], "main"),
               ("108.R", (1, 0), "R", "opening", [1], "walk"), ("108.U", (1, 0), "U", "opening", [2], "pit")],
        areas=["main", "walk", "pit"], inner=[],
        checks=[("walk", "chest", 0x108, None)]),
    "109": dict(pos=(4, 4), cells={(0, 0): 0x109},
        slots=[("109.L", (0, 0), "L", "opening", [1], "walk"), ("109.U", (0, 0), "U", "opening", [7], "east")],
        areas=["walk", "west", "east"],
        inner=[("east", "west", "FEATHER", "FEATHER"), ("west", "walk", "LOCK", "LOCK")], checks=[]),
    "10D": dict(pos=(2, 5), cells={(0, 0): 0x10D},
        slots=[("10D.O", (0, 0), "O", "opening", [1], "main"), ("10D.U", (0, 0), "U", "door", [4], "crystal"),
               ("10D.L", (0, 0), "L", "bomb", [3], "main"), ("10D.R", (0, 0), "R", "opening", [2], "main")],
        areas=["main", "crystal"], inner=[("main", "crystal", "CRYSTAL", "CRYSTAL")],
        checks=[("main", "chest", 0x10D, "MOLDORMCHEST")]),
    "10E": dict(pos=(3, 5), cells={(0, 0): 0x10E},
        slots=[("10E.O", (0, 0), "O", "opening", [2], "room"), ("10E.L", (0, 0), "L", "opening", [2], "room"),
               ("10E.R1", (0, 0), "R", "opening", [2], "room"), ("10E.R2", (0, 0), "R", "opening", [4], "room")],
        areas=["room"], inner=[], checks=[("room", "chest", 0x10E, None)]),
    "10F": dict(pos=(4, 5), cells={(0, 0): 0x10F},
        slots=[("10F.O", (0, 0), "O", "opening", [7], "top"), ("10F.L1", (0, 0), "L", "opening", [2], "top"),
               ("10F.L2", (0, 0), "L", "opening", [4], "bottom"), ("10F.R", (0, 0), "R", "key", [3], "bottom"),
               ("10F.U", (0, 0), "U", "oneway", [4], "bottom")],
        areas=["top", "bottom"],
        inner=[("top", "bottom", "SUPERJUMP", "SUPERJUMP")],   # nur Glitch-Logik: in die obere Wand clippen und über die Steine springen
        checks=[]),
    "10C": dict(pos=(1, 5), cells={(0, 0): 0x10C},
        slots=[("10C.R", (0, 0), "R", "bomb", [3], "room")],
        areas=["room"], inner=[], checks=[("room", "chest", 0x10C, None)]),
    "104": dict(pos=(2, 3), cells={(0, 0): 0x104},
        slots=[("104.U", (0, 0), "U", "key", [4], "south"), ("104.L", (0, 0), "L", "shutter", [2], "main"),
               ("104.R1", (0, 0), "R", "opening", [1], "main"), ("104.R2", (0, 0), "R", "opening", [6], "south")],
        areas=["main", "south"],
        inner=[("main", "south", "FEATHER", "FEATHER")],   # Grube in Reihe 5 (hoch ginge auch mit Fanghaken, aber ohne Feder kein Rückweg -> strenge Regel)
        checks=[("main", "owl", 0x104, None)]),
    "105": dict(pos=(3, 3), cells={(0, 0): 0x105},
        slots=[("105.L1", (0, 0), "L", "opening", [1], "room"), ("105.L2", (0, 0), "L", "opening", [6], "room")],
        areas=["room"], inner=[], checks=[]),
    "103": dict(pos=(1, 3), cells={(0, 0): 0x103},
        slots=[("103.R", (0, 0), "R", "door", [2, 3], "door")],
        areas=["door", "stairs"],
        inner=[("door", "stairs", "SPIKEDBEETLE", "SPIKEDBEETLE")],
        checks=[("door", "owl", 0x103, None)]),
    "11D": dict(pos=(0, 4), cells={(0, 0): 0x11D},
        slots=[("11D.U", (0, 0), "U", "opening", [4], "room")],
        areas=["room"], inner=[], checks=[("room", "chest", 0x11D, None)]),
    "11C": dict(pos=(0, 5), cells={(0, 0): 0x11C},
        slots=[("11C.O", (0, 0), "O", "opening", [4], "room"), ("11C.U", (0, 0), "U", "opening", [4], "room")],
        areas=["room"], inner=[], checks=[]),
    "101": dict(pos=(0, 6), cells={(0, 0): 0x101},
        slots=[("101.O", (0, 0), "O", "opening", [4], "room")],
        areas=["room"], inner=[], checks=[]),
    "110": dict(pos=(5, 5), cells={(0, 0): 0x110},
        slots=[("110.L", (0, 0), "L", "key", [3], "west"), ("110.O", (0, 0), "O", "opening", [4], "west"),
               ("110.R", (0, 0), "R", "door", [3], "east")],
        areas=["west", "east"], inner=[("west", "east", "FEATHER", "FEATHER")], checks=[]),
    "10A": dict(pos=(5, 4), cells={(0, 0): 0x10A},
        slots=[("10A.U", (0, 0), "U", "opening", [4], "room")],
        areas=["room"], inner=[], checks=[("room", "chest", 0x10A, "THREEOFAKIND"), ("room", "owl", 0x10A, None)]),
}
ENTRANCE = ("eingang", "room")
# Breite von Ausgängen in Kacheln, wenn sie nicht 2 ist
WIDTHS = {"104.R1": 4, "104.R2": 1, "105.L1": 4, "105.L2": 1,
          "107.U": 7, "108.U": 7, "109.U": 1, "10D.O": 7, "10D.R": 5, "10E.O": 7, "10E.L": 5, "10E.R1": 1,
          "10F.O": 1, "10F.L1": 1,
          "11D.U": 1, "11C.O": 1, "11C.U": 1, "101.O": 1}
# Feste Verbindungen zwischen festen Einheiten (bleiben unverändert im ROM)
FIXED_LINKS = [(("103", "stairs"), ("101", "room"))]      # Treppe 103 -> Seitenansicht 118/119 -> 101
# Einbahn-Warps: Miniboss-Portal zurück zum Eingang
PORTALS = [(("miniboss", "mb"), ("eingang", "room"), "MINIBOSS")]
# Für "Full" (Räume über Dungeons verteilen): Kein Raum in D1 ist trennbar, alle Teile hängen über
# Gegner, Ereignisse, Gruben, Schlüsselblock oder Glitches (10F: Superjump) zusammen.
# Bereiche, die immer erreichbar sein müssen (zusätzlich zu Bereichen mit Checks)
REQUIRED_AREAS = {"miniboss": ["mb", "after"], "bossweg": ["fourblade", "boss"]}
