"""Overworld Shuffle: schreibt die Übergangstabelle (Aufbau siehe patches/bank3e.asm/overworldshuffle.asm)"""
from assembler import ASM
from overworldshuffle.data import CONNECTIONS, OPEN, SEALED
from overworldshuffle.grid import together, usable

TABLE_BANK = 0x37
TABLE_BANK_DOORS = 0x40   # zusammen mit Door Shuffle: Der braucht Bank $37 selbst, dafür wird die ROM auf 2 MB vergrößert (rom.expand)
TABLE_START = 0x2000   # $6000
TABLE_SIZE = 0x1C00
GRID_ROOMS = 0x3C00    # $7C00: Feld der Karte -> Raum, $7D00: Raum -> Feld, $7E00: 1 = Grid
DIRECTION = {"R": 0, "L": 1, "O": 2, "U": 3}
OPPOSITE = {"R": "L", "U": "O"}


def table_bank(world_setup):
    return TABLE_BANK_DOORS if world_setup.overworld_layout is not None and world_setup.door_layouts else TABLE_BANK


def is_expanded(rom):
    """Fertige ROM mit Door Shuffle und Overworld Shuffle zusammen"""
    return len(rom.banks) > TABLE_BANK_DOORS


def build_table(layout):
    """Raum -> Liste der Einträge [Richtung, Ende, None, "gesperrt" oder (Zielraum, Mitte der ersten Kachel hier, dort, Breite dort)]"""
    sealed = set(SEALED)

    def kept(*run):
        return "gesperrt" if run in sealed else None

    runs = {}   # (Raum, Seite) -> [(erste Kachel, Anzahl, Ziel)]
    linked_a, linked_b = {i for i, _ in layout.links}, {j for _, j in layout.links}
    for i, connection in enumerate(CONNECTIONS):
        a, side, first, count, b = connection[:5]
        if layout.grid and not layout.keeps(connection):   # Grid: was kein Gegenstück hat, ist gesperrt
            if i not in linked_a:
                runs.setdefault((a, side), []).append((first, count, "gesperrt"))
            if i not in linked_b:
                runs.setdefault((b, OPPOSITE[side]), []).append((first, count, "gesperrt"))
        elif layout.keeps(connection):
            runs.setdefault((a, side), []).append((first, count, kept(a, side, first, count)))
            runs.setdefault((b, OPPOSITE[side]), []).append((first, count, kept(b, OPPOSITE[side], first, count)))
    for room, side, first, count in OPEN:
        step = {"R": 1, "L": -1, "O": -16, "U": 16}[side]
        inside = 0 <= room + step < 256 and together(room, room + step)
        runs.setdefault((room, side), []).append((first, count, "gesperrt" if layout.grid and not inside else kept(room, side, first, count)))
    changed = {(room, side) for room, side, _, _ in SEALED}
    if layout.grid:
        changed |= set(runs)
    for i, j in layout.links:
        a, side, first_a, count_a, _, _, land_a, _, _, _, _ = CONNECTIONS[i]
        _, _, first_b, count_b, b, _, _, land_b, _, _, _ = CONNECTIONS[j]
        base = 16 if side == "R" else 8    # Mitte der Kachel 0 in Links Koordinaten (Y liegt 8 Pixel tiefer)
        for room, s, first, count, src, dst_room, dst in (
                (a, side, first_a, count_a, land_a, b, land_b), (b, OPPOSITE[side], first_b, count_b, land_b, a, land_a)):
            target = (dst_room, src[0] * 16 + base, dst[0] * 16 + base, dst[1])
            runs.setdefault((room, s), []).append((first, count, target))
            changed.add((room, s))
    table = {}
    for room, side in sorted(changed, key=lambda e: (e[0], DIRECTION[e[1]])):
        lst = sorted(runs[room, side], key=lambda e: e[0])
        for n, (first, count, target) in enumerate(lst):
            end = 0xFF
            if n + 1 < len(lst):   # bis zur Mitte zwischen zwei Durchgängen
                end = (first + count + lst[n + 1][0]) * 8 + (8 if side in "LR" else 0)
            entries = table.setdefault(room, [])
            if entries and entries[-1][0] == DIRECTION[side] and entries[-1][2] == target and not isinstance(target, tuple):
                entries[-1][1] = end
            else:
                entries.append([DIRECTION[side], end, target])
    return table


def apply(rom, layout, bank_nr=TABLE_BANK):
    if bank_nr == TABLE_BANK_DOORS:
        rom.expand()
    pointers = bytearray(0x200)
    data = bytearray()
    for room, entries in sorted(build_table(layout).items()):
        address = 0x4000 + TABLE_START + len(pointers) + len(data)
        pointers[room * 2:room * 2 + 2] = bytes([address & 0xFF, address >> 8])
        for n, (direction, end, target) in enumerate(entries):
            flags = direction | (0x80 if n == len(entries) - 1 else 0)
            if target is None or target == "gesperrt":
                data += bytes([flags | 0x40, end, 1 if target else 0, 0, 0])
            else:
                dst, here, there, width = target
                data += bytes([flags | (width - 1) << 2, end, dst, here, there])
    bank = rom.banks[bank_nr]
    table = pointers + data
    assert len(table) <= TABLE_SIZE, "Overworld shuffle: table too big (%d bytes)" % len(table)
    assert not any(bank[TABLE_START:TABLE_START + TABLE_SIZE]), "Bank $%02X ab $6000 ist nicht mehr frei" % bank_nr
    bank[TABLE_START:TABLE_START + len(table)] = table

    # RoomTransitionPrepareHandler: "ld hl, OverworldRoomIncrement / add hl, bc / ld a, [hl] / ld hl, hMapRoom", danach "add [hl] / ld [hl], a"
    rom.patch(0x02, 0x3A84, "21777B097E21F6FF", ASM("ld a, $25\nrst 8\nld hl, $FFF6\nxor a\nnop"))

    # Gesperrte Ränder (nur mit dem Hahn erreichbar): Raumwechsel gar nicht erst beginnen, 02:6DCC "ldh a, [hMapRoom] / cp $E8"
    rom.patch(0x02, 0x2DCC, "F0F6FEE8", ASM("call $7CE0\nnop"))
    rom.patch(0x02, 0x3CE0, "00" * 0x20, ASM("""
        push bc
        push de
        ld   c, e           ; Richtung (de geht im Sprung verloren)
        ld   a, $26
        rst  8
        pop  de
        pop  bc
        ld   a, [$DD93]
        and  a
        jr   nz, blocked
        ldh  a, [$FFF6]
        cp   $E8
        ret
    blocked:
        pop  hl
        jp   $6E0C          ; clearIncrementAndReturn
    """), fill_nop=True)

    # Farben: Für 14 Bildschirme (je nach Richtung) lädt das Original nur einen Teil der Farben, für 6 am Waldrand blendet es um. Beides rechnet
    # mit dem Original-Nachbarn, sonst bleiben Farben des vorigen Bildschirms stehen. Daher auf der Oberwelt immer alle Farben laden.
    rom.patch(0x21, 0x11D6, "060E21EE52", ASM("ret"), fill_nop=True)   # OverworldSpritePaletteIndexData
    rom.patch(0x21, 0x131E, "0606214353", ASM("ret"), fill_nop=True)   # OverworldBGPaletteTransitionData

    # Kante in der untersten Reihe: nicht hinunterspringen, wenn der Rand dort gesperrt ist (Grid), 02:71B5 "call func_002_6EA9"
    # Platz: ab $7D00 liegt Keyhole sanity (locations/keyhole.py), ab $7D80 die Nightmare-Tür (doorshuffle/bossdoor.py)
    rom.patch(0x02, 0x31B5, "CDA96E", ASM("call $7D10"))
    rom.patch(0x02, 0x3D10, "00" * 0x28, ASM("""
        ld   a, [$DBA5]     ; wIsIndoor
        and  a
        jr   nz, jump
        ldh  a, [$FF99]     ; hLinkPositionY
        cp   $68
        jr   c, jump
        push bc
        push de
        push hl
        ld   c, $03
        ld   a, $26
        rst  8
        pop  hl
        pop  de
        pop  bc
        ld   a, [$DD93]
        and  a
        jr   z, jump
        pop  hl
        jp   $7277          ; ApplyCollisionWithSolid
    jump:
        jp   $6EA9
    """, 0x7D10), fill_nop=True)

    if layout.grid:
        place = bytearray(0x100)
        for field, room in enumerate(layout.grid):
            place[room] = field
        assert not any(bank[GRID_ROOMS:GRID_ROOMS + 0x201]), "Bank $%02X ab $7C00 ist nicht mehr frei" % bank_nr
        bank[GRID_ROOMS:GRID_ROOMS + 0x201] = bytes(layout.grid) + place + b"\x01"

    import patches.dungeonGfx
    patches.dungeonGfx.fix_spritesheets(rom)   # mehr als zwei neue Sprite-Kachelsätze je Raumwechsel


def apply_map(rom, layout):
    """Grid: Die Weltkarte zeigt die neue Anordnung. Der Cursor ($DBB4) und Links Feld ($DB54) bleiben Raumnummern (Ortsnamen, besuchte Bilder,
    Teleporter), nur beim Zeichnen und Bewegen wird umgerechnet. Nach addWarpImprovements aufrufen (setzt Kartensymbole)."""
    bank = rom.banks[0x20]
    for base in (0x168B, 0x178B):   # InnerWorldMapTilemap, InnerWorldMapAttrmap
        original = bytes(bank[base:base + 0x100])
        bank[base:base + 0x100] = bytes(original[room] for room in layout.grid)
    # LoadWorldMapBGMap: besucht? "ld hl, wOverworldRoomStatus / add hl, bc / ld a, [hl]"
    rom.patch(0x20, 0x18C0, "2100D8097E", ASM("call $7EE0"), fill_nop=True)
    rom.patch(0x20, 0x3EE0, "00" * 0x20, ASM("""
        push de
        ld   a, [$DBAF]     ; beim Laden der Karte steht hier eine andere Bank, rst 8 muss aber hierher zurück
        push af
        ld   a, $20
        ld   [$DBAF], a
        ld   a, $27         ; bc = Feld, b = 0
        rst  8
        pop  af
        ld   [$DBAF], a
        pop  de
        ld   h, $D8
        ld   a, [$DD94]
        ld   l, a
        ld   a, [hl]
        ret
    """), fill_nop=True)

    code = ASM("""
        ld   a, [$DB54]     ; 7F80: Links Feld
        jr   field
        ld   a, [$C1B4]     ; 7F85: Feld des Ortssymbols
        jr   field
        ld   a, [$DBB4]     ; 7F8A: Feld des Cursors
    field:
        push bc
        ld   b, $01
    lookup:
        push de
        push hl
        ld   c, a
        ld   a, $27
        rst  8
        pop  hl
        pop  de
        pop  bc
        ld   a, [$DD94]
        ret
        push bc             ; 7F9D: Feld a -> Cursor auf diesen Raum
        ld   b, $00
        call lookup2
        pop  bc
        ld   [$DBB4], a
        ret
    lookup2:
        push bc
        jr   lookup
    """, 0x7F80)
    rom.patch(0x01, 0x3F80, "00" * (len(code) // 2), code)
    for address in (0x18AB, 0x18B4):
        rom.patch(0x01, address, "FA54DB", ASM("call $7F80"))
    for address in (0x17A8, 0x1AAA, 0x1B42, 0x1B4B):
        rom.patch(0x01, address, "FAB4DB", ASM("call $7F8A"))
    rom.patch(0x01, 0x1C93, "FAB4C1", ASM("call $7F85"))
    rom.patch(0x01, 0x1ACC, "EAB4DB", ASM("call $7F9D"))


def read_layout(rom):
    """Anordnung aus der ROM zurücklesen (Spoiler-Log, --test), None = Oberwelt nicht gemischt"""
    from overworldshuffle import OverworldLayout
    if bytes(rom.banks[0x02][0x3A84:0x3A87]) != b"\x3E\x25\xCF":
        return None
    bank = rom.banks[TABLE_BANK_DOORS if is_expanded(rom) else TABLE_BANK]
    grid = list(bank[GRID_ROOMS:GRID_ROOMS + 0x100]) if bank[GRID_ROOMS + 0x200] == 1 else None
    mixed = [bool(usable(c) if grid else c[10]) for c in CONNECTIONS]
    arrivals = {(c[4], OPPOSITE[c[1]], c[7][0]): j for j, c in enumerate(CONNECTIONS) if mixed[j]}
    links = []
    for i, c in enumerate(CONNECTIONS):
        if not mixed[i]:
            continue
        base = 16 if c[1] == "R" else 8
        position = c[6][0] * 16 + base
        address = (bank[TABLE_START + c[0] * 2] | bank[TABLE_START + c[0] * 2 + 1] << 8) - 0x4000
        while bank[address] & 3 != DIRECTION[c[1]] or position >= bank[address + 1]:
            assert not bank[address] & 0x80, "Overworld shuffle: entry not found"
            address += 5
        if bank[address] & 0x40:   # gesperrt
            continue
        links.append((i, arrivals[bank[address + 2], OPPOSITE[c[1]], (bank[address + 4] - base) // 16]))
    return OverworldLayout(links, grid)
