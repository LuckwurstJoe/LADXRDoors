"""Door Shuffle: schreibt das neue Raster und die Türen in die ROM."""
from roomEditor import RoomEditor, Object, ObjectHorizontal, ObjectVertical, ObjectWarp, INDOOR_MACROS
from assembler import ASM
import math

FACE_WALL = {"O": 0x21, "U": 0x22, "L": 0x23, "R": 0x24}
OBJ = {
    "door":  {"O": 0xF4, "U": 0xF5, "L": 0xF6, "R": 0xF7},
    "key":   {"O": 0xEC, "U": 0xED, "L": 0xEE, "R": 0xEF},
    "bomb":  {"O": 0x3F, "U": 0x40, "L": 0x41, "R": 0x42},  # einzelne Kachel
    "nightmare": {"O": 0xF8},   # nur oben (doorshuffle/bossdoor.py)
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
            if kind in ("shutter", "opening", "dropin", "boss"):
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



CLASS_START = {"OU": 0x1D00, "LR": 0x3E00}   # Bank $37, $5D00/$7E00: Umrechnungen für die Ankunft (patches/bank3e.asm/doorarrival.asm)
MAX_CLASSES = 62   # je Richtung: 6 Bit in den Flags, 0 = genau in die Mitte, 63 läge auf dem letzten Byte der Bank (Merker in sidescroll.py)
SOLID = {0x01, 0x30, 0x60}
FLOOR = {0x00, 0x04, 0x05}   # Boden, Schalterblöcke, flaches Wasser: hier darf Link ankommen


def _arrival_class(data, room, s_src, s_dst, typ, center):
    """Umrechnung von der Lage im verlassenen Durchgang (s_src) auf den Zieldurchgang (s_dst), 8 Bytes (doorarrival.asm) oder None.
    Anteilig: links bleibt links, rechts bleibt rechts. Am Rand steckt Link so tief in der Wand wie vorher (Wallclip), aber nur, wenn
    drüben auch eine Wand ist und nicht z.B. Wasser. room: (Kacheln, Physik) des Zielraums."""
    widths = getattr(data, "WIDTHS", {})

    def width(s):   # Türen: zwei Kacheln breit, der Durchgang darin aber nur eine
        return widths.get(s[0], 2) if s[3] == "opening" and typ != "bomb" else 1

    # Links Prüfpunkte (02:6E15): Beim Drücken zur Seite 4 und 11, in der Höhe 9 und 12, beim Laufen quer dazu 6 und 9 bzw. 6 und 15.
    # Daraus: äußerste Stelle vor / nach der Mitte und wie viel davon Wandtiefe ist.
    if s_dst[2] in "LR":
        depth, before, after, screen = 3, 1, -5, (0x18, 0x78)
    else:
        depth, before, after, screen = 2, -2, -2, (0x10, 0x90)
    ws, wd = width(s_src) * 8, width(s_dst) * 8
    src_low, src_high = ws + before, ws + after
    low, high = wd + before, wd + after
    n_low, n_high = low - depth, high - depth     # ohne Wandtiefe

    tiles, physics = room
    first = s_dst[4][0]

    def kind(k):
        if not 0 <= k < (8 if s_dst[2] in "LR" else 10):
            return None      # Bildschirmrand
        x, y = next(_edge_cells(s_dst[2], k, k))
        return physics[tiles[x + y * 10]]

    def wall(k):
        p = kind(k)
        return p in SOLID or p is not None and 0xD0 <= p <= 0xDF

    if s_dst[3] == "opening" and typ != "bomb":
        # Nur dort ankommen, wo im Durchgang Boden ist. Manche haben am Rand Kanten, tiefes Wasser oder Lava (z.B. D4 173 unten).
        count = wd // 8
        a = b = count // 2
        if count % 2 == 0:
            a -= 1
        if kind(first + a) not in FLOOR or kind(first + b) not in FLOOR:
            return None
        while a > 0 and kind(first + a - 1) in FLOOR:
            a -= 1
        while b < count - 1 and kind(first + b + 1) in FLOOR:
            b += 1
        low, n_low = low - a * 16, n_low - a * 16
        high, n_high = high - (count - 1 - b) * 16, n_high - (count - 1 - b) * 16
        if not wall(first + a - 1):
            low = n_low
        if not wall(first + b + 1):
            high = n_high
    # Nicht an den Bildschirmrand (siehe _table_entries)
    if center - low < screen[0]:
        n_low = min(n_low, center - screen[0])
        low = n_low
    if center + high > screen[1]:
        n_high = min(n_high, screen[1] - center)
        high = n_high
    lanes = getattr(data, "PEG_LANES", ())
    if s_src[0] in lanes and s_dst[0] in lanes and wd > 16:
        n_low = n_high = 0   # Schalterblöcke geben die Spur vor, drüben trennen sie links und rechts: ohne Wandtiefe in die Mitte
    if n_low < 0 or n_high < 0 or n_low + n_high < 0:
        return None
    span_src, span_dst = src_low + src_high - 2 * depth, n_low + n_high
    g = math.gcd(span_src, span_dst)
    return bytes([src_low, depth, span_src, span_dst // g, span_src // g, n_low, low, high])


def _table_entries(lay, classes, tiles):
    data = lay.data
    slots = getattr(getattr(lay, "full", None), "slots", None) or {}   # "Full": Raum -> Platz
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
        _, _, middle = span(s_dst, typ)
        _, _, src_center = span(s_src, typ)
        # ARRIVAL_SHIFT: Ankunftsstelle in Pixeln verschieben (z.B. D8 248 oben: sonst fällt Link in die Lava)
        center = middle + getattr(data, "ARRIVAL_SHIFT", {}).get(dst, 0)
        # Nicht direkt an den Bildschirmrand setzen, sonst berührt Link sofort den nächsten Übergang
        # (z.B. Balkon in Reihe 7 in D3): Y höchstens zwischen Reihe 6 und 7, X entsprechend.
        # ARRIVAL_EXACT: genau auf die Randkachel (der Übergang beginnt erst 4 Pixel weiter außen, 02:6CA2)
        if dst in getattr(data, "ARRIVAL_EXACT", ()):
            pass
        elif s_dst[2] in "LR":
            center = max(0x18, min(0x78, center))
        else:
            center = max(0x10, min(0x90, center))
        cls = None
        if center == middle and typ not in ("oneway", "drop", "loop") and getattr(data, "ARRIVAL_ROOM", {}).get(dst) != 0:
            cls = _arrival_class(data, tiles(lay, dst), s_src, s_dst, typ, center)
        known = classes["LR" if s_dst[2] in "LR" else "OU"]
        number = known.setdefault(cls, len(known) + 1) if cls else 0
        if number > MAX_CLASSES:   # kommt praktisch nicht vor: dann genau in die Mitte
            del known[cls]
            number = 0
        flags = (1 if typ in ("key", "bomb") else 0) | number << 2
        direction = EXIT_DIR[s_src[2]] | src_center // 8 << 2
        source = lay.slot_room(src)
        for r in (source, getattr(data, "ALT_ROOMS", {}).get(source)):   # D7: der Raum, der nach dem Einsturz hier liegt
            if r is not None:
                table += bytes([getattr(data, "MAP_ID", data.DUNGEON), slots.get(r, r) & 0xFF, direction,
                                lo, hi, lay.slot_grid_index(dst), center, flags])
    return table



TABLE_BANK = 0x37
TABLE_START = 0x2000   # $6000
TABLE_SIZE = 0x1C00    # bis $7BFF, danach die Loch-Tabelle (doorshuffle/dropdown.py) und ab $7E00 Umrechnungen (CLASS_START)


MINIBOSS_PORTAL_ROOM = {1: 0x111, 2: 0x128, 3: 0x145, 4: 0x164, 5: 0x193, 6: 0x1C5, 7: 0x228, 8: 0x23F}


BALL_SHEET = 0x66      # Kachelsatz mit der Eisenkugel
BALL_CODE = 0x3F90     # frei am Ende von Bank 7


def _patch_ball_render(rom):
    """D7, Eisenkugel: Ihre Kacheln liegen im Original immer auf Sprite-Platz 0, weil sie dort nie in Räume mit Goomba, Peahat, Stalfos
    oder Gibdo kommt (die denselben Platz brauchen). Jetzt sucht sie den Platz, auf dem ihr Kachelsatz geladen ist (siehe ball_sprites).
    Solange er beim Raumwechsel noch lädt, wird sie nicht gezeichnet, sonst wären kurz Teile eines Gegners zu sehen."""
    rom.patch(0x07, BALL_CODE, "00" * 0x50, ASM("""
        ld   hl, $C193          ; wLoadedEntitySpritesheets
        ld   de, $0000          ; e = Platz, d = ein Satz wartet noch aufs Laden
    loop:
        ld   a, [hl+]
        cp   $66
        jr   z, found
        cp   $FE                ; vorgemerkt (bank3e.asm/dungeongfx.asm, DungeonSheetRequest)
        jr   nz, notPending
        inc  d
    notPending:
        inc  e
        ld   a, e
        cp   $04
        jr   nz, loop
        ld   a, d
        and  a
        ret  nz
        ld   e, $00             ; nirgends geladen: wie im Original
        jr   draw
    found:
        ldh  a, [$FF91]         ; hNeedsUpdatingEntityTilesA
        and  a
        jr   z, notA
        ld   a, [$C197]         ; wEntityTilesSpriteslotIndexA
        cp   e
        ret  z
    notA:
        ld   a, [$C10E]         ; wNeedsUpdatingEntityTilesB
        and  a
        jr   z, draw
        ld   a, [$C10D]         ; wEntityTilesSpriteslotIndexB
        cp   e
        ret  z
    draw:
        ld   a, e
        swap a
        ldh  [$FFF5], a         ; hActiveEntityTilesOffset
        ld   de, $6003          ; WreckingBallSprite
        call $3BC0              ; RenderActiveEntitySpritesPair
        xor  a
        ldh  [$FFF5], a
        ret
    """, 0x4000 + BALL_CODE), fill_nop=True)
    rom.patch(0x07, 0x202A, "110360CDC03B", ASM("call $%04X" % (0x4000 + BALL_CODE)), fill_nop=True)


def ball_sprites(rom, rooms):
    """Kacheln der Eisenkugel in diesen Räumen mitladen, auf dem ersten Sprite-Platz, den kein Gegner braucht.
    Erst nach aesthetics.updateSpriteData aufrufen (dort heißt $FF: Platz wird nicht gebraucht)."""
    for room in rooms:
        data = bytearray(rom.room_sprite_data_indoor[room - 0x100])
        if BALL_SHEET not in data and 0xFF in data:
            data[data.index(0xFF)] = BALL_SHEET
            rom.room_sprite_data_indoor[room - 0x100] = bytes(data)


def ball_rooms():
    """D7: überall dorthin kann man die Kugel tragen"""
    from doorshuffle import d7
    return sorted(room for u in d7.UNITS.values() for room in u["cells"].values() if room not in (0x22C, 0x2E8, 0x2F8))


def apply(rom, layouts):
    """layouts: Dungeon-Nummer -> DoorLayout. Bei "Basic" bleiben die Räume an ihrer Original-Position im
    Raster, bei "Full" werden sie erst ganz am Ende umgelegt (patches/roomMix.py)."""
    table = bytearray()
    classes = {"OU": {}, "LR": {}}
    physics = bytes(rom.banks[0x08][0x0BD4:0x0CD4])   # Räume in Gebäuden

    def tiles(lay, sid):
        return RoomEditor(rom, lay.slot_room(sid)).getTileArray(), physics

    for nr, lay in sorted(layouts.items()):
        _apply_doors(rom, lay)
        table += _table_entries(lay, classes, tiles)
    table += b"\x80"   # Tabellenende (nicht $FF: das ist die Karten-Nummer der Farb-Dungeon)
    # Tabelle in den freien Bereich von Bank $37 (Original-ROM: ab $5CE3 nur Nullen)
    bank = rom.banks[TABLE_BANK]
    assert len(table) <= TABLE_SIZE, f"Door-Shuffle-Tabelle zu groß ({len(table)} Bytes, frei {TABLE_SIZE})"
    assert not any(bank[TABLE_START:TABLE_START + TABLE_SIZE]), "Bank $37 ab $6000 ist nicht mehr frei"
    bank[TABLE_START:TABLE_START + len(table)] = table
    for axis, start in CLASS_START.items():
        data = bytes(8) + b"".join(classes[axis])   # in der Reihenfolge ihrer Nummern
        assert not any(bank[start:start + len(data)]), "Bank $37: Platz für die Umrechnungen ist nicht mehr frei"
        bank[start:start + len(data)] = data

    # Lesehilfe in Bank 0 (rst $28): steht schon (patches/dungeonGfx.py, installReadHelper)
    import patches.dungeonGfx
    patches.dungeonGfx.installReadHelper(rom)

    import doorshuffle.dropdown
    doorshuffle.dropdown.apply(rom, layouts)
    import doorshuffle.bossdoor
    doorshuffle.bossdoor.apply(rom, layouts)

    # Vermerk "Tür offen" im Raum-Status: ein Bit je Raumseite, gelesen nur von Schlüsseltüren, Bombenwänden und der Nightmare-Tür.
    # Das Original setzt es auch bei gewöhnlichen offenen Türen (schon beim Laden) und bei Gittertüren (samt Nachbarraum). Liegt mit
    # gemischten Türen ein Schloss an derselben Raumseite (z.B. D3 140, 144, 148), stand es dadurch von allein offen, während die
    # Gegenseite noch zu war: Der Schlüssel wurde erst drüben verbraucht, ohne Schlüssel prallte Link dort ab.
    for addr, bit in ((0x36B2, 0x04), (0x36EA, 0x08), (0x36FE, 0x02), (0x3712, 0x01)):   # LoadObject_OpenDoor*: nur noch zeichnen
        rom.patch(0x00, addr, ASM("ld a, $%02x\ncall $36C4" % bit), "", fill_nop=True)
    rom.patch(0x02, 0x1A64, "04080201", "00000000")       # DoorToOpenStatusFlagTable: Gittertüren
    rom.patch(0x02, 0x1A76, "0804010208", "0000000000")   # dasselbe für den Nachbarraum: Gittertüren und Nightmare-Tür

    # D7, Eisenkugel: Nach dem Laden eines Spielstands (auch Save & Quit) liegt sie immer wieder an ihrem Platz in 216. So kann man
    # sie nirgends für immer unerreichbar ablegen. Das Original setzt sie nur, wenn noch kein Raum für sie gespeichert ist.
    rom.patch(0x01, 0x133E, "FA6FDBA7200F3E16", "FA6FDBA700003E16")

    _patch_ball_render(rom)

    # 3) Hooks
    # Raumwechsel: RoomTransitionPrepareHandler, "xor a / ld [wEggMazeProgress], a"
    rom.patch(0x02, 0x3A48, ASM("xor a\nld [$C5AA], a"), ASM("ld a, $19\nrst 8"), fill_nop=True)
    # Sonderregel des Originals für D6 abschalten (02:7A47): Wer dort nach oben von Rasterfeld $1D aus geht, landet auf $2D statt $15.
    # Mit gemischten Türen traf das jeden Ausgang nach oben, dessen Ziel auf $15 liegt (falscher Raum, Ankunft in der Wand).
    rom.patch(0x02, 0x3A5E, "FE1D20053E35", "FE1D18053E35")
    # Beginn eines Raumwechsels: Wechsel in einen anderen Dungeon per Warp (Flag Bit 1), sonst normal scrollen
    rom.patch(0x02, 0x2DE8, ASM("ld a, $01\nld [$C124], a"), ASM("ld a, $1C\nrst 8"), fill_nop=True)
    # Kacheln laden: nach einem Raum mit Schalterblöcken den Raum-Kachelsatz neu laden (bank3e.asm/dungeongfx.asm)
    rom.patch(0x02, 0x3B41, "FAFAD6FE0220043E02E0BB", ASM("ld a, $23\nrst 8"), fill_nop=True)
    # Schlüsseltür geöffnet: Nachbarraum für das "Tür offen"-Bit
    rom.patch(0x02, 0x1B83, ASM("ld hl, $5A69\nadd hl, de\nld a, [$DBAE]\nadd [hl]\nld e, a"), ASM("ld a, $1A\nrst 8"), fill_nop=True)
    # Bombenwand gesprengt: Nachbarraum für das "Tür offen"-Bit
    rom.patch(0x03, 0x28A0, ASM("ld hl, $675D\nadd hl, bc\nld a, [$DBAE]\nadd [hl]\nld e, a\nld d, $00"), ASM("ld a, $1B\nrst 8"), fill_nop=True)
