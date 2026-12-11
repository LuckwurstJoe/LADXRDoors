"""Door Shuffle: schreibt das neue Raster und die Türen in die ROM."""
from roomEditor import RoomEditor, Object, ObjectHorizontal, ObjectVertical, ObjectWarp, INDOOR_MACROS
from assembler import ASM

FACE_WALL = {"O": 0x21, "U": 0x22, "L": 0x23, "R": 0x24}
OBJ = {
    "door":  {"O": 0xF4, "U": 0xF5, "L": 0xF6, "R": 0xF7},
    "key":   {"O": 0xEC, "U": 0xED, "L": 0xEE, "R": 0xEF},
    "bomb":  {"O": 0x3F, "U": 0x40, "L": 0x41, "R": 0x42},  # einzelne Kachel
}


def _edge_cells(side, start, end):
    for i in range(start, end + 1):
        yield {"O": (i, 0), "U": (i, 7), "L": (0, i), "R": (9, i)}[side]


def _object_cells(obj):
    if isinstance(obj, ObjectWarp):
        return []
    if isinstance(obj, ObjectHorizontal):
        w = 2 if obj.type_id == 0xF5 else 1
        return [(obj.x + n * w + k, obj.y) for n in range(obj.count) for k in range(w)]
    if isinstance(obj, ObjectVertical):
        return [(obj.x, obj.y + n) for n in range(obj.count)]
    if obj.type_id in INDOOR_MACROS:
        return [(obj.x + mx, obj.y + my) for mx, my, _ in INDOOR_MACROS[obj.type_id]]
    return [(obj.x, obj.y)]


def _strip(re, side, start, end):
    """Entfernt alles im Kantenabschnitt start..end und setzt dort Wand.
    Fügt nur so wenige Objekte wie nötig hinzu (Platz in der ROM ist knapp)."""
    before = re.getTileArray()
    cut = set(_edge_cells(side, start, end))
    removed = [obj for obj in re.objects if any(c in cut for c in _object_cells(obj))]
    re.objects = [obj for obj in re.objects if obj not in removed]
    after = re.getTileArray()
    # Kacheln außerhalb des Abschnitts wiederherstellen, falls sie sich geändert haben
    for obj in removed:
        for (x, y) in _object_cells(obj):
            if (x, y) not in cut and 0 <= x < 10 and 0 <= y < 8 and after[x + y * 10] != before[x + y * 10]:
                re.objects.append(Object(x, y, before[x + y * 10]))
    after = re.getTileArray()
    for (x, y) in sorted(cut):
        if after[x + y * 10] != FACE_WALL[side]:
            re.objects.append(Object(x, y, FACE_WALL[side]))


def _apply_doors(rom, lay):
    data = lay.data
    # 0a) Gegner verschieben (z.B. D3 14E: Gel aus dem Gang in den Teil mit der Truhe)
    for room, moves in getattr(data, "MOVE_ENTITIES", {}).items():
        re = RoomEditor(rom, room)
        for (ox, oy), (nx, ny) in moves:
            idx = [i for i, e in enumerate(re.entities) if e[0] == ox and e[1] == oy]
            assert idx, f"Kein Gegner bei {ox},{oy} in Raum {room:03X}"
            re.entities[idx[0]] = (nx, ny, re.entities[idx[0]][2])
        re.store(rom)
    # 0) Zusätzliche Blöcke (z.B. D4: Ecken, an denen zwei Ausgänge zusammenstoßen)
    for room, cells in getattr(data, "EXTRA_BLOCKS", {}).items():
        re = RoomEditor(rom, room)
        for x, y in cells:
            re.objects.append(Object(x, y, 0xC0))
        re.store(rom)
    # 1) Türen an allen Slots setzen (jede Seite behält ihre eigene Position)
    state = lay.slot_state()
    edits = {}
    for uname, u in data.UNITS.items():
        for sl in u["slots"]:
            room = u["cells"][sl[1]]
            edits.setdefault(room, []).append((sl, state.get(sl[0])))
    for room, items in edits.items():
        re = RoomEditor(rom, room)
        changed = False
        for (sid, cell, side, kind, offs, area), typ in items:
            off = offs[0]
            width = getattr(data, "WIDTHS", {}).get(sid, 2)
            last = 6 if side in "LR" else 8   # Ecken nie anfassen
            if kind == "opening":
                # Nur die Öffnung selbst, plus angrenzende Öffnungs-Ecken (0x29-0x2C)
                tiles = re.getTileArray()
                lo, hi = off, off + width - 1
                cells = {i: next(_edge_cells(side, i, i)) for i in (lo - 1, hi + 1)}
                if lo - 1 >= 1 and 0x29 <= tiles[cells[lo - 1][0] + cells[lo - 1][1] * 10] <= 0x2C:
                    lo -= 1
                if hi + 1 <= last and 0x29 <= tiles[cells[hi + 1][0] + cells[hi + 1][1] * 10] <= 0x2C:
                    hi += 1
            else:
                lo, hi = max(1, off - 1), min(last, off + width)
                # Eck- und Kantenstücke neben der Tür (Wandnischen) nicht überschreiben, sonst sieht die Wand kaputt aus
                tiles = re.getTileArray()
                for i in (lo, hi):
                    if i < off or i >= off + width:
                        cx, cy = next(_edge_cells(side, i, i))
                        if 0x25 <= tiles[cx + cy * 10] <= 0x2C:
                            if i == lo: lo = off
                            else: hi = off + width - 1
            if typ is None:
                _strip(re, side, lo, hi)
                changed = True
                continue
            if kind in ("shutter", "opening", "dropin"):
                continue  # bleibt wie im Original
            if typ not in OBJ and typ != "oneway":
                typ = "door"
            if typ == kind:
                continue  # identisch zum Original (Einbahn: oben immer Drehwand, unten immer Pfeil)
            _strip(re, side, lo, hi)
            x, y = next(_edge_cells(side, off, off))
            if width == 1 and typ == "door":
                # Ein Kachel breiter Durchgang (z.B. ehemalige Bombenwand): offenes Loch statt Türobjekt,
                # Türobjekte sind zwei Kacheln breit und säßen eine halbe Kachel daneben
                re.objects.append(Object(x, y, 0x0D))
            elif typ == "oneway":
                if side == "O":   # unterer Raum: Tür mit Drehwand, man kommt nur nach oben durch
                    re.objects.append(Object(x, y, 0xF4))
                    re.objects.append(Object(x, y, 0xFA))
                else:             # oberer Raum: Pfeil, von hier aus kein Durchgang
                    re.objects.append(Object(x, y, 0xFB))
            else:
                re.objects.append(Object(x, y, OBJ[typ][side]))
            changed = True
        if changed:
            re.store(rom)



def _table_entries(lay):
    data = lay.data
    # 2) Übergangstabelle für den ASM-Patch (siehe patches/bank3e.asm/doorshuffle.asm)
    EXIT_DIR = {"R": 0, "L": 1, "O": 2, "U": 3}  # Bewegungsrichtung beim Verlassen über diese Seite

    def span(slot, typ):
        sid, cell, side, kind, offs, area = slot
        width = 1 if typ == "bomb" else getattr(data, "WIDTHS", {}).get(sid, 2)
        start = offs[0] * 16
        if side in "LR":   # Link-Y = Pixel + 8
            return start + 8, start + width * 16 + 8, start + width * 8 + 8
        return start, start + width * 16, start + width * 8

    # Erst alle Ausgänge sammeln, dann die Erkennungsbereiche pro Raumseite aufteilen:
    # Hat eine Raumseite nur einen benutzten Ausgang, gilt die ganze Seite. Bei mehreren wird
    # zwischen ihnen in der Mitte geteilt. So landet Link nie im Original-Nachbarraum, nur weil
    # er etwas höher oder tiefer durch einen Durchgang läuft (z.B. Bombenwand, 1 Kachel breit).
    exits = []   # [src_slot, dst_slot, typ, lo, hi]
    for a, b, typ in lay.connections:
        # Auch Fall-Verbindungen bekommen beide Richtungen: kann man an der Fall-Stelle doch wieder hochgehen,
        # würde sonst der Original-Übergang greifen und in einen ganz anderen Raum führen (Logik zählt nur abwärts)
        for src, dst in ((a, b),) if typ == "loop" else ((a, b), (b, a)):
            _, s_src = lay.slot(src)
            lo, hi, _ = span(s_src, typ)
            exits.append([src, dst, typ, lo, hi])
    groups = {}
    for e in exits:
        _, s_src = lay.slot(e[0])
        groups.setdefault((lay.slot_room(e[0]), s_src[2]), []).append(e)
    for lst in groups.values():
        lst.sort(key=lambda e: e[3])
        lst[0][3] = 0
        lst[-1][4] = 0xFF
        for prev, nxt in zip(lst, lst[1:]):
            mid = (prev[4] + nxt[3]) // 2
            # SPAN_EXTEND: Ausgang reicht bis vor diese Spalte/Reihe (z.B. D8 237: Out-of-Bounds-Stelle zählt zu 6)
            ext = getattr(data, "SPAN_EXTEND", {}).get(prev[0])
            if ext is not None:
                mid = ext * 16 + (8 if lay.slot(prev[0])[1][2] in "LR" else 0)
            prev[4] = mid
            nxt[3] = mid

    table = bytearray()
    for src, dst, typ, lo, hi in exits:
        _, s_src = lay.slot(src)
        _, s_dst = lay.slot(dst)
        _, _, center = span(s_dst, typ)
        # ARRIVAL_SHIFT: Ankunftsstelle in Pixeln verschieben (z.B. D8 248 oben: sonst fällt Link in die Lava)
        center += getattr(data, "ARRIVAL_SHIFT", {}).get(dst, 0)
        # Nicht direkt an den Bildschirmrand setzen, sonst berührt Link sofort den nächsten Übergang
        # (z.B. Balkon in Reihe 7 in D3): Y höchstens zwischen Reihe 6 und 7, X entsprechend.
        if s_dst[2] in "LR":
            center = max(0x18, min(0x78, center))
        else:
            center = max(0x10, min(0x90, center))
        flags = 1 if typ in ("key", "bomb") else 0
        table += bytes([getattr(data, "MAP_ID", data.DUNGEON), lay.slot_room(src) & 0xFF, EXIT_DIR[s_src[2]],
                        lo, hi, lay.slot_grid_index(dst), center, flags])
    return table



TABLE_BANK = 0x37
TABLE_START = 0x2000   # $6000
TABLE_SIZE = 0x2000    # bis $7FFF


MINIBOSS_PORTAL_ROOM = {1: 0x111, 2: 0x128, 3: 0x145, 4: 0x164, 5: 0x193, 6: 0x1C5}


def _apply_full(rom, plan):
    """Door Shuffle "Full": neue Raster für D1-D6, Warps auf die neue Karte umschreiben, Miniboss-Portale."""
    from doorshuffle.full import ENTRANCE_ROOM, ENTRANCE_ARRIVAL
    grids = plan.grids()
    host = plan.host_of_room()
    # 1) Raster (Bank $14 ab $0220, 64 Bytes je Karte; 0 = leer)
    for d, grid in grids.items():
        base = 0x0220 + (d - 1) * 64
        for i in range(64):
            rom.banks[0x14][base + i] = 0
        for i, room in grid.items():
            rom.banks[0x14][base + i] = room & 0xFF
    # 2) Warps (Treppen, Seitenansicht) zeigen auf die Karte, in der der Raum jetzt liegt
    for room, d in sorted(host.items()):
        re = RoomEditor(rom, room)
        changed = False
        for obj in re.objects:
            if not isinstance(obj, ObjectWarp) or obj.warp_type == 0 or obj.map_nr > 5:
                continue
            if host.get(obj.room) == d:
                if obj.map_nr != d - 1:
                    obj.map_nr = d - 1
                    changed = True
            elif obj.room in ENTRANCE_ROOM.values():
                # Warp zum Eingang (z.B. D2 126, Sauger): zum Eingang des neuen Dungeons
                obj.map_nr = d - 1
                obj.room = ENTRANCE_ROOM[d]
                obj.target_x, obj.target_y = ENTRANCE_ARRIVAL
                changed = True
            else:
                raise AssertionError(f"Warp in Raum {room:03X} führt nach {obj.room:03X}, der liegt nicht in D{d}")
        if changed:
            re.store(rom)
    # 3) Miniboss-Portale (19:4201, je Karte zwei Räume: Eingang <-> Portal-Raum). Liegt kein Portal-Raum
    #    im Dungeon, führt das Portal am Eingang zum Eingang selbst.
    for d in range(1, 7):
        rooms = [MINIBOSS_PORTAL_ROOM[d]] if host.get(MINIBOSS_PORTAL_ROOM[d]) == d else \
            [r for r in MINIBOSS_PORTAL_ROOM.values() if host.get(r) == d]
        rom.banks[0x19][0x0201 + (d - 1) * 2] = ENTRANCE_ROOM[d] & 0xFF
        rom.banks[0x19][0x0202 + (d - 1) * 2] = (rooms[0] if rooms else ENTRANCE_ROOM[d]) & 0xFF


def apply(rom, layouts):
    """layouts: Dungeon-Nummer -> DoorLayout. Bei "Basic" bleiben die Räume an ihrer Original-Position im
    Raster, bei "Full" werden die Raster von D1-D6 neu geschrieben (siehe doorshuffle/full.py)."""
    plans = {id(lay.full): lay.full for lay in layouts.values() if getattr(lay, "full", None) is not None}
    for plan in plans.values():
        _apply_full(rom, plan)
    table = bytearray()
    for nr, lay in sorted(layouts.items()):
        _apply_doors(rom, lay)
        table += _table_entries(lay)
    table += b"\x80"   # Tabellenende (nicht $FF: das ist die Karten-Nummer der Farb-Dungeon)
    # Tabelle in den freien Bereich von Bank $37 (Original-ROM: ab $5CE3 nur Nullen)
    bank = rom.banks[TABLE_BANK]
    assert len(table) <= TABLE_SIZE, f"Door-Shuffle-Tabelle zu groß ({len(table)} Bytes, frei {TABLE_SIZE})"
    assert not any(bank[TABLE_START:TABLE_START + TABLE_SIZE]), "Bank $37 ab $6000 ist nicht mehr frei"
    bank[TABLE_START:TABLE_START + len(table)] = table

    # Lesehilfe in Bank 0 (rst $28): a = Bank, hl = Adresse -> a = Byte, kehrt immer nach Bank $3E zurück.
    # Wird nur aus dem Door-Shuffle-Code in Bank $3E aufgerufen.
    rom.patch(0x00, 0x0028, "00" * 12, ASM("""
        call $080C
        ld   a, [hl]
        push af
        ld   a, $3E
        call $080C
        pop  af
        ret
    """))

    # 3) Hooks
    # Raumwechsel: RoomTransitionPrepareHandler, "xor a / ld [wEggMazeProgress], a"
    rom.patch(0x02, 0x3A48, ASM("xor a\nld [$C5AA], a"), ASM("ld a, $19\nrst 8"), fill_nop=True)
    # Beginn eines Raumwechsels: Wechsel in einen anderen Dungeon per Warp (Flag Bit 1), sonst normal scrollen
    rom.patch(0x02, 0x2DE8, ASM("ld a, $01\nld [$C124], a"), ASM("ld a, $1C\nrst 8"), fill_nop=True)
    # Schlüsseltür geöffnet: Nachbarraum für das "Tür offen"-Bit
    rom.patch(0x02, 0x1B83, ASM("ld hl, $5A69\nadd hl, de\nld a, [$DBAE]\nadd [hl]\nld e, a"), ASM("ld a, $1A\nrst 8"), fill_nop=True)
    # Bombenwand gesprengt: Nachbarraum für das "Tür offen"-Bit
    rom.patch(0x03, 0x28A0, ASM("ld hl, $675D\nadd hl, bc\nld a, [$DBAE]\nadd [hl]\nld e, a\nld d, $00"), ASM("ld a, $1B\nrst 8"), fill_nop=True)
