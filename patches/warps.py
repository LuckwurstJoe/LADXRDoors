"""Bessere Teleporter (aus der Archipelago-Version von LADXR, patches/core.py: addWarpImprovements).

"improved": Fällt man in einen Teleporter, öffnet sich die Weltkarte. Mit dem Cursor wählt man einen der Teleporter aus,
die man schon gesehen hat (auf der Karte mit einem Wirbel markiert), und B teleportiert dorthin.
"improvedadditional": dazu zwei neue Teleporter, im Teich bei Tracy/Mamu (Raum $45) und neben der Hütte auf dem Berg
bei D7 (Raum $0F).

Unterschied zu Archipelago: Die Karte zeigt keinen eigenen Text "Warp" (Text $2B ist hier schon "You lost a heart!",
patches/health.py), sondern den normalen Ortsnamen.
"""
from assembler import ASM
from roomEditor import RoomEditor
import utils


def addWarpImprovements(rom, extra_warps):
    # Wirbel-Symbol für die Weltkarte, ersetzt eine nie benutzte Kachel der Mini-Karte
    tile = utils.createTileData(
"""11111111
10000000
10200320
10323200
10033300
10023230
10230020
10000000""", key="0231")
    MINIMAP_BASE = 0x3800
    rom.banks[0x2C][MINIMAP_BASE + len(tile) * 0x65:MINIMAP_BASE + len(tile) * 0x66] = tile

    # Kartenfelder mit Teleporter (ENTITY_WARP $61) finden
    rom.patch(0x02, 0x3CA1, "00" * 0x2B, ASM("""
        ld   e, $0F
        ld   d, $00
    warp_search_loop:
        ld   hl, $C3A0
        add  hl, de
        ld   a, [hl]
        cp   $61 ; ENTITY_WARP
        jr   nz, search_continue
        ld   hl, $C280
        add  hl, de
        ld   a, [hl]
        and  a
        jr   z, search_continue
    found:
        jp   $511B
    search_continue:
        dec  e
        ld   a, e
        cp   $FF
        jr   nz, warp_search_loop
    not_found:
        jp   $512B
    """, 0x7CA1), fill_nop=True)
    rom.patch(0x02, 0x1109, "F0F6FE01", ASM("jp $7CA1\nnop"))

    # Im Teleporter-Loch: statt zu warpen die Karte öffnen
    rom.patch(0x19, 0x1DB9, None, ASM("""
        ld a, 7       ; GAMEPLAY_MAP
        ld [$DB95], a
        ld a, 0
        ld [$DB96], a
        ld a, 1       ; Merker: Karte im Teleporter-Modus
        ld [$FFDD], a
        ret
    """), fill_nop=True)

    # Abfragen auf den Debug-Modus prüfen stattdessen den Merker $FFDD
    rom.banks[0x01][0x17B8] = 0xDD
    rom.banks[0x01][0x17B9] = 0xFF
    rom.banks[0x01][0x17FD] = 0xDD
    rom.banks[0x01][0x17FE] = 0xFF
    # Im Teleporter-Modus die Karte nicht von Hand schließen
    rom.patch(0x01, 0x1800, "20021E60", ASM("jp nz, $5818"), fill_nop=True)
    # Warpen nur mit B
    rom.banks[0x01][0x17C0] = 0x20
    # Cursor auch über schwarze Felder (geprüft wird im Teleport-Code, ob das Feld schon besucht ist)
    rom.patch(0x01, 0x1AE8, None, ASM("jp $5AF5"))
    # Kein Ruckeln beim Bewegen des Cursors (Animation aus)
    rom.banks[0x01][0x1B20] = 0
    rom.banks[0x01][0x1B3B] = 0

    all_warps = [0x01, 0x95, 0x2C, 0xEC]
    if extra_warps:
        # Teich bei Mamu
        all_warps.append(0x45)
        rom.banks[0x14][0x0E95] += 0x10   # Stelle der Flöte anpassen
        rom.banks[0x14][0x0EA3] += 0x01
        room = RoomEditor(rom, 0x45)
        room.changeObject(1, 6, 0xE8)     # hohes Gras weg, dafür der Teleporter
        room.moveObject(1, 6, 3, 5)
        room.addEntity(3, 5, 0x61)
        room.store(rom)

        # Berg neben der Hütte bei D7
        all_warps.append(0x0F)
        room = RoomEditor(rom, 0x0F)
        room.changeObject(7, 6, 0xE8)     # Klippenkante versetzen und zur Grube machen
        room.moveObject(7, 6, 6, 4)
        room.addEntity(6, 4, 0x61)
        room.moveObject(6, 7, 7, 7)       # die beiden Ecken versetzen
        room.moveObject(6, 6, 7, 6)
        for obj in room.objects:
            # untere Wand und unteren Boden verlängern
            if (obj.x == 0 and obj.y == 7) or (obj.x == 0 and obj.y == 6):
                room.overlay[obj.x + obj.count + obj.y * 10] = obj.type_id
                obj.count += 1
        room.store(rom)

    for warp in all_warps:
        rom.banks[0x20][0x168B + warp] = 0x55   # Wirbel-Symbol auf der Karte

    # Teleport-Funktion aufrufen
    rom.patch(0x01, 0x17C3, None, ASM("call $7E7B\nret"))
    warp_jump = "".join(f"cp ${warp:02X}\njr z, success\n" for warp in all_warps)
    rom.patch(0x01, 0x3E7B, "00" * 0x80, ASM(f"""
    TeleportHandler:
        ld   a, [$DBB4]     ; gewähltes Kartenfeld
        ld   hl, $D800      ; wOverworldRoomStatus
        ld   e, a
        ld   d, $00
        add  hl, de
        ld   a, [hl]
        and  $80            ; schon besucht?
        jr   z, exit
        ld   a, [$DBB4]
        {warp_jump}
        jr   exit
    success:
        ld   a, $0B
        ld   [$DB95], a     ; Gameplay-Typ
        xor  a
        ld   [$D401], a     ; wWarp0MapCategory
        ldh  [$FFDD], a       ; Teleporter-Merker löschen
        ld   [$D402], a     ; wWarp0Map
        ld   a, [$DBB4]
        ld   [$D403], a     ; wWarp0Room
        ld   a, $68
        ld   [$D404], a     ; wWarp0DestinationX
        ldh  [$FF98], a
        ld   [$D475], a
        ld   a, $70
        ld   [$D405], a     ; wWarp0DestinationY
        ldh  [$FF99], a
        ld   a, $66
        ld   [$D416], a     ; wWarp0PositionTileIndex
        ld   a, $07
        ld   [$DB96], a     ; wGameplaySubtype
        ldh  a, [$FFA2]
        ld   [$DBC8], a
        call $0C83          ; ApplyMapFadeOutTransition
        xor  a
        ld   [$C167], a
    exit:
        ret
    """, 0x7E7B), fill_nop=True)
