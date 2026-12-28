"""Truhen-Zähler im Status-Fenster (Start-Menü, SELECT halten): in Dungeons eine dritte Zeile "Truhe XX/YY" und
statt der Fotos "Schlüssel XX/YY" (gefundene kleine Schlüssel dieses Dungeons von allen).
Die Gesamtzahl der Schlüssel steht erst mit der Karte da, die der Truhen erst mit dem Kompass, vorher "??".

Die Anzeige selbst steht in patches/bank3e.asm/dungeonchecks.asm. Hier werden die Einsprünge in Bank $20
gesetzt und die Tabelle der Item-Plätze je Dungeon gefüllt (aus der Logik, damit bei Door Shuffle "Full"
die Räume dem Dungeon zugerechnet werden, in dem sie liegen).
"""
from assembler import ASM

# Item-Plätze und der Merker im Raum-Status, der gesetzt ist, sobald das Item geholt wurde
_MASKS = {
    "Chest": 0x10,
    "DungeonChest": 0x10,
    "DroppedKey": 0x10,      # auch Fanghaken-Drop
    "HookshotDrop": 0x10,
    "HeartContainer": 0x20,  # Herzcontainer im Bossraum: setzt beim Aufheben ROOM_STATUS_EVENT_2 (bank3: HeartContainerEntityHandler)
    "OwlStatue": 0x20,       # owl.asm: set 5
    "TunicFairy": 0x10,      # tunicFairy.py: $DDE1 or $10 (beide Items auf einmal)
    "Instrument": 0x10,      # nur wenn die Instrumente gemischt werden (sonst liegt dort fest das Instrument), bank3 5EF6: or $10
}
TABLE_SIZE = 0x180
KEY_TABLE_SIZE = 9
# Kennung -> Adresse in Bank $3E, außerhalb des Programms von bank3e.py (dort ist kein Platz mehr). Die Adressen stehen
# auch in dungeonchecks.asm.
TABLES = {b"DCHK": 0x3618, b"DKEY": 0x3180}
# Farben: 1 = schwarz (Hintergrund), 2 = grau, 3 = weiß
TILE = 0xE0
TILES = (
    "FF00FF00FF0FF01FE63FCF79DF70DF70CF79E63FF01FFF0FFF00FF00FF00FF00"   # $E0 Schlüssel links
    "FF00FF00FF00FF807FC03FFE83FE83FE2BFE6BFEFFBEFF00FF00FF00FF00FF00"   # $E2 Schlüssel rechts
    "FF00FF00FF00FF3FC07FC07FFF7FC17FC37FC17FC07FC07FFF7FFF00FF00FF00"   # $E4 Truhe, linke Hälfte (rechts gespiegelt)
    "FF00FF00FF00FF00FF00FF00FF00FF00FF3CFF66FF0CFF18FF00FF18FF00FF00"   # $E6 Fragezeichen
)


def _group(room):
    if room >= 0x300:
        return 2
    if room >= 0x200:
        return 1
    return 0


def _always_shown(logic, item):
    """Je Dungeon $80, wenn es dessen Karte bzw. Kompass im Seed nicht gibt: Dann steht die Gesamtzahl immer da"""
    items = {getattr(ii, "item", None) for ii in logic.iteminfo_list}
    return [0 if f"{item}{(index + 1) % 9}" in items else 0x80 for index in range(9)]


def build_key_table(logic):
    """Anzahl der kleinen Schlüssel je Dungeon im ganzen Seed, egal wo sie liegen (auch Keysanity)"""
    items = [getattr(ii, "item", None) for ii in logic.iteminfo_list]
    always = _always_shown(logic, "MAP")
    return bytes(min(99, items.count(f"KEY{(index + 1) % 9}")) | always[index] for index in range(9))


def _status_room(logic, ii):
    """Raum, in dessen Status der Merker steht. Boss von D7: Evil Eagle und Angler Fish kämpfen in ihrer Seitenansicht
    (2E8/1EF), der Herzcontainer setzt den Merker dann dort und in 22E (Treppe zum Boss), nie in 223. Andere Bosse stehen in 223."""
    if ii.room == 0x223 and type(ii).__name__ == "HeartContainer" and logic.world_setup.boss_mapping[6] in (3, 6):
        return 0x22E
    return ii.room


def build_table(logic):
    per_dungeon = {n: [] for n in range(9)}
    for ii in logic.iteminfo_list:
        dungeon = getattr(ii.location, "dungeon", None) if ii.location else None
        mask = _MASKS.get(type(ii).__name__)
        if dungeon is None or mask is None or not isinstance(ii.room, int):
            continue
        if type(ii).__name__ == "Instrument" and list(ii.OPTIONS) == [f"INSTRUMENT{dungeon}"]:
            continue   # Instrumente nicht gemischt: kein Item-Platz
        index = 8 if dungeon == 0 else dungeon - 1   # hMapId 0-7, Farb-Dungeon = 8
        room = _status_room(logic, ii)
        per_dungeon[index].append((room & 0xFF, mask | _group(room)))
    data = bytearray()
    always = _always_shown(logic, "COMPASS")
    for index in range(9):
        entries = sorted(per_dungeon[index])[:99]
        data.append(len(entries) | always[index])
        for room, flags in entries:
            data += bytes([room, flags])
    assert len(data) <= TABLE_SIZE, "Tabelle für den Truhen-Zähler zu groß"
    return bytes(data)


def apply(rom, logic):
    for tag, table, size in ((b"DCHK", build_table(logic), TABLE_SIZE), (b"DKEY", build_key_table(logic), KEY_TABLE_SIZE)):
        data = (tag + table).ljust(4 + size, b"\x00")
        rom.patch(0x3E, TABLES[tag], "00" * len(data), data.hex())

    # Ende von RenderInventoryStatus: "/12" + leere Felder jetzt in Bank $3E, danach die Truhen-Zeile
    rom.patch(0x20, 0x257A, "0E0511E464CD4664C9", ASM("ld a, $1D\nrst 8\nret"), fill_nop=True)
    # Hochfahren des Fensters: im Dungeon eine Zeile höher
    # (ld a,[$DE0A] / sub 4 / cp $78 / jr nc / call IncrementGameplaySubtype / ld a,$78 / ld [$DE0A],a;
    #  das folgende ret bleibt, es ist auch Sprungziel)
    rom.patch(0x20, 0x2596, "FA0ADED604FE783005CD83663E78EA0ADE", ASM("ld a, $1E\nrst 8\nret"), fill_nop=True)
    # Symbole dauerhaft in VRAM-Bank 1 laden (siehe statusBar.py)
    data = bytes.fromhex(TILES)
    rom.patch(0x3F, 0x2800 + TILE * 16, "00" * len(data), data.hex())
