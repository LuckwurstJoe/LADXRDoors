"""Truhen-Zähler im Status-Fenster (Start-Menü, SELECT halten): in Dungeons eine dritte Zeile "Truhe XX/YY".

Die Anzeige selbst steht in patches/bank3e.asm/dungeonchecks.asm. Hier werden die Einsprünge in Bank $20
gesetzt und die Tabelle der Item-Plätze je Dungeon gefüllt (aus der Logik, damit bei Door Shuffle "Full"
die Räume dem Dungeon zugerechnet werden, in dem sie liegen).
"""
from assembler import ASM

# Item-Plätze und der Merker im Raum-Status, der gesetzt ist, sobald das Item geholt wurde
_MASKS = {
    "Chest": 0x10,
    "DungeonChest": 0x10,
    "DroppedKey": 0x10,      # auch Fanghaken-Drop und Herzcontainer (werden wie fallende Schlüssel behandelt)
    "HookshotDrop": 0x10,
    "HeartContainer": 0x10,
    "OwlStatue": 0x20,       # owl.asm: set 5
    "TunicFairy": 0x10,      # tunicFairy.py: $DDE1 or $10 (beide Items auf einmal)
}
TABLE_SIZE = 0x180


def _group(room):
    if room >= 0x300:
        return 2
    if room >= 0x200:
        return 1
    return 0


def build_table(logic):
    per_dungeon = {n: [] for n in range(9)}
    for ii in logic.iteminfo_list:
        dungeon = getattr(ii.location, "dungeon", None) if ii.location else None
        mask = _MASKS.get(type(ii).__name__)
        if dungeon is None or mask is None or not isinstance(ii.room, int):
            continue
        index = 8 if dungeon == 0 else dungeon - 1   # hMapId 0-7, Farb-Dungeon = 8
        per_dungeon[index].append((ii.room & 0xFF, mask | _group(ii.room)))
    data = bytearray()
    for index in range(9):
        entries = sorted(per_dungeon[index])[:99]
        data.append(len(entries))
        for room, flags in entries:
            data += bytes([room, flags])
    assert len(data) <= TABLE_SIZE, "Tabelle für den Truhen-Zähler zu groß"
    return bytes(data)


def apply(rom, logic):
    bank = rom.banks[0x3E]
    offset = bank.find(b"DCHK")
    assert offset >= 0, "Kennung DCHK in Bank $3E nicht gefunden"
    table = build_table(logic)
    bank[offset + 4:offset + 4 + len(table)] = table

    # Ende von RenderInventoryStatus: "/12" + leere Felder jetzt in Bank $3E, danach die Truhen-Zeile
    rom.patch(0x20, 0x257A, "0E0511E464CD4664C9", ASM("ld a, $1D\nrst 8\nret"), fill_nop=True)
    # Hochfahren des Fensters: im Dungeon eine Zeile höher
    # (ld a,[$DE0A] / sub 4 / cp $78 / jr nc / call IncrementGameplaySubtype / ld a,$78 / ld [$DE0A],a;
    #  das folgende ret bleibt, es ist auch Sprungziel)
    rom.patch(0x20, 0x2596, "FA0ADED604FE783005CD83663E78EA0ADE", ASM("ld a, $1E\nrst 8\nret"), fill_nop=True)
    # Menü wird geladen (Bildschirm aus): Truhen-Kacheln nach VRAM-Bank 1, dann Bildschirm an
    rom.patch(0x20, 0x1D58, "FAFDD6E040", ASM("ld a, $1F\nrst 8"), fill_nop=True)
