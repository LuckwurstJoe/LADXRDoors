"""Leiste unten: "B[ ... A[ ..." statt "B[ ... ] A[ ... ]", mit den Zeichen des Spiels bzw. der Grafik-Datei (gfx/).

Platz A rückt dadurch eine Spalte nach links, die Spalte vor den Rubinen wird frei. Dort zeigt
patches/bank3e.asm/dungeonkeys.asm in Dungeons den Nightmare Key an.
"""
import os

from assembler import ASM
from backgroundEditor import BackgroundEditor

# Dauerhaft geladene Grafik in VRAM-Bank 1 (bank3f.py lädt beim Start die Kacheln $00-$EF aus Bank $3F). Frei sind dort
# $D8-$E7: hier $D8-$DC, das Status-Fenster (dungeonChecks.py) benutzt $E0-$E7. Nicht $F0-$FF oder $9000-$97FF nehmen,
# dort liegen auf der Oberwelt Bodenkacheln (aesthetics.allowOverworldBackgroundTileTransitions).
TILE = 0xD8
TILES = (
    "0000C6C6EEAAFEBAEEAAFEC67C447C7C"   # Nightmare Key oben
    "382838283E2E3E2A3E2E3E2A3E3E0000"   # Nightmare Key unten
    "0000666666663C3C18183C3C66666666"   # X (mehr als 9)
    "0E0E1B1B11111B1B3E3E6060F0F0A0A0"   # Schlüssel
    "00000000444428281010282844440000"   # x
)
CODE = 0x3000   # Bank $3E, frei zwischen den Einstellungen ($2F20) und den Multiworld-Merkern ($3300)


def apply(rom):
    with open(os.path.join(os.path.dirname(__file__), "bank3e.asm", "dungeonkeys.asm"), encoding="utf-8") as f:
        code = ASM(f.read(), 0x4000 + CODE)
    assert CODE + len(code) // 2 <= 0x3180, "Leiste: Programm zu groß"
    rom.patch(0x3E, CODE, "00" * (len(code) // 2), code)

    data = bytes.fromhex(TILES)
    rom.patch(0x3F, 0x2800 + TILE * 16, "00" * len(data), data.hex())

    # Grundvorlage der Leiste: Hintergrund 2, obere und untere Reihe. Nicht direkt in die ROM schreiben, die Tabelle wird erst
    # beim Speichern neu angelegt und liegt dann an anderer Stelle.
    be = BackgroundEditor(rom, 2)
    for addr, old, new in ((0x9C00, "BD7F7F7FBEBB7F7F7FBE", "BD7F7F7FBB7F7F7F7F7F"),
                           (0x9C20, "BC7F7F7FBFBC7F7F7FBF", "BC7F7F7FBC7F7F7F7F7F")):
        assert bytes(be.tiles[addr + x] for x in range(10)) == bytes.fromhex(old), "Leiste: unerwartete Vorlage"
        for x, tile in enumerate(bytes.fromhex(new)):
            be.tiles[addr + x] = tile
    be.store(rom)
    # Position von Platz A (Tabelle von patches/inventory.py), gilt für Symbol, Stufe, Anzahl und Farben
    rom.patch(0x20, 0x3E53, "9C019C06", "9C019C05")
    # Schimmern des Schwerts (Kraft-Symbol) auf Platz A
    rom.patch(0x20, 0x233A, "1038", "1030")
