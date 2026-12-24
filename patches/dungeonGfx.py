"""Door Shuffle "Full": Räume aus anderen Dungeons mit den Kacheln ihres Heimat-Dungeons zeichnen.

Code: patches/bank3e.asm/dungeongfx.asm. Hier wird die Tabelle gefüllt (Heimat je Raum $1xx/$2xx/$3xx, Quellen der
Boden-, Wand- und Einrichtungs-Kacheln je Dungeon D1-D8 und Farb-Dungeon) und das vollständige Laden der Dungeon-Kacheln
durch das Spiel markiert (danach gilt wieder der Kachelsatz von hMapId).
"""
from assembler import ASM

STUB_ADDR = 0x3EA0   # freier Bereich in Bank $20


SETS = 9             # Kachelsätze D1-D8, Farb-Dungeon
ROOMS = 0x220        # Räume $100-$31F
HOME_OFFSET = 5 + SETS * 5   # ab Kennung "DGFX": Heimat je Raum $100-$31F, 4 Bit (gerade Räume unten), $F = keiner


def _table(rom):
    offset = rom.banks[0x3E].find(b"DGFX")
    assert offset >= 0, "Kennung DGFX in Bank $3E nicht gefunden"
    return offset


def enabled(rom):
    offset = rom.banks[0x3E].find(b"DGFX")
    return offset >= 0 and rom.banks[0x3E][offset + 4] != 0


def get_home(rom, room):
    """Kachelsatz (0-7, 8 = Farb-Dungeon), mit dem der Raum gezeichnet wird, $F = der des Dungeons"""
    value = rom.banks[0x3E][_table(rom) + HOME_OFFSET + (room - 0x100) // 2]
    return value >> 4 if room & 1 else value & 0x0F


def set_home(rom, room, home):
    addr = _table(rom) + HOME_OFFSET + (room - 0x100) // 2
    value = rom.banks[0x3E][addr]
    rom.banks[0x3E][addr] = value & 0x0F | home << 4 if room & 1 else value & 0xF0 | home


def installReadHelper(rom):
    """Lesehilfe in Bank 0 (rst $28): a = Bank, hl = Adresse -> a = Byte, kehrt immer nach Bank $3E zurück.
    Für den Code in Bank $3E (Door Shuffle, Kachel-Nachladen, Tür-Kacheln), daher immer eingebaut."""
    code = ASM("""
        call $080C
        ld   a, [hl]
        push af
        ld   a, $3E
        call $080C
        pop  af
        ret
    """)
    data = bytes.fromhex(code.decode() if isinstance(code, (bytes, bytearray)) else code)   # ASM liefert Hex-Text
    if bytes(rom.banks[0x00][0x0028:0x0028 + len(data)]) != data:
        rom.patch(0x00, 0x0028, "00" * len(data), data.hex())


def apply(rom, settings):
    if getattr(settings, "doorshuffle", "") not in ("grouped", "full"):
        return
    from doorshuffle import layout
    bank = rom.banks[0x3E]
    offset = _table(rom)
    b20 = rom.banks[0x20]
    data = bytearray([1])
    for m in range(8):
        floor = b20[0x0589 + m]   # DungeonFloorTilesPointers (Seite in Bank DungeonsTiles)
        walls = b20[0x05A9 + m]   # DungeonWallsTilesPointers (gleiche Bank)
        items = b20[0x05CA + m]   # DungeonItemsTilesPointers (Bank DungeonItemsTiles)
        data += bytes([0x0D | 0x20, floor, walls, 0x12 | 0x20, items])   # GBC-Bänke
    data += bytes([0x35, 0x60, 0x4A, 0x35, 0x61])   # Farb-Dungeon (ColorDungeonTiles); seine Wände werden nie nachgeladen
    data += bytes([0xFF] * (ROOMS // 2))
    assert len(data) == HOME_OFFSET - 4 + ROOMS // 2
    bank[offset + 4:offset + 4 + len(data)] = data
    for d in range(0, 9):
        for u in layout.DATA[d].UNITS.values():
            for room in u.get("cells", {}).values():
                if 0x100 <= room < 0x320:
                    set_home(rom, room, d - 1 if d else 8)

    # Vollständiges Laden der Dungeon-Kacheln (TilesetLoadHandlersTable, Eintrag 6 = LoadIndoorTiles):
    # vorher $DD80/$DD82 auf $FF setzen (geladen ist dann der Satz von hMapId, kein Nachladen offen)
    assert not any(rom.banks[0x20][STUB_ADDR:STUB_ADDR + 12]), "Bank $20 ab $7EA0 nicht frei"
    rom.patch(0x20, STUB_ADDR, "00" * 12, ASM("""
        ld   a, $FF
        ld   [$DD80], a
        ld   [$DD82], a
        jp   $2C28
    """), fill_nop=True)
    rom.patch(0x20, 0x066E, "282C", "%02X%02X" % ((0x4000 + STUB_ADDR) & 0xFF, (0x4000 + STUB_ADDR) >> 8))


_DIR = {"R": (1, 0, "L"), "L": (-1, 0, "R"), "U": (0, 1, "O"), "O": (0, -1, "U")}
TILESET_TABLE = 0x2EB3   # IndoorsTilesetsTable in Bank $20 (Räume $100-$2FF)


def fix_inherited_tilesets(rom):
    """Viele Dungeon-Räume haben im Original keinen eigenen Raum-Kachelsatz ($FF = "vom vorigen Raum behalten").
    Im Original kommt man in sie nur aus Räumen mit passendem Satz; mit gemischten Türen nicht mehr (z.B. falsche
    Statuen oder Zeichen auf dem Boden). Hier bekommt jeder solche Raum fest den Satz, den er im Original von
    seinen Nachbarn erbt (Nachbarn über die Original-Türen und Treppen; bei mehreren der häufigste)."""
    import collections
    from doorshuffle import layout
    table = rom.banks[0x20]

    def tval(room):
        return table[TILESET_TABLE + room - 0x100]

    for data in layout.DATA.values():
        slots = []
        for u in data.UNITS.values():
            px, py = u["pos"]
            for s in u["slots"]:
                dx, dy = s[1]
                slots.append(((px + dx, py + dy), s[2], tuple(s[4]), u["cells"][s[1]]))
        index = {(c, side, off): room for c, side, off, room in slots}
        adj = collections.defaultdict(set)
        for c, side, off, room in slots:
            ddx, ddy, opp = _DIR[side]
            other = index.get(((c[0] + ddx, c[1] + ddy), opp, off))
            if other:
                adj[room].add(other)
                adj[other].add(room)
        for link in getattr(data, "FIXED_LINKS", []):
            a, b = link[0][0], link[1][0]
            ra = list(data.UNITS[a].get("cells", {}).values()) if a in data.UNITS else []
            rb = list(data.UNITS[b].get("cells", {}).values()) if b in data.UNITS else []
            if len(ra) == 1 and len(rb) == 1:
                adj[ra[0]].add(rb[0])
                adj[rb[0]].add(ra[0])
        rooms = {room for u in data.UNITS.values() for room in u.get("cells", {}).values()}
        new = {}
        for room in sorted(rooms):
            if not 0x100 <= room < 0x300 or tval(room) != 0xFF:
                continue
            seen, layer = {room}, [room]
            while layer:
                nxt = []
                for y in layer:
                    for n in sorted(adj[y]):
                        if n not in seen:
                            seen.add(n)
                            nxt.append(n)
                votes = collections.Counter(tval(n) for n in nxt if tval(n) != 0xFF)
                if votes:
                    new[room] = max(sorted(votes), key=lambda v: votes[v])
                    break
                layer = nxt
        for room, value in new.items():
            table[TILESET_TABLE + room - 0x100] = value


def fix_spritesheets(rom):
    """Sprites (Gegner, Statuen usw.) in gemischten Dungeons.

    1) Die hebbaren Statuen (Entity $9D) gibt es im Original nur in D6. Ihr Programm nimmt aber in D2 (hMapId 1)
       andere Kacheln (Platz 3), die in D2 nie geladen werden; liegt ein D6-Statuenraum in D2, erscheint
       Zeichensalat. Daher immer die normalen Kacheln (Platz 0, wie updateSpriteData sie lädt).
    2) Unterscheiden sich bei einem Raumwechsel mehr als 2 der 4 Sprite-Kachelsätze, lädt das Original nur 2
       davon. Der Rest wird gemerkt und gleich danach nachgeladen (bank3e.asm/dungeongfx.asm, DungeonSheetRequest).
    """
    # LiftableStatueEntityHandler: "cp MAP_BOTTLE_GROTTO / jr nz" -> immer überspringen
    rom.patch(0x19, 0x004D, "F0F7FE012003", "F0F7FE011803")

    # Raumwechsel: mehr als 2 neue Sprite-Kachelsätze nicht verlieren (SelectRoomTilesets, Bank 0)
    rom.patch(0x00, 0x0E0D,
              "02F0D7A7280B7AEA0DC13E01EA0EC1180B3CE0D77AEA97C13E01E091",
              ASM("""
        push hl
        push de
        ld   a, e
        ld   [$DD88], a
        ld   a, d
        ld   [$DD89], a
        ld   a, $20
        rst  8
        pop  de
        pop  hl
        ld   a, $20
        ld   [$2100], a
    """), fill_nop=True)
