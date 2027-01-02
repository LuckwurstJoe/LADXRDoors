"""Räume auf andere Raum-Plätze umziehen, auch über die Raumgruppen hinweg (z.B. D8-Raum $2xx auf einen D2-Platz $1xx).

Begriffe:
  Raum  = der Inhalt mit seiner Original-Nummer (Objekte, Gegner, Truhe, Ereignis, ...)
  Platz = die Nummer, unter der das Spiel den Raum führt. Die ersten Stellen entscheiden über die Gruppe:
          $1xx für die Karten D1-D6, $2xx für D7/D8, $3xx für den Farb-Dungeon (Karte $FF, 22 Räume). Alle Gruppen
          sind voll, deshalb wird immer getauscht.

Wird ganz am Ende aufgerufen (nach allen anderen Patches, nach updateSpriteData und vor rom.save). Bis dahin
arbeiten alle Patches, Item-Plätze und die Logik mit den Original-Nummern; erst hier werden alle Tabellen, die das
Spiel mit der Raum-Nummer liest, gemeinsam umsortiert.

Mit set_identity (Door Shuffle "Full") merkt sich das Spiel außerdem zu jedem Platz, welcher Raum darin liegt: LoadRoom
legt Original-Raum und Heimat-Karte in zwei HRAM-Bytes ab (romTables.RoomOverflow). Alle fest eingebauten Abfragen auf
bestimmte Räume oder Dungeons, die zum Rauminhalt gehören, lesen dann diese Bytes statt hMapRoom/hMapId (ROOM_CHECKS,
MAP_CHECKS). Damit verhält sich jeder Raum überall genau wie an seinem Original-Platz.

Was am Platz bleibt (also vom Ziel-Dungeon kommt): Raster-Position, Musik, Palette, Boden- und Wandkacheln,
Schlüssel/Karte/Kompass, Raum-Status im Spielstand.
"""
from assembler import ASM

COLOR_MAP = 0xFF        # hMapId im Farb-Dungeon
# Tabellen mit einem Byte je Raum, für die Räume $100-$315: (Bank, Adresse des Eintrags von Raum $100)
BYTE_TABLES = {
    "Ereignis":           (0x14, 0x0000),
    "Truhe":              (0x14, 0x0660),
    "Kachelsatz":         (0x20, 0x2EB3),
    "Schlüssel-Drop":     (0x3E, 0x3900),   # nur mit Bank $3E (LADXR)
    "Eule/Schlüsselloch": (0x3E, 0x3C16),   # nur mit Bank $3E (LADXR)
}
DUNGEON_MAPS = tuple(range(8)) + (COLOR_MAP,)


def grid_addr(map_nr):
    """Bank $14: 8x8-Raster einer Karte"""
    return 0x0220 + (11 if map_nr == COLOR_MAP else map_nr) * 64


def minimap_addr(map_nr):
    """Bank $02: Minimap einer Karte, gleiches Raster"""
    return 0x2479 + (9 if map_nr == COLOR_MAP else map_nr) * 64


def grid_addrs(map_nr):
    """Alle Raster einer Karte: D7 hat nach dem Einsturz ein zweites"""
    return (grid_addr(map_nr), 0x0220 + 12 * 64) if map_nr == 6 else (grid_addr(map_nr),)


def minimap_addrs(map_nr):
    return (minimap_addr(map_nr), 0x2679) if map_nr == 6 else (minimap_addr(map_nr),)


def map_of(dungeon):
    """Dungeon-Nummer (1-8, 0 = Farb-Dungeon) -> hMapId"""
    return COLOR_MAP if dungeon == 0 else dungeon - 1

# Räume mit fest eingebauten Abfragen im Spiel, zusätzlich zu Eingängen, Bosswegen und Minibossen (siehe fixed_rooms).
# Wird in Schritt 3 (Sondercode umstellen) kleiner.
SPECIAL_ROOMS = {
    "D4 Schlüssel fällt in die Seitenansicht (Abfrage prüft nur $69, trifft auch 269)": (0x169, 0x17C, 0x269),
    "D4 Kachel-Puzzle": (0x163, 0x167),
    "D4 Bosskampf in der Seitenansicht": (0x1EF, 0x1FF),
    "D5 Master Stalfos": (0x180, 0x184, 0x192, 0x195, 0x196),
    "D6 Sonderabfrage": (0x1B0, 0x1C4, 0x1CE),
    "D8 Seitenansicht mit eigener Palette": (0x264, 0x265, 0x266, 0x267, 0x26A, 0x26B),
}
_fixed_cache = {}

# Abfragen "ldh a, [hMapRoom]" auf bestimmte Räume, die zum Rauminhalt gehören: (Bank, Adresse)
ROOM_CHECKS = [
    (0x00, 0x33E4),   # D6 1C4: zwei Fackeln
    (0x02, 0x1E06),   # D4 169: Schlüssel fällt durch das Loch
    (0x02, 0x2CD1), (0x02, 0x2D1F), (0x02, 0x2DCC),   # Seitenansicht: Ausgänge oben/unten (z.B. D5 1A3)
    (0x02, 0x107A),   # D5 18D: Abtauchen führt in die Seitenansicht 1A3
    (0x03, 0x0943),   # D8 265: Plattform
    (0x03, 0x08CD),   # D5 Master Stalfos
    (0x03, 0x0F2D),   # Schlüssel-Entity (Sonderräume, D4 17C)
    (0x03, 0x1276), (0x03, 0x11BE),   # Schiebeblöcke in x97/xC7
    (0x03, 0x248F),   # Schlüssel aufheben (LADXR: 17C, Original: 180)
    (0x07, 0x2B1F), (0x07, 0x2B3A), (0x07, 0x2E08), (0x07, 0x2EE8),   # D5 Master Stalfos
    (0x07, 0x2453),   # D2 13B: Plattform
    (0x18, 0x3A83),   # Zauberpulver
    (0x36, 0x22D1), (0x36, 0x22F3), (0x36, 0x2359),   # D0: Farbschalter
    (0x02, 0x2038), (0x02, 0x206C), (0x02, 0x207B),   # D0: Ereignisse der Farbrätsel
    (0x02, 0x144B), (0x02, 0x1461),   # D0 308: Stelle, an der der Schlüssel fällt
    (0x20, 0x07F7),   # D0: bewegte Kacheln je Raum
    (0x36, 0x2D54),   # D0: Palette je Raum
]
# Von LADXR-Patches ersetzt, nur im Original vorhanden
ROOM_CHECKS_OPTIONAL = [
    (0x03, 0x1C99), (0x03, 0x2495),
    (0x07, 0x3C41), (0x07, 0x3C4D), (0x07, 0x3CA4),   # Truhen: L2-Armband, L2-Schild, Master-Stalfos-Brief
]
MAP_CHECKS_OPTIONAL = [
    (0x07, 0x3C3B),   # Truhen-Sprite
]
# Abfragen "ldh a, [hMapId]" auf bestimmte Dungeons, die zum Rauminhalt gehören
MAP_CHECKS = [
    (0x02, 0x2910),   # Seitenansicht: Wasser ist in D8 Lava
    (0x04, 0x3D22), (0x04, 0x3E10),   # Bombites
    (0x04, 0x150C),   # fliegende Kacheln
    (0x04, 0x282B),   # Staubsauger
    (0x05, 0x286F),   # Dodongo-Schlangen
    (0x05, 0x3ECC),   # Miniboss besiegt
    (0x06, 0x3E88),   # Gibdo
    (0x06, 0x12C8),   # Hinox
    (0x06, 0x2C71), (0x06, 0x2CC4), (0x06, 0x2EE3),   # Rolling Bones
    (0x07, 0x37A7),   # Stachelkäfer
    (0x15, 0x0F09),   # Stalfos werfen ab D4 Knochen
    (0x18, 0x148A),   # Schalter für bewegliche Blöcke
    (0x04, 0x29AE),   # Kugel-Ritter
    (0x07, 0x34B8),   # fliegende Kacheln: Anzahl je Dungeon (für den Farb-Dungeon gibt es keinen Eintrag)
    # Farb-Dungeon
    (0x00, 0x227B), (0x00, 0x2FDC), (0x00, 0x3037),   # Kacheln der Objekte (Farbfelder)
    (0x00, 0x2A1A),   # Eigenschaften der Objekte (Farbfelder)
    (0x00, 0x34B6),   # sprengbare Blöcke
    (0x00, 0x1C5A), (0x00, 0x1CAC),   # bewegte Kacheln
    (0x02, 0x3AAE),   # Rubine im Geheimraum
    (0x02, 0x1443), (0x02, 0x1459),   # Stelle, an der der Schlüssel fällt
    (0x03, 0x0A40), (0x06, 0x30AD),   # Tunika-Fee statt Feenbrunnen
    (0x03, 0x0CB6),   # Karakoros fallen in die Löcher
    (0x03, 0x205D),   # Zauberpulver
    (0x06, 0x0AC3), (0x06, 0x3B11), (0x18, 0x3759),   # Farb-Geist, Karakoro-Rätsel, Miniboss
    (0x20, 0x08CF),   # Farbfelder und Rubine: Reaktion auf Link
    (0x36, 0x2D4D),   # Palette je Raum
]


def _patch_checks(rom, moves):
    """Abfragen auf Original-Raum und Heimat-Karte umstellen, feste Raum-Status-Adressen auf den neuen Platz"""
    overflow = rom.room_overflow
    id_room, id_map = overflow.HRAM_ROOM & 0xFF, overflow.HRAM_MAP & 0xFF
    for checks, old, new, optional in ((ROOM_CHECKS, 0xF6, id_room, False), (ROOM_CHECKS_OPTIONAL, 0xF6, id_room, True),
                                       (MAP_CHECKS, 0xF7, id_map, False), (MAP_CHECKS_OPTIONAL, 0xF7, id_map, True)):
        for bank_nr, addr in checks:
            bank = rom.banks[bank_nr]
            if (bank_nr, addr) == (0x02, 0x2DCC) and bank[addr:addr + 3] == b"\xCD\xE0\x7C":
                addr = bank.index(b"\xF0\xF6\xFE\xE8", 0x3CE0, 0x3D00)   # Overworld Shuffle hat die Abfrage hierher verlegt
            if bank[addr:addr + 2] == bytes([0xF0, old]):
                bank[addr + 1] = new
            else:
                assert optional, f"Abfrage {bank_nr:02X}:{addr + 0x4000:04X} nicht gefunden"
    # LADXR (enemies.py): Minibosse in D3 145 und im Armos-Tempel
    bank = rom.banks[0x14]
    addr = bank.find(bytes.fromhex("F0F6FE45C8FE7FC8"), 0x3FE0)
    if addr >= 0:
        bank[addr + 1] = overflow.HRAM_ROOM & 0xFF

    _patch_miniboss_defeated(rom, id_room, id_map)

    # Kristalle mit den Stiefeln zerbrechen (02:733B): Auch hier gilt Karte 0 als Oberwelt, in D1 blieben sie stehen (D3 14F und 15C,
    # D5 190). Stattdessen wIsIndoor fragen; der Platz dafür kommt vom kürzeren letzten Sprung.
    rom.patch(0x02, 0x333B,
              "F0F7A7F0AF286BFE882809FE4E2805FE4FC2AD73",
              "FAA5DB"     # ld   a, [wIsIndoor]
              "A7"         # and  a
              "F0AF"       # ldh  a, [hObjectUnderEntity]
              "286A"       # jr   z, $73AD
              "FE882808"   # cp   $88 / jr z, $734F
              "FE4E2804"   # cp   $4E / jr z, $734F
              "FE4F205E")  # cp   $4F / jr nz, $73AD
    # Tauchen (02:5024): Das Spiel behandelt Karte 0 wie die Oberwelt, in D1 ginge das Abtauchen in D5 18D dann nicht.
    # Stattdessen fragen, ob Link drinnen ist, und für die Höhle mit dem versunkenen Herzteil die Heimat-Karte nehmen.
    rom.patch(0x02, 0x1024,
              "F0F7A7280CFE1F204DF0F6FEF220461806F0F6FE78203E",
              "FAA5DB"     # ld   a, [wIsIndoor]
              "A7"         # and  a
              "3E78"       # ld   a, $78             ; Oberwelt: Burggraben (Herzteil)
              "2808"       # jr   z, .room
              "F0%02X"     # ldh  a, [Heimat-Karte]
              "FE1F"       # cp   $1F               ; Höhle mit dem versunkenen Herzteil
              "2048"       # jr   nz, $507A         ; sonst: Abtauchen in D5 18D (ROOM_CHECKS)
              "3EF2"       # ld   a, $F2
              "5F"         # .room: ld e, a
              "F0F6"       # ldh  a, [hMapRoom]
              "BB"         # cp   e
              "203F"       # jr   nz, .return
              "00" % id_map)   # weiter mit dem Herzteil

    # Feste Adressen im Raum-Status ($D900 + Raum): (Bank, von, bis, Befehl, Raum)
    for bank_nr, start, end, opcode, room in (
            (0x03, 0x0F58, 0x0F5B, 0xFA, 0x169), (0x03, 0x248F, 0x24B7, 0x21, 0x169),
            (0x03, 0x08DB, 0x08DE, 0xFA, 0x184), (0x03, 0x08E2, 0x08E5, 0xFA, 0x192), (0x03, 0x08E9, 0x08EC, 0xFA, 0x195)):
        bank = rom.banks[bank_nr]
        addr = bank.find(bytes([opcode, room & 0xFF, 0xD9]), start, end)
        assert addr >= 0, f"Raum-Status von {room:03X} nicht gefunden"
        slot = moves.get(room, room)
        status = 0xDDE0 + (slot & 0xFF) if slot >= 0x300 else 0xD800 + slot
        bank[addr + 1], bank[addr + 2] = status & 0xFF, status >> 8


def _patch_miniboss_defeated(rom, id_room, id_map):
    """Manche Minibosse vermerkt das Original in den hinteren Dungeons nicht als besiegt, weil sie dort nur als
    Wiederholung vorkommen: Gohma und Dodongo ab D6, Hinox, Cue Ball und Smasher ab D7, Rolling Bones in D8. Liegt ein
    Minibossraum von dort jetzt anderswo, bliebe damit der Teleporter aus. Daher nach dem Original-Raum fragen:
    Nur die Wiederholungen selbst (Dodongo 1C7/23D, Hinox 21B/24E, Cue Ball 238, Smasher 25B,
    Rolling Bones 254) bleiben ausgenommen."""
    rom.banks[0x06][0x2CC4:0x2CC9] = bytes([0xF0, id_room, 0xFE, 0x54, 0xC8])
    for bank_nr, addr, map_reg, first, rooms in ((0x05, 0x3ECC, id_map, 0x05, (0xC7, 0x3D)),
                                                 (0x06, 0x1355, 0xF7, 0x06, (0x1B, 0x4E, 0x38, 0x5B))):
        bank = rom.banks[bank_nr]
        assert bank[addr:addr + 5] == bytes([0xF0, map_reg, 0xFE, first, 0xD0]), f"Miniboss-Abfrage {bank_nr:02X}"
        code = bytes([0xF0, id_map, 0xFE, 0x15, 0xC8, 0xFE, 0x16, 0xC8,   # Moblin-Höhle, Armos-Tempel: wie im Original nicht vermerken
                      0xF0, id_room]) + b"".join(bytes([0xFE, room, 0xC8]) for room in rooms) + b"\xC9"
        if any(bank[0x4000 - len(code):]):
            continue   # belegt (evilshop.py): dann bleibt es bei der Abfrage des Originals
        bank[0x4000 - len(code):] = code
        stub = 0x8000 - len(code)
        bank[addr:addr + 5] = bytes([0xCD, stub & 0xFF, stub >> 8, 0xC8, 0x00])   # call stub / ret z


TILESET_COLOR = 0x1E    # Raum-Kachelsatz der meisten Farb-Dungeon-Räume (im Original: feste Adresse ColorDungeonTiles + $200)
TILESET_TABLE = 0x2EB3  # Bank $20, Raum $100
ATTR_CODE = 0x3199      # Bank $1A, frei bis zum Ende
ATTR_FOREIGN = 0x3F10   # Bank $23, frei: Farben der Objekte $50-$66 für Räume anderer Dungeons im Farb-Dungeon
PALETTE_CODE = 0x3E80   # Bank $21, frei bis zum Ende
PALETTE_UNKNOWN_E = 0xDDD5
BOSS_SIDEVIEW = (0x1EF, 0x1FF, 0x2E8, 0x2F8)
PALETTE_TABLE = 0x123A  # Bank $21: Karte, Raum, Richtung, Palette ($2D Einträge, siehe _fix_room_palettes)
PALETTE_KEEP = 5        # so viele davon bleiben, dahinter liegt die Liste der Räume mit eigenen Sprite-Farben
PALETTE_DIRTY = 0xDD96  # 1 = Palette 0/7 sind gerade die eines Farb-Dungeon-Raums
PALETTE_LATER = 0xDD97  # 1 = die Sprite-Paletten kommen in der nächsten Bildpause dran (_patch_palette_copy)


def _attributes_addr(rom, map_nr):
    """Farben der Objekte einer Karte (Bank $23, 4 Bytes je Objekt)"""
    if map_nr == COLOR_MAP:
        return 0x2000
    entry = 0x1E76 + 0x200 + map_nr * 2
    return (rom.banks[0x1A][entry] | rom.banks[0x1A][entry + 1] << 8) & 0x3FFF


def _color_tilesets(rom, moves):
    """Raum-Kachelsätze des Farb-Dungeons in der normalen Tabelle. Das Original lädt sie über eine eigene Tabelle
    (20:45EA, Bank und Seite je Raum); bis auf einen sind es ganz normale Sätze."""
    table = rom.banks[0x20]
    for n in range(22):
        page, bank = table[0x05EA + n * 2], table[0x05EA + n * 2 + 1]
        if bank == 0x2D:
            value = page - 0x50
        else:
            assert (bank, page) == (0x35, 0x62)
            value = TILESET_COLOR
        table[TILESET_TABLE + moves.get(0x300 + n, 0x300 + n) - 0x100] = value


def _patch_color_tilesets(rom):
    """Farb-Dungeon-Räume laden ihren Kachelsatz auf dem normalen Weg, nur $1E kommt aus Bank $35."""
    # Raumwechsel (LoadTiles): hl = IndoorTiles, bc = Häppchen * $40
    rom.patch(0x00, 0x061C, "F0F7FEFF200D3E20EA0021CD1646EA00211812", ASM("""
        ldh  a, [$FF94]      ; hWorldTileset
        cp   $%02X
        jr   nz, $0D         ; -> $062F
        ld   a, $35
        ld   [$2100], a
        ld   hl, $6200
        add  hl, bc
        jr   $14             ; -> $0641
    """ % TILESET_COLOR), fill_nop=True)
    # Betreten (LoadRoomSpecificTiles): de = Ziel
    rom.patch(0x00, 0x2F4B, "F0F7FEFF2006F0F6FE122012210050F094FEFF2809C65067010001CD1429", ASM("""
        ldh  a, [$FF94]
        cp   $FF
        jr   z, end
        cp   $%02X
        jr   nz, normal
        ld   a, $35
        ld   [$2100], a
        ld   a, $12
    normal:
        add  a, $50
        ld   h, a
        ld   l, $00
        ld   bc, $0100
        call $2914
    end:
    """ % TILESET_COLOR), fill_nop=True)


def _patch_color_attributes(rom, moves):
    """Farben der Objekte: Die Objekte $50-$66 sind im Farb-Dungeon die Farbfelder, sonst etwas anderes. Sie bekommen
    die Farben passend zum Raum, alle anderen Objekte die des Gastdungeons."""
    assert not any(rom.banks[0x1A][ATTR_CODE:ATTR_CODE + 0x60]), "Bank $1A ab $7199 nicht frei"
    rom.patch(0x1A, 0x25A6, "F0F7FEFF", ASM("call $%04X\nnop" % (0x4000 + ATTR_CODE)))
    # Ergebnis: a = Karte, deren Farben gelten (Z = Farb-Dungeon). Auf dem Stapel liegt die Objekt-Nummer * 4.
    code = ASM("""
        ldh  a, [$FFF7]
        ld   c, a
        ldh  a, [$FFFC]
        cp   c
        jr   z, done
        cp   $FF
        jr   z, special      ; Farb-Dungeon-Raum in einem anderen Dungeon
        ld   a, c
        cp   $FF
        jr   nz, done        ; beides normale Dungeons
    special:
        push hl
        db   $F8, $04        ; ld hl, sp+4
        ld   a, [hl+]
        ld   h, [hl]
        ld   l, a
        ld   a, h
        dec  a
        jr   nz, normal
        ld   a, l
        sub  $40
        jr   c, normal       ; unter $50
        cp   $5C
        jr   nc, normal      ; über $66
        ld   a, c
        cp   $FF
        jr   z, foreign
        pop  hl
        ld   a, $FF
        jr   done
    foreign:                 ; anderer Raum im Farb-Dungeon: eigene kleine Tabelle
        push de
        ld   de, $%04X
        add  hl, de
        ld   d, h
        ld   e, l
        db   $F8, $06        ; ld hl, sp+6
        ld   a, e
        ld   [hl+], a
        ld   [hl], d
        pop  de
    normal:
        pop  hl
        ld   a, c
    done:
        cp   $FF
        ret
    """ % (ATTR_FOREIGN - 0x2000 - 0x50 * 4))
    rom.patch(0x1A, ATTR_CODE, "00" * (len(code) // 2), code)

    # Farben für fremde Räume im Farb-Dungeon: Paletten-Nummern ihrer Dungeons auf die ähnlichste dort umrechnen
    bank, palettes = rom.banks[0x23], rom.banks[0x21]
    pointers = (palettes[0x0136] | palettes[0x0137] << 8) - 0x4000

    def colors(map_nr):
        addr = 0x27D0 if map_nr == COLOR_MAP else (palettes[pointers + map_nr * 2] | palettes[pointers + map_nr * 2 + 1] << 8) - 0x4000
        result = []
        for n in range(32):
            c = palettes[addr + n * 2] | palettes[addr + n * 2 + 1] << 8
            result.append((c & 31, c >> 5 & 31, c >> 10 & 31))
        return [result[n * 4:n * 4 + 4] for n in range(8)]
    here = colors(COLOR_MAP)
    here[7] = [(13, 16, 29), (5, 10, 31), (4, 5, 15), (0, 0, 0)]   # Palette 7 ist dort blau (siehe _patch_color_palettes)

    def translate(map_nr):
        return [min(range(8), key=lambda q: (sum(abs(a - b) for x, y in zip(pal, here[q]) for a, b in zip(x, y)), q != p))
                for p, pal in enumerate(colors(map_nr))]
    from doorshuffle import layout
    from roomEditor import RoomEditor
    votes, own = {}, set()
    for nr, data in layout.DATA.items():
        lookup = translate(nr - 1) if nr else None
        for u in data.UNITS.values():
            for room in u["cells"].values():
                for obj in set(RoomEditor(rom, moves.get(room, room)).getTileArray()):
                    if nr == 0:
                        own.add(obj)
                        continue
                    addr = _attributes_addr(rom, nr - 1) + obj * 4
                    value = bytes(b & 0xF8 | lookup[b & 7] for b in bank[addr:addr + 4])
                    votes.setdefault(obj, {}).setdefault(value, set()).add(room)
    assert not any(bank[ATTR_FOREIGN:ATTR_FOREIGN + 0x17 * 4]), "Bank $23 ab $7F10 nicht frei"
    for obj, values in votes.items():
        best = max(sorted(values), key=lambda v: len(values[v]))
        if 0x50 <= obj <= 0x66:
            addr = ATTR_FOREIGN + (obj - 0x50) * 4
        elif obj not in own and bank[0x2000 + obj * 4:0x2004 + obj * 4] == bytes(4):
            addr = 0x2000 + obj * 4   # im Farb-Dungeon nie benutzt und ohne Eintrag
        else:
            continue
        bank[addr:addr + 4] = best


def _patch_color_palettes(rom):
    """Hintergrund-Paletten: Farbfelder brauchen Grün (0), Rot (2, überall gleich) und Gelb/Blau (7, je Raum). In einem
    anderen Dungeon gelten 0 und 7 nur, solange Link in dem Farb-Dungeon-Raum ist. Umgekehrt bekommen andere Räume im
    Farb-Dungeon Blau auf 7 (Wasser)."""
    bank = rom.banks[0x21]
    assert not any(bank[PALETTE_CODE:0x4000]), "Bank $21 ab $7E80 nicht frei"
    b36 = rom.banks[0x36]
    data = bytes(b36[0x2D11:0x2D11 + 22]) + bytes(b36[0x2CC1:0x2CC1 + 32])   # Palette 7 je Raum, dann die vier Paletten
    base = 0x4000 + PALETTE_CODE
    labels = {}
    source = """
        db   %s
    LoadRoomHook:            ; am Ende von LoadRoom, danach weiter wie im Original
        ldh  a, [$FFFE]
        and  a
        jr   z, .done
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   z, .done
        ldh  a, [$FFF7]
        cp   $FF
        jr   z, .inColorDungeon
        ldh  a, [$FFFC]
        cp   $FF
        jr   z, .colorRoom
        ld   a, [$%04X]
        dec  a
        jr   nz, .done
        ld   [$%04X], a      ; 0
        ldh  a, [$FFF7]
        cp   $08
        jr   nc, .done
        call RestoreHost
        jr   .update
    .colorRoom:
        ld   a, $01
        ld   [$%04X], a
    .inColorDungeon:
        call Overlay
    .update:
        ld   a, [$DDD1]      ; wPaletteDataFlags: Hintergrund
        or   $01
        ld   [$DDD1], a
    .done:
        call $53F3
        ldh  a, [$FFFE]
        and  a
        ret  z
        ld   a, [$DBA5]
        and  a
        ret  z

    SpritePalettes:          ; Sprite-Paletten 6 und 7: die des Dungeons oder die des Gegners in diesem Raum
        ldh  a, [$FFF9]      ; hIsSideScrolling: unverändert
        and  a
        ret  nz
        ldh  a, [$FFF7]
        ld   d, a
        inc  a
        cp   $09
        ret  nc
        ld   hl, $%04X       ; Liste (_fix_room_palettes): Karte, Raum, Adresse der Paletten; $FE = Ende
    .nextRoom:
        ld   a, [hl+]
        cp   $FE
        jr   z, .host
        cp   d
        jr   nz, .skip
        ldh  a, [$FFF6]
        cp   [hl]
        jr   z, .found
    .skip:
        inc  hl
        inc  hl
        inc  hl
        jr   .nextRoom
    .host:
        ld   a, d
        ld   hl, $6810       ; ColorDungeonPalette, Sprite-Paletten
        inc  a
        jr   z, .copy
        ld   a, d
        add  a, a
        ld   e, a
        ld   d, $00
        ld   hl, $%04X       ; DungeonPalettesA
        add  hl, de
        ld   a, [hl+]
        ld   h, [hl]
        ld   l, a
        ld   de, $0040
        add  hl, de
        jr   .copy
    .found:
        inc  hl
        ld   a, [hl+]
        ld   h, [hl]
        ld   l, a
        bit  7, h            ; Bit 15: nur Palette 7, die 6 bleibt die des Dungeons
        jr   z, .copy
        res  7, h
        push hl
        call .host
        pop  hl
        ld   de, $DC88
        call CopyPalette
        jr   .show
    .copy:
        ld   de, $DC80
        call CopyPalette
        call CopyPalette
    .show:
        ld   a, $01          ; wPaletteDataFlags: Hintergrund jetzt anzeigen, die Sprite-Paletten eine Bildpause später
        ld   [$DDD1], a
        ld   [$%04X], a
        ret

    RestoreHost:             ; Palette 0 und 7 des Dungeons
        add  a, a
        ld   e, a
        ld   d, $00
        ld   hl, $%04X       ; DungeonPalettesA
        add  hl, de
        ld   a, [hl+]
        ld   h, [hl]
        ld   l, a
        push hl
        ld   de, $DC10
        call CopyPalette
        pop  hl
        ld   de, $0038
        add  hl, de
        ld   de, $DC48
        jr   CopyPalette

    Overlay:
        ldh  a, [$FFFC]
        cp   $FF
        jr   z, .colorRoom
        ldh  a, [$FFF7]
        cp   $FF
        ret  nz
        ld   a, $04          ; anderer Raum im Farb-Dungeon: Blau
        jr   .seven
    .colorRoom:
        ldh  a, [$FFF7]
        cp   $FF
        jr   z, .noGreen
        ld   hl, $67D0       ; ColorDungeonPalette, Palette 0
        ld   de, $DC10
        call CopyPalette
    .noGreen:
        ldh  a, [$FFCA]
        add  a, $%02X
        ld   l, a
        ld   h, $%02X
        ld   a, [hl]
        and  a
        jr   nz, .seven
        ldh  a, [$FFF7]      ; ohne eigene Palette: Gelb, im Farb-Dungeon selbst bleibt die letzte
        cp   $FF
        ret  z
        ld   a, $01
    .seven:
        add  a, a
        add  a, a
        add  a, a
        add  a, $%02X
        ld   l, a
        ld   h, $%02X
        ld   de, $DC48
    CopyPalette:             ; 8 Bytes hl -> de, in die angezeigte und die Ziel-Palette (WRAM-Bank 2)
        ld   b, $08
    .loop:
        ld   a, [$%04X]      ; wPaletteUnknownE: nur die Ziel-Palette
        and  a
        ld   a, [hl]
        jr   nz, .target
        ld   [de], a
    .target:
        ld   c, a
        ld   a, $02
        ldh  [$FF70], a
        ld   a, c
        ld   [de], a
        xor  a
        ldh  [$FF70], a
        inc  hl
        inc  de
        dec  b
        jr   nz, .loop
        ret

    ReloadHook:              ; Ende des vollständigen Ladens der Paletten im Haus/Dungeon
        call Overlay
        call SpritePalettes
        ldh  a, [$FFF6]
        cp   $AA
        ret
    EffectStart:             ; dunkle Räume: Grundpalette holen. Das Original kennt hier keinen Farb-Dungeon
        ldh  a, [$FFF7]
        cp   $FF
        jr   z, .colorDungeon
        cp   $0A
        ret
    .colorDungeon:
        pop  hl
        ld   hl, $67D0
        jp   $539C
    EffectEnd:
        xor  a
        ldh  [$FF70], a
        jp   Overlay
    """ % (", ".join("$%02X" % b for b in data), PALETTE_DIRTY, PALETTE_DIRTY, PALETTE_DIRTY,
           0x4000 + PALETTE_TABLE + PALETTE_KEEP * 4, bank[0x0136] | bank[0x0137] << 8, PALETTE_LATER,
           bank[0x0136] | bank[0x0137] << 8, base & 0xFF, base >> 8, (base + 22 - 8) & 0xFF, base >> 8, PALETTE_UNKNOWN_E)
    code = bytes.fromhex(ASM(source, base, labels).decode("ascii"))
    assert PALETTE_CODE + len(code) <= 0x4000
    bank[PALETTE_CODE:PALETTE_CODE + len(code)] = code
    labels = {name.upper(): addr for name, addr in labels.items()}
    rom.patch(0x00, 0x32A3, ASM("call $53F3"), ASM("call $%04X" % labels["LOADROOMHOOK"]))
    rom.patch(0x21, 0x0222, "F0F6FEAA", ASM("call $%04X\nnop" % labels["RELOADHOOK"]))
    rom.patch(0x21, 0x1366, "F0F7FE0A", ASM("call $%04X\nnop" % labels["EFFECTSTART"]))
    rom.patch(0x21, 0x13B2, "AFE070C9", ASM("jp $%04X\nnop" % labels["EFFECTEND"]))


def _patch_palette_copy(rom):
    """Kopieren der Paletten in der Bildpause (21:4000): Hintergrund und Sprites zusammen dauern zu lange. Die Sprite-Paletten kämen erst dran,
    wenn das Bild schon gezeichnet wird. Dann gehen je nach Timing Farben verloren, z.B. bei den Minibossen des Farb-Dungeons (bis man das
    Menü öffnet). Darum merkt sich SpritePalettes die Sprites in PALETTE_LATER vor, und sie folgen, sobald sonst nichts ansteht."""
    bank = rom.banks[0x21]
    code = bytes.fromhex(ASM("""
        ld   a, [$DDD1]      ; wPaletteDataFlags
        and  a
        ret  nz
        ld   a, [$%04X]
        and  a
        ret  z
        xor  a
        ld   [$%04X], a
        ld   a, $02          ; Sprite-Paletten
        ld   [$DDD1], a
        ret
    """ % (PALETTE_LATER, PALETTE_LATER)).decode("ascii"))
    assert len(code) == PALETTE_COPY_SIZE
    start = PALETTE_TABLE + 0x2D * 4 - len(code)   # Ende der alten Tabelle, siehe _fix_room_palettes
    bank[start:start + len(code)] = code
    rom.patch(0x21, 0x0000, "FAD1DDA7C8", ASM("call $%04X\nand a\nret z" % (0x4000 + start)))


def _patch_color_status(rom):
    """D0 30A (Farbschalter): Das gelöste Rätsel wird fest im Raum-Status des Farb-Dungeons vermerkt"""
    rom.patch(0x02, 0x208A, "21E0DDF0F65F160019", ASM("call $5B9F"), fill_nop=True)
    # Master Stalfos: Nach dem Sieg vermerkt das Spiel den Raum als erledigt. Für den Farb-Dungeon prüft das Original dabei
    # hMapRoom statt hMapId auf $FF und schreibt in den falschen Raum: Er käme immer wieder, und die nächsten Kämpfe blieben aus.
    rom.patch(0x07, 0x2E7F, "2100D9F0F6FEFF200521E0DD180D5F50F0F7FE1A3005FE0638011419", ASM("""
        ld   hl, $D900
        ldh  a, [$FFF6]     ; hMapRoom
        ld   e, a
        ld   d, b
        ldh  a, [$FFF7]     ; hMapId
        cp   $FF
        jr   nz, notColor
        ld   hl, $DDE0
        jr   done
    notColor:
        cp   $1A
        jr   nc, done
        cp   $06
        jr   c, done
        inc  d
    done:
        add  hl, de
    """))


def _fix_lava_color(rom):
    """Lava ($06) gibt es im Original nur in D8, in den anderen Dungeons ist sie mit der Boden-Palette eingetragen.
    Palette 2 (rot/gelb) ist in allen Dungeons gleich. Umgekehrt Wasser ($0E, $1B) in D8 und D3 (dort sonst grün): Palette 7 (blau)."""
    attributes = rom.banks[0x23]
    for map_nr in DUNGEON_MAPS:
        addr = _attributes_addr(rom, map_nr)
        attributes[addr + 0x06 * 4:addr + 0x06 * 4 + 4] = b"\x02" * 4
        if map_nr in (2, 7):
            for obj in (0x0E, 0x1B):
                attributes[addr + obj * 4:addr + obj * 4 + 4] = b"\x07" * 4


def _lobby_arrival(room):
    from doorshuffle.full import ENTRANCE_ARRIVAL, COLOR_ARRIVAL
    return COLOR_ARRIVAL if room == 0x312 else ENTRANCE_ARRIVAL


def _swap_lobbies(rom, lobbies):
    """Eingangsräume getauscht (vor _move, alle Räume liegen noch an ihrem Original-Platz): Der Ausgang nach draußen gehört zum
    Dungeon, nicht zum Raum. Ebenso das Miniboss-Portal, das hat im Farb-Dungeon keine Ziele."""
    from doorshuffle.full import ENTRANCE_ROOM
    exits = {}
    for d, room in ENTRANCE_ROOM.items():
        table, index = _rooms_raw(rom, room)
        offsets = list(_warp_offsets(table[index]))
        assert len(offsets) == 1, f"Eingangsraum {room:03X}: {len(offsets)} Warps"
        exits[d] = bytes(table[index][offsets[0]:offsets[0] + 5])
    for d, room in lobbies.items():
        table, index = _rooms_raw(rom, room)
        raw = bytearray(table[index])
        offset = next(_warp_offsets(raw))
        raw[offset:offset + 5] = exits[d]
        table[index] = raw
        # Portal ($61) in der Raummitte
        entities = [e for e in _entity_list(rom, room) if e[1] != 0x61]
        if d != 0:
            entities.append((0x34, 0x61))
        rom.entities[room] = b"".join(bytes(e) for e in entities) + b"\xFF"
        # Spielstand (14:4DF1, 14:4E3C): Ankunftsstelle nach Save & Quit
        rom.banks[0x14][0x0E3C + 4 if d == 0 else 0x0DF1 + (d - 1) * 5 + 4] = _lobby_arrival(room)[1]
    # Oberwelt nach Ereignissen (z.B. D4 nach dem Wasserfall): eigene Raumdaten, von _move nicht erfasst
    for name in ("Alt0E", "Alt2B", "Alt8C", "Alt06", "Alt1B", "Alt79"):
        _alt_arrival(rom, name, lobbies)


def _entity_list(rom, room):
    raw = rom.entities[room]
    return [(raw[n], raw[n + 1]) for n in range(0, len(raw) - 1, 2) if raw[n] != 0xFF]


def _alt_arrival(rom, name, lobbies):
    from doorshuffle.full import ENTRANCE_ROOM
    from roomEditor import RoomEditor
    entrance_of = {room: d for d, room in ENTRANCE_ROOM.items()}
    re = RoomEditor(rom, name)
    changed = False
    for warp in re.getWarps():
        if warp.warp_type != 0 and warp.room in entrance_of:
            arrival = _lobby_arrival(lobbies[entrance_of[warp.room]])
            changed |= (warp.target_x, warp.target_y) != arrival
            warp.target_x, warp.target_y = arrival
    if changed:
        re.store(rom)


def apply_plan(rom, plan):
    """Door Shuffle "Full": Räume auf ihre Plätze legen, Raster, Warps und Portale schreiben (doorshuffle/full.py)."""
    from doorshuffle.full import ENTRANCE_ROOM, D7_OUTER
    from patches.doorShuffle import MINIBOSS_PORTAL_ROOM
    host = plan.host_of_room()
    entrance_of = {room: d for d, room in ENTRANCE_ROOM.items()}
    lobbies = dict(plan.lobbies)        # Dungeon -> Raum, der dort Eingangsraum ist
    lobbies[7] = ENTRANCE_ROOM[7]
    _swap_lobbies(rom, lobbies)
    moves = {room: slot for room, slot in plan.slots.items() if room != slot}
    grids = plan.grids()

    # Warps: Ziel ist der neue Platz auf der Karte des Gastdungeons
    def target(source, room):
        d = host.get(source)
        # Eingangsräume liegen immer auf dem Platz des Originals. Von draußen (auch aus dem Ausgang eines anderen Eingangsraums, wenn
        # Eingänge gemischt sind) geht es in den Dungeon, zu dem der Eingang gehört; von drinnen zum eigenen Eingang.
        if room in entrance_of and (d is None or source in entrance_of):
            e = entrance_of[room]
            return room, map_of(e), _lobby_arrival(lobbies[e])
        # 174: dorthin statt zum Eingang schickt der Miniboss Blaino in D4 (patches/enemies.py)
        if d is not None and (room in entrance_of or room == 0x174 and host.get(room) != d):
            return ENTRANCE_ROOM[d], map_of(d), _lobby_arrival(lobbies[d])   # zum Eingang des Dungeons, in dem der Raum jetzt liegt
        if room in host:
            # Boss-Shuffle: Angler Fish (1EF/1FF) und Evil Eagle (2E8/2F8) kämpfen in ihrer eigenen Seitenansicht. Aus dem
            # Bossraum eines anderen Dungeons führt dann ein Warp auf die Karte von D4/D7 und von dort wieder zurück.
            boss = source in BOSS_SIDEVIEW or room in BOSS_SIDEVIEW
            assert d is None or host[room] == d or boss, f"Warp in Raum {source:03X} führt nach {room:03X}, der liegt nicht in D{d}"
            return plan.slots[room], map_of(host[room]), None
        return None
    _move(rom, moves, target)

    # Raster (Bank $14, 0 = leer) und Minimap
    from doorshuffle import layout
    chests = {c[2] for data in layout.DATA.values() for u in data.UNITS.values() for c in u["checks"] if c[1] == "chest"}
    sideview = {room for _, _, cells in plan.sv_pos for room in cells.values()}
    empty_ff = 0xFF in rom.banks[0x14][grid_addr(COLOR_MAP):grid_addr(COLOR_MAP) + 64]
    for d, grid in grids.items():
        for index in range(64):
            if d == 7 and index % 8 >= 4 and (index % 8, index // 8) not in D7_OUTER:
                continue   # Mitte von 3F, 4F und Bossweg: Raster bleibt, wie es ist (auch das zweite nach dem Einsturz)
            room = grid.get(index)
            for base in grid_addrs(map_of(d)):
                # Farb-Dungeon: leere Felder sind beim Boss-Shuffle $FF, weil dort 0 der Bossraum ist
                rom.banks[0x14][base + index] = plan.slots[room] & 0xFF if room else 0xFF if empty_ff and d == 0 else 0
            for base in minimap_addrs(map_of(d)):
                cell = base + index
                if rom.banks[0x02][cell] != 0xEE:   # Boss-Symbol bleibt
                    rom.banks[0x02][cell] = 0x7D if room is None or room in sideview else 0xED if room in chests else 0xEF
    # Miniboss-Portale (19:4201, je Karte zwei Räume: Eingang <-> Portal-Raum)
    for d in plan.hosts:
        if d not in MINIBOSS_PORTAL_ROOM:
            continue   # Farb-Dungeon: kein Portal
        portals = [r for r in MINIBOSS_PORTAL_ROOM.values() if host.get(r) == d]
        own = MINIBOSS_PORTAL_ROOM[d]
        room = own if own in portals else portals[0] if portals else lobbies[d]
        rom.banks[0x19][0x0201 + (d - 1) * 2] = ENTRANCE_ROOM[d] & 0xFF
        rom.banks[0x19][0x0202 + (d - 1) * 2] = plan.slots[room] & 0xFF
    # Ankunft oberhalb der Insel im Raum mit Cue Ball (patches/enemies.py): Vergleich mit dem neuen Platz des Raums
    import patches.enemies
    cue = patches.enemies.CUE_BALL_ROOM
    if rom.banks[0x19][0x0342] == 0xFE:
        rom.banks[0x19][0x0343] = plan.slots.get(cue, cue) & 0xFF
    elif rom.banks[0x19][0x0342] == 0xCD:   # mit Kartenprüfung (patches/enemies._cueBallArrival): Platz und Karte
        code = patches.enemies.CUE_BALL_CODE
        assert rom.banks[0x19][code] == 0xFE and rom.banks[0x19][code + 6] == 0xFE, "Cue-Ball-Ankunft: unerwarteter Code"
        rom.banks[0x19][code + 1] = plan.slots.get(cue, cue) & 0xFF
        rom.banks[0x19][code + 7] = map_of(host[cue]) if cue in host else rom.banks[0x19][code + 7]

    set_identity(rom, moves)
    _fix_lava_color(rom)
    _fix_room_palettes(rom)
    _patch_ball(rom, plan)


# Gegner mit eigenen Sprite-Farben (Nummer der Palette in der Tabelle 21:51F6). Im Original lädt sie das Spiel in einem
# Raum davor: Rolling Bones, Genie, Slime Eel, Säulen in D7
SPRITE_PALETTES = {0x81: 0x0A, 0x5C: 0x10, 0x5D: 0x0E, 0xA7: 0x13}
# Boss und Minibosse des Farb-Dungeons: Im Original gehört die Farbe zum Raum (36:6D27) statt zum Gegner. Sind sie gemischt, waren
# sie woanders falsch (Avalaunch, der Stein-Hinox, lila statt oliv) und wer in ihren Räumen steht, bekam ihre Farbe.
# Gegner -> (Adresse in Bank $36, Länge: 8 = nur Palette 7, 16 = Palette 6 und 7)
PALETTE_COPY_SIZE = 20   # Code am Ende der Tabelle (_patch_palette_copy)
COLOR_SPRITE_PALETTES = {0xF4: (0x2CE1, 8), 0xF8: (0x2CE9, 8), 0xF9: (0x2D01, 16)}


def _fix_room_palettes(rom):
    """Im Original haben D1, D3, D4, D5 und D7 mehrere Farbbereiche: Eine Tabelle (21:523A: Karte, Raum, Richtung,
    Palette) schaltet beim Betreten bestimmter Räume um, dunkle Räume und Treppen laden dagegen immer die Grundpalette
    (DungeonPalettesA). Sind die Räume gemischt, wechseln die Farben dadurch an beliebigen Stellen und bleiben falsch.
    Daher gilt jetzt überall die Grundpalette des Dungeons. Die Sprite-Farben besonderer Gegner gelten genau in deren
    Raum (SpritePalettes in _patch_color_palettes)."""
    from roomEditor import RoomEditor
    bank = rom.banks[0x21]
    size = 0x2D * 4 - PALETTE_COPY_SIZE
    entries = [bytes(bank[PALETTE_TABLE + n:PALETTE_TABLE + n + 4]) for n in range(0, 0x2D * 4, 4)]
    # bleiben: Seitenansichten (D4 vor dem Boss, D7 Turm) und der Südliche Schrein
    keep = [e for e in entries if 8 <= e[0] < 0xFE or (e[0], e[1]) in ((3, 0xEF), (6, 0xF8))]
    assert len(keep) == PALETTE_KEEP, "Paletten-Tabelle 21:523A unerwartet"
    data = b"".join(keep)
    own = []   # (Stelle in data, Farben) für COLOR_SPRITE_PALETTES
    for slot, (host, _) in sorted(grid_positions(rom).items()):
        for entity in RoomEditor(rom, slot).entities:
            if entity[2] in SPRITE_PALETTES:
                pointer = 0x11F6 + SPRITE_PALETTES[entity[2]] * 2
                address = (bank[pointer] | bank[pointer + 1] << 8) + 0x40
                data += bytes([host, slot & 0xFF, address & 0xFF, address >> 8])
                break
            if entity[2] in COLOR_SPRITE_PALETTES:
                start, length = COLOR_SPRITE_PALETTES[entity[2]]
                own.append((len(data) + 2, bytes(rom.banks[0x36][start:start + length])))
                data += bytes([host, slot & 0xFF, 0, 0])
                break
    data += b"\xFE"
    data = bytearray(data)
    place = {}   # die Farben stehen hinter der Liste, jede nur einmal
    for at, colors in own:
        if colors not in place:
            place[colors] = 0x4000 + PALETTE_TABLE + len(data)
            data += colors
        address = place[colors] | (0x8000 if len(colors) == 8 else 0)
        data[at:at + 2] = bytes([address & 0xFF, address >> 8])
    assert len(data) <= size, "zu viele Räume mit eigenen Sprite-Farben"
    bank[PALETTE_TABLE:PALETTE_TABLE + size] = data.ljust(size, b"\xFE")
    rom.patch(0x21, 0x118B, "062D", "06%02X" % PALETTE_KEEP)
    _patch_palette_copy(rom)


def _patch_ball(rom, plan):
    """D7, Eisenkugel: Kacheln der Kugel in jedem Raum mitladen, der jetzt in D7 liegt (patches/doorShuffle.py)"""
    from patches.doorShuffle import ball_sprites
    for room, d in plan.host_of_room().items():
        if d == 7 and room not in (0x22C, 0x2E8, 0x2F8):   # Instrument und Evil Eagle: dorthin kommt sie nicht
            ball_sprites(rom, [plan.slots[room]])


def set_identity(rom, moves):
    home = {room: map_nr for room, (map_nr, _) in _original_positions().items()}
    rooms = bytearray(list(range(0x100)) * 2)
    rooms += bytes(range(0x20))
    maps = bytearray([0xFE] * 0x200 + [0xFF] * 0x20)   # $FE = kein Dungeon-Raum
    for room, map_nr in home.items():
        slot = moves.get(room, room)
        rooms[slot - 0x100] = room & 0xFF
        maps[slot - 0x100] = map_nr
    rom.room_overflow.identity = (rooms, maps)
    _patch_checks(rom, moves)
    _color_tilesets(rom, moves)
    _patch_color_tilesets(rom)
    _patch_color_attributes(rom, moves)
    _patch_color_palettes(rom)
    _patch_color_status(rom)


def _original_positions():
    """Raum -> (Karte, Rasterindex) im Original, aus den Door-Shuffle-Daten"""
    from doorshuffle import layout, full
    result = {}
    for nr, data in layout.DATA.items():
        for u in data.UNITS.values():
            for (x, y), room in u["cells"].items():
                result[room] = (map_of(nr), (u["pos"][0] + x) + (u["pos"][1] + y) * 8)
    for d, groups in full.SIDEVIEW.items():
        for cells, _ in groups:
            px, py = full._SV_POS[min(cells.values())]
            for (x, y), room in cells.items():
                result[room] = (d - 1, (px + x) + (py + y) * 8)
    return result


def fixed_rooms():
    """Raum -> Grund, warum er (noch) an seinem Platz bleiben muss"""
    if not _fixed_cache:
        from doorshuffle import layout
        from patches.enemies import MINIBOSS_ROOMS
        for reason, rooms in SPECIAL_ROOMS.items():
            for room in rooms:
                _fixed_cache[room] = reason
        for nr, data in layout.DATA.items():
            for uname, u in data.UNITS.items():
                if "fixed" in u or uname == data.ENTRANCE[0] or (nr == 0 and uname == "304"):
                    for room in u["cells"].values():
                        _fixed_cache[room] = f"D{nr} Eingang/Bossweg"
        for key, room in MINIBOSS_ROOMS.items():
            if isinstance(key, int):
                _fixed_cache[room] = f"D{key + 1} Miniboss (Portal)"
    return _fixed_cache


def _rooms_raw(rom, room):
    if room < 0x080:
        return rom.rooms_overworld_top, room
    if room < 0x100:
        return rom.rooms_overworld_bottom, room - 0x80
    if room < 0x200:
        return rom.rooms_indoor_a, room - 0x100
    if room < 0x300:
        return rom.rooms_indoor_b, room - 0x200
    return rom.rooms_color_dungeon, room - 0x300


def _group_of_map(map_nr):
    if map_nr == 0xFF:
        return 0x300
    return 0x200 if 0x06 <= map_nr < 0x1A else 0x100


def _warp_offsets(raw):
    """Stellen aller Warps in den Rohdaten eines Raums"""
    idx = 2
    while raw[idx] != 0xFE:
        kind = raw[idx] & 0xF0
        if kind == 0xE0:
            yield idx
            idx += 5
        elif kind in (0x80, 0xC0):
            idx += 3
        else:
            idx += 2


def grid_positions(rom):
    """Platz -> (Karte, Rasterindex) für D1-D8 und den Farb-Dungeon"""
    result = {}
    bank = rom.banks[0x14]
    for map_nr in DUNGEON_MAPS:
        for index in range(64):
            low = bank[grid_addr(map_nr) + index]
            if map_nr == COLOR_MAP and low == 0xFF:   # leeres Feld, wenn die Bosse gemischt sind (patches/enemies.py)
                continue
            if low or (map_nr == COLOR_MAP and index == 25):   # Platz 300 hat die Nummer 0
                result.setdefault(_group_of_map(map_nr) | low, (map_nr, index))
    return result


def check_move(rom, moves):
    """Prüft einen Umzugsplan (Raum -> Platz). Wirft einen Fehler, wenn er so nicht sicher geht."""
    assert set(moves) == set(moves.values()), "Umzug ist kein reiner Tausch (jeder Platz genau einmal)"
    pos = grid_positions(rom)
    fixed = fixed_rooms()
    for room, slot in moves.items():
        if room == slot:
            continue
        assert room not in fixed, f"Raum {room:03X} bleibt fest: {fixed[room]}"
        assert room in pos, f"Raum {room:03X} liegt in keinem Dungeon-Raster"


def swap(*pairs):
    """Umzugsplan aus Paaren: swap((0x24C, 0x120)) tauscht D8 24C mit D2 120"""
    moves = {}
    for a, b in pairs:
        assert a not in moves and b not in moves, "Raum kommt in mehreren Paaren vor"
        moves[a], moves[b] = b, a
    return moves


def move_rooms(rom, moves):
    """Einzelner Tausch ohne Door Shuffle. moves: Raum -> neuer Platz (siehe swap)."""
    moves = {room: slot for room, slot in moves.items() if room != slot}
    if not moves:
        return
    check_move(rom, moves)
    # Räume ohne eigenen Kachelsatz ($FF = vom Nachbarraum behalten) bekommen ihren fest eingetragen. Das gilt auch
    # für die Räume, die bleiben: ihr Nachbar ist nach dem Tausch vielleicht ein anderer.
    import patches.dungeonGfx
    patches.dungeonGfx.fix_inherited_tilesets(rom)

    pos = grid_positions(rom)
    _move(rom, moves, lambda source, room: (moves[room], pos[moves[room]][0], None) if room in moves else None)

    # Minimap: Truhen-Symbol wandert mit
    bank = rom.banks[0x02]
    cell = {room: minimap_addr(pos[room][0]) + pos[room][1] for room in moves}
    old = {room: bank[addr] for room, addr in cell.items()}
    for room, slot in moves.items():
        bank[cell[slot]] = old[room]


def _move(rom, moves, target):
    """Tabellen umsortieren. target(Quellraum, Zielraum) -> (Platz, Karte, neue Ankunft oder None) oder None"""
    assert set(moves) == set(moves.values())
    has_bank3e = rom.banks[0x3E][0] != 0x00

    # 1) Warps auf umgezogene Räume nachführen (aus allen Räumen, auch von der Oberwelt)
    for source in range(0x316):
        if source == 0x2FF:
            continue
        table, index = _rooms_raw(rom, source)
        raw = bytearray(table[index])
        changed = False
        for o in _warp_offsets(raw):
            if raw[o] & 0x0F == 0:
                continue   # führt zur Oberwelt
            new = target(source, _group_of_map(raw[o + 1]) | raw[o + 2])
            if new is not None:
                slot, map_nr, arrival = new
                data = bytes([map_nr, slot & 0xFF]) + (bytes(arrival) if arrival else raw[o + 3:o + 5])
                if raw[o + 1:o + 5] != data:
                    raw[o + 1:o + 5] = data
                    changed = True
        if changed:
            table[index] = raw

    # 2) Objekte, Gegner, Sprite-Kachelsätze
    objects = {room: _rooms_raw(rom, room) for room in moves}
    objects = {room: table[index] for room, (table, index) in objects.items()}
    entities = {room: rom.entities[room] for room in moves}
    sprites = {room: rom.room_sprite_data_indoor[room - 0x100] for room in moves}
    for room, slot in moves.items():
        table, index = _rooms_raw(rom, slot)
        table[index] = objects[room]
        rom.entities[slot] = entities[room]
        rom.room_sprite_data_indoor[slot - 0x100] = sprites[room]

    # 3) Tabellen mit einem Byte je Raum
    for bank_nr, addr in BYTE_TABLES.values():
        if bank_nr == 0x3E and not has_bank3e:
            continue
        bank = rom.banks[bank_nr]
        old = {room: bank[addr + room - 0x100] for room in moves}
        for room, slot in moves.items():
            bank[addr + slot - 0x100] = old[room]

    if has_bank3e:
        _update_bank3e(rom, moves)


def _update_bank3e(rom, moves):
    bank = rom.banks[0x3E]
    # Albtraum-Minibosse: Liste aus (Raum hoch, Raum niedrig, Gegner)
    for n in range(bank[0x3E33]):
        addr = 0x3E34 + n * 3
        slot = moves.get(bank[addr] << 8 | bank[addr + 1])
        if slot is not None:
            bank[addr], bank[addr + 1] = slot >> 8, slot & 0xFF
    # Truhen-Zähler (dungeonchecks.asm): je Dungeon Anzahl, dann (Raum niedrig, Merker | Gruppe)
    addr = bank.find(b"DCHK")
    if addr >= 0:
        addr += 4
        for _ in range(9):
            count = bank[addr]
            addr += 1
            for _ in range(count):
                group = bank[addr + 1] & 0x03
                slot = moves.get(0x100 * (group + 1) | bank[addr])
                if slot is not None:
                    bank[addr] = slot & 0xFF
                    bank[addr + 1] = bank[addr + 1] & 0xFC | (slot >> 8) - 1
                addr += 2
    # Einrichtungs-Kacheln des Heimat-Dungeons (dungeongfx.asm): Heimat je Platz
    import patches.dungeonGfx as gfx
    if gfx.enabled(rom):
        old = {room: gfx.get_home(rom, room) for room in moves}
        for room, slot in moves.items():
            gfx.set_home(rom, slot, old[room])
