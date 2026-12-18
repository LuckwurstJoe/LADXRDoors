# Door-Shuffle-Daten für D2 (Bottle Grotto).
# Erzeugt mit /home/claude/build_d2.py aus der ROM (Bereiche per Flood-Fill) und von Hand ergänzt.
# Format wie d1.py.

DUNGEON = 1
KEYS = 5
FIXED_LOCKS = 0
MAX_KEY_DOORS = KEYS - FIXED_LOCKS
ALL_CONNECTED = True   # jeder Ausgang wird verbunden, keine Mauern (oben/unten und links/rechts gehen genau auf)
PEG_STATES = True   # Schalterblöcke mit Stellung (0 = Grundstellung, 1 = umgeschaltet), siehe doorshuffle/layout.py

# Seitenansicht-Räume bleiben, wo sie sind (werden nur über Treppen erreicht)
RESERVED = {}

UNITS = {
    "120": dict(pos=(1, 1), cells={(0, 0): 0x120},
        slots=[("120.R", (0, 0), "R", "key", [3], "a1")],
        areas=['a1'],
        inner=[],
        checks=[("a1", "chest", 0x120, 'BOO')]),
    "121": dict(pos=(2, 1), cells={(0, 0): 0x121},
        slots=[("121.U", (0, 0), "U", "opening", [4], "a1"), ("121.L", (0, 0), "L", "key", [3], "a1"), ("121.R1", (0, 0), "R", "opening", [1], "a2"), ("121.R2", (0, 0), "R", "opening", [6], "a3")],
        areas=['a1', 'a2', 'a3'],
        inner=[("a1", "a2", 'BRACELET', 'BRACELET'), ("a1", "a3", 'BRACELET', 'BRACELET')],
        checks=[("a1", "chest", 0x121, None)]),
    "122": dict(pos=(3, 1), cells={(0, 0): 0x122},
        slots=[("122.L1", (0, 0), "L", "opening", [1], "p1"), ("122.L2", (0, 0), "L", "opening", [6], "a4"), ("122.R1", (0, 0), "R", "opening", [1], "p2"), ("122.R2", (0, 0), "R", "opening", [6], "a5")],
        # p1/p2: Eingänge oben, a1/a2: Blockfeld links/rechts (Stellung 1: oben auf den Blöcken), a3: Feld unter dem
        # Schalter (Stellung 0: oben auf dem Block), a4/a5: Gang unten. Unten -> a3: Topf heben, über die Grube springen.
        areas=['p1', 'p2', 'a1', 'a2', 'a3', 'a4', 'a5'],
        inner=[("p1", "a1", 'PEGS0', 'PEGS0'), ("p2", "a2", 'PEGS0', 'PEGS0'), ("a1", "a3", 'PEGS1', 'PEGS0'), ("a2", "a3", 'PEGS1', 'PEGS0'),
               ("a4", "a5", 'PEGS1', 'PEGS1'), ("a4", "a3", 'PEGS1:FEATHER_BRACELET', False), ("a5", "a3", 'PEGS1:FEATHER_BRACELET', False)],
        checks=[("a2", "chest", 0x122, None)]),
    "123": dict(pos=(4, 1), cells={(0, 0): 0x123},
        slots=[("123.L1", (0, 0), "L", "opening", [1], "a1"), ("123.L2", (0, 0), "L", "opening", [6], "a4"), ("123.R1", (0, 0), "R", "opening", [1], "a2"), ("123.R2", (0, 0), "R", "opening", [6], "a3")],
        areas=['a1', 'a2', 'a3', 'a4'],
        inner=[("a1", "a2", 'PEGS1', 'PEGS1'), ("a4", "a3", 'PEGS0', 'PEGS0'),
               ("a2", "a3", 'PEGS0:FEATHER', 'PEGS0:FEATHER'), ("a2", "a4", 'PEGS1:FEATHER', 'PEGS1:FEATHER')],
        checks=[]),
    "124": dict(pos=(5, 1), cells={(0, 0): 0x124},
        slots=[("124.U", (0, 0), "U", "opening", [7], "a1"), ("124.L1", (0, 0), "L", "opening", [1], "a1"), ("124.L2", (0, 0), "L", "opening", [6], "a1"), ("124.R", (0, 0), "R", "key", [3], "a1")],
        areas=['a1'],
        inner=[],
        checks=[]),
    "125": dict(pos=(6, 1), cells={(0, 0): 0x125},
        slots=[("125.L", (0, 0), "L", "key", [3], "a2")],
        areas=['a1', 'a2'],
        inner=[("a1", "a2", 'BRACELET', 'BRACELET')],
        checks=[]),
    "126": dict(pos=(2, 2), cells={(0, 0): 0x126},
        slots=[("126.O", (0, 0), "O", "opening", [4], "a1"), ("126.U", (0, 0), "U", "opening", [7], "a1")],
        areas=['a1', 'a2'],
        inner=[("a1", "a2", 'FEATHER', 'FEATHER')],
        checks=[("a1", "chest", 0x126, None)]),
    "127": dict(pos=(5, 2), cells={(0, 0): 0x127},
        slots=[("127.O", (0, 0), "O", "opening", [7], "a1")],
        areas=['a1', 'a2'],
        inner=[],
        checks=[("a1", "chest", 0x127, 'ORDERCHEST')]),
    "128": dict(pos=(1, 3), cells={(0, 0): 0x128},
        slots=[("128.U", (0, 0), "U", "oneway", [4], "u"), ("128.R", (0, 0), "R", "shutter", [5], "r")],
        areas=['u', 'r', 'mb'],
        inner=[("u", "mb", None, 'MINIBOSS'), ("r", "mb", None, 'MINIBOSS')],
        checks=[]),
    "129": dict(pos=(2, 3), cells={(0, 0): 0x129},
        slots=[("129.O", (0, 0), "O", "opening", [7], "a1"), ("129.L", (0, 0), "L", "door", [5], "a2")],
        areas=['a1', 'a2', 'a3', 'a4', 'a5', 'a6'],
        inner=[("a3", "a4", 'BRACELET', 'BRACELET'), ("a2", "a4", 'BRACELET', 'BRACELET'), ("a1", "a3", 'FEATHER', 'FEATHER'), ("a1", "a5", 'FEATHER', 'FEATHER'), ("a2", "a3", 'FEATHER', 'FEATHER'), ("a2", "a6", 'FEATHER', 'FEATHER'), ("a5", "a6", 'FEATHER', 'FEATHER')],
        checks=[("a3", "owl", 0x129, None)]),
    "12C": dict(pos=(1, 4), cells={(0, 0): 0x12C},
        slots=[("12C.O", (0, 0), "O", "oneway", [4], "a1")],
        areas=['a1', 'a2'],
        inner=[("a1", "a2", 'FEATHER', 'FEATHER')],
        checks=[]),
    "12E": dict(pos=(1, 5), cells={(0, 0): 0x12E},
        slots=[("12E.U", (0, 0), "U", "shutter", [4], "door")],
        areas=['door', 'a2'],
        inner=[("door", "a2", None, 'HARDHATKILL')],
        checks=[("a2", "chest", 0x12E, 'FEATHER_HOOKSHOT')]),
    "12F": dict(pos=(6, 5), cells={(0, 0): 0x12F},
        slots=[("12F.U", (0, 0), "U", "key", [7], "a1")],
        areas=['a1'],
        inner=[],
        checks=[("a1", "owl", 0x12F, None)]),
    "130": dict(pos=(1, 6), cells={(0, 0): 0x130},
        slots=[("130.O", (0, 0), "O", "shutter", [4], "odoor"), ("130.R", (0, 0), "R", "key", [3], "a1")],
        areas=['a1', 'odoor'],
        inner=[("a1", "odoor", 'KEESE', None)],
        checks=[]),
    "131": dict(pos=(2, 6), cells={(0, 0): 0x131},
        slots=[("131.U", (0, 0), "U", "opening", [4], "a1"), ("131.L", (0, 0), "L", "key", [3], "a1"), ("131.R", (0, 0), "R", "shutter", [3], "rdoor")],
        areas=['a1', 'a2', 'rdoor'],
        inner=[("a1", "rdoor", 'FIRE', None)],
        checks=[]),
    "132": dict(pos=(3, 6), cells={(0, 0): 0x132},
        slots=[("132.U", (0, 0), "U", "key", [4], "a1"), ("132.L", (0, 0), "L", "door", [3], "a1"), ("132.R", (0, 0), "R", "opening", [3], "a2")],
        areas=['a1', 'a2'],
        inner=[("a1", "a2", 'PEGS0', 'PEGS0')],
        checks=[("a1", "droppedkey", 0x132, 'STALFOSDROP')]),
    "133": dict(pos=(4, 6), cells={(0, 0): 0x133},
        slots=[("133.U", (0, 0), "U", "opening", [2], "a2"), ("133.L", (0, 0), "L", "opening", [3], "a1"), ("133.R", (0, 0), "R", "opening", [3], "a1")],
        areas=['a1', 'a2'],
        inner=[("a1", "a2", 'PEGS1', 'PEGS1')],
        checks=[("a1", "owl", 0x133, None)]),
    "134": dict(pos=(5, 6), cells={(0, 0): 0x134},
        slots=[("134.U", (0, 0), "U", "opening", [4], "a1"), ("134.L", (0, 0), "L", "opening", [3], "a2"), ("134.R", (0, 0), "R", "opening", [2], "a1")],
        areas=['a1', 'a2'],
        inner=[],
        checks=[("a2", "droppedkey", 0x134, 'BOMB_OR_SPIN')]),
    "135": dict(pos=(6, 6), cells={(0, 0): 0x135},
        slots=[("135.O", (0, 0), "O", "key", [7], "a1"), ("135.L", (0, 0), "L", "opening", [2], "a1")],
        areas=['a1'],
        inner=[],
        checks=[]),
    "136": dict(pos=(2, 7), cells={(0, 0): 0x136},
        slots=[("136.O", (0, 0), "O", "opening", [4], "a1")],
        areas=['a1', 'a2'],
        inner=[],
        checks=[("a1", "chest", 0x136, 'BRACELET')]),
    "137": dict(pos=(3, 7), cells={(0, 0): 0x137},
        slots=[("137.O", (0, 0), "O", "key", [4], "a1")],
        areas=['a1'],
        inner=[],
        checks=[("a1", "chest", 0x137, 'MIMIC')]),
    "138": dict(pos=(4, 7), cells={(0, 0): 0x138},
        slots=[("138.O", (0, 0), "O", "opening", [2], "a1"), ("138.R", (0, 0), "R", "opening", [4], "a3")],
        areas=['a1', 'a2', 'a3'],
        inner=[("a1", "a2", 'PEGS0', 'PEGS0'), ("a1", "a3", 'PEGS0', 'PEGS0')],
        checks=[("a2", "chest", 0x138, None)]),
    "139": dict(pos=(5, 7), cells={(0, 0): 0x139},
        slots=[("139.O", (0, 0), "O", "opening", [4], "a1"), ("139.L", (0, 0), "L", "opening", [4], "a4")],
        areas=['a1', 'a4', 'sw'],   # sw: Feld über dem Schalter rechts unten
        inner=[("a4", "a1", 'PEGS0:FEATHER', 'PEGS0:FEATHER'), ("a1", "sw", 'FEATHER', 'FEATHER'), ("a4", "sw", 'PEGS0:FEATHER', 'PEGS0:FEATHER')],
        checks=[("a1", "chest", 0x139, 'FEATHER')]),
    # Bossweg: 12D (Treppe aus der Seitenansicht, Gruben, Nightmare-Tür) -> 12B Boss -> 12A Instrument. Innen fest.
    "bossweg": dict(fixed=(5, 3), pos=(5, 3), cells={(0, 0): 0x12A, (1, 0): 0x12B, (1, 1): 0x12D},
        slots=[], areas=["start", "predoor", "boss"],
        inner=[("start", "predoor", "FEATHER", "FEATHER"), ("predoor", "boss", "NIGHTMARE", "BOSS")],
        checks=[("boss", "heart", 0x12B, "BOSS"), ("boss", "instrument", 0x12A, "BOSS")]),
}

ENTRANCE = ("136", "a1")
SWITCHES = [("122", "a1"), ("122", "a2"), ("122", "a3"), ("124", "a1"), ("133", "a1"), ("138", "a1"), ("138", "a2"), ("139", "sw")]   # (Raum, Bereich) mit Kristallschalter
WIDTHS = {'121.U': 1, '121.R2': 1, '122.L2': 1, '122.R2': 1, '123.L2': 1, '123.R2': 1, '124.U': 1, '124.L2': 1, '126.O': 1, '126.U': 1, '127.O': 1, '129.O': 1, '133.U': 6, '134.R': 4, '135.L': 4, '138.O': 6}

# Treppen über Seitenansichten: (von, nach, Anforderung hin, Anforderung zurück)
FIXED_LINKS = [
    (("12F", "a1"), ("12C", "a1"), "FEATHER", "FEATHER"),        # 12F -> 13F/13E -> 12C
    (("129", "a4"), ("127", "a1"), "FEATHER", "FEATHER"),        # 129 -> 13C/13D -> 127
    (("125", "a1"), ("bossweg", "start"), "POTROOM_BRACELET", None),   # 125 -> 13B/13A -> 12D
]
# Einbahn-Warps
PORTALS = [(("128", "mb"), ("136", "a1"), "MINIBOSS"),     # Miniboss-Portal
           (("126", "a2"), ("136", "a1"), None)]           # Sauger warpt zum Eingang
# Für "Full": Kein Raum in D2 ist trennbar (Töpfe, Schalter, Gruben, Gegner koppeln die Teile).
REQUIRED_AREAS = {"128": ["mb"], "bossweg": ["start", "boss"]}
