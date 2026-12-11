"""Door Shuffle im Spoiler-Log: Verbindungen lesbar ausgeben und aus einer fertigen ROM zurücklesen.

Die Nummern (#) entsprechen den nummerierten Dungeon-Karten: Ausgänge sortiert nach Raster-Zeile,
Raster-Spalte, Seite (oben, links, rechts, unten) und Position.
"""
from roomEditor import RoomEditor
from doorshuffle import layout as L

SIDE_NAME = {"O": "top", "U": "bottom", "L": "left", "R": "right"}
TYPE_NAME = {"door": "door", "key": "key door", "bomb": "bombable wall", "oneway": "one-way",
             "shutter": "shutter", "opening": "opening", "drop": "drop",
             "loop": "one-way exit"}
DUNGEON_NAME = {1: "D1", 2: "D2", 3: "D3", 4: "D4", 5: "D5", 6: "D6", 7: "D7", 8: "D8", 0: "Color Dungeon"}
TABLE_BANK, TABLE_START = 0x37, 0x2000
BOMB_TILES = {0x3F, 0x40, 0x41, 0x42, 0x47, 0x49, 0x4A}


def slot_numbers(data):
    """Slot-ID -> Nummer wie auf den Karten."""
    entries = []
    for uname, u in data.UNITS.items():
        for s in u["slots"]:
            gx, gy = u["pos"][0] + s[1][0], u["pos"][1] + s[1][1]
            entries.append(((gy, gx, "OLRU".index(s[2]), s[4][0]), s[0]))
    return {sid: n for n, (_, sid) in enumerate(sorted(entries), 1)}


def describe(nr, lay):
    """Textzeilen für einen Dungeon."""
    data = lay.data
    num = slot_numbers(data)

    def name(sid):
        _, s = lay.slot(sid)
        return "%03X %s (#%d)" % (lay.slot_room(sid), SIDE_NAME[s[2]], num[sid])
    lines = []
    if hasattr(data, "SOURCE"):
        # "Full": Räume aus anderen Dungeons
        foreign = {}
        for un, u in data.UNITS.items():
            if data.SOURCE[un] != nr:
                foreign.setdefault(data.SOURCE[un], []).extend(u["cells"].values())
        if foreign:
            lines.append("Rooms: %s also contains %s" % (DUNGEON_NAME.get(nr, nr), "; ".join(
                "%s (from %s)" % (", ".join("%03X" % r for r in sorted(rooms)), DUNGEON_NAME[src])
                for src, rooms in sorted(foreign.items()))))
    for a, b, typ in sorted(lay.connections, key=lambda c: min(num[c[0]], num[c[1]])):
        if typ not in ("oneway", "drop", "loop") and num[a] > num[b]:
            a, b = b, a
        arrow = "->" if typ in ("oneway", "drop", "loop") else "<->"
        lines.append("Door: %s %s %s %s [%s]" % (DUNGEON_NAME.get(nr, nr), name(a), arrow, name(b), TYPE_NAME.get(typ, typ)))
    return lines


def as_json(lay):
    num = slot_numbers(lay.data)
    out = []
    for a, b, typ in lay.connections:
        if typ not in ("oneway", "drop", "loop") and num[a] > num[b]:
            a, b = b, a
        out.append([a, b, typ])
    return sorted(out, key=lambda c: (num[c[0]], num[c[1]]))


def _center(data, s, typ_bomb=False):
    width = 1 if typ_bomb else getattr(data, "WIDTHS", {}).get(s[0], 2)
    start = s[4][0] * 16
    c = (start + 8 + width * 8) if s[2] in "LR" else start + width * 8
    c += getattr(data, "ARRIVAL_SHIFT", {}).get(s[0], 0)
    return max(0x18, min(0x78, c)) if s[2] in "LR" else max(0x10, min(0x90, c))


def read_from_rom(rom):
    """Liest die Verbindungen aller Door-Shuffle-Dungeons aus der Übergangstabelle einer fertigen ROM.
    Gibt {Dungeon-Nummer: DoorLayout} zurück (leer, wenn die ROM keinen Door Shuffle hat)."""
    bank = rom.banks[TABLE_BANK]
    entries = []
    i = TABLE_START
    while i + 8 <= len(bank) and bank[i] != 0x80 and any(bank[i:i + 8]):
        entries.append(tuple(bank[i:i + 8]))
        i += 8
    if not entries:
        return {}
    result = {}
    datas = dict(L.DATA)
    full = _read_full(rom)
    if full:
        datas.update(full)
    for nr, data in datas.items():
        map_id = getattr(data, "MAP_ID", data.DUNGEON)
        mine = [e for e in entries if e[0] == map_id]
        if not mine:
            continue
        base = 0x300 if map_id == 0xFF else (0x200 if data.DUNGEON > 5 else 0x100)
        grid = rom.banks[0x14][0x220 + 64 * data.DUNGEON:0x220 + 64 * data.DUNGEON + 64]
        pos = {k: base + v for k, v in enumerate(grid) if v}
        if map_id == 0xFF:   # Farb-Dungeon: Raster liegt nicht in der Tabelle, aus den Daten nehmen
            pos = {u["pos"][0] + c[0] + (u["pos"][1] + c[1]) * 8: r
                   for u in data.UNITS.values() for c, r in u["cells"].items()}
        result[nr] = _read_layout(rom, data, mine, pos)
    return result


def _read_full(rom):
    """"Full": liegen Räume von D1-D6 in fremden Rastern, die zusammengesetzten Daten je Dungeon nachbauen."""
    from doorshuffle import full as F
    where = {}
    for d in F.SOURCES:
        grid = rom.banks[0x14][0x220 + 64 * (d - 1):0x220 + 64 * d]
        for i, v in enumerate(grid):
            if v:
                where[0x100 + v] = (d, (i % 8, i // 8))
    units = F._load()
    if all(where.get(min(un.rooms), (None,))[0] == un.src for un in units.values()):
        return None
    unit_pos = {}
    for n, un in units.items():
        cell, room = min(un.u["cells"].items(), key=lambda c: c[1])
        d, (x, y) = where[room]
        unit_pos[n] = (d, (x - cell[0], y - cell[1]))
    return {d: F._merge(d, units, [n for n in units if unit_pos[n][0] == d], unit_pos) for d in F.SOURCES}


def _read_layout(rom, data, mine, pos):
    DIR = {0: "R", 1: "L", 2: "O", 3: "U"}
    OPP = {"R": "L", "L": "R", "O": "U", "U": "O"}
    if True:
        slots = {}
        for uname, u in data.UNITS.items():
            for s in u["slots"]:
                slots.setdefault((u["cells"][s[1]], s[2]), []).append(s)
        lay = L.DoorLayout(data)
        pairs = {}
        for _, room_lo, d, lo, hi, target, coord, flags in mine:
            side = DIR[d]
            room = next((r for r in set(pos.values()) | {r for r, _ in slots} if r & 0xFF == room_lo and (r, side) in slots), None)
            dst_room = pos.get(target)
            if room is None or dst_room is None:
                continue
            src = [s for s in slots[(room, side)] if lo <= _center(data, s) < hi or lo <= s[4][0] * 16 + 8 < hi]
            dst = [s for s in slots.get((dst_room, OPP[side]), []) if coord in (_center(data, s), _center(data, s, True))]
            if src and dst:
                pairs[tuple(sorted((src[0][0], dst[0][0])))] = flags
        conns = []
        extra = set(getattr(data, "EXTRA_EXITS", ()))
        for (a, b), flags in sorted(pairs.items()):
            if a in extra or b in extra:
                conns.append((a, b, "loop") if a in extra else (b, a, "loop"))
                continue
            t = L._plain_types(lay, [(a, b)])[0]
            ka, kb = lay.slot(a)[1][3], lay.slot(b)[1][3]
            if ka in L.CONVERTIBLE and kb in L.CONVERTIBLE:
                t = (a, b, _rom_type(rom, lay, a, b, flags))
                if t[2] == "oneway":
                    # Einbahn wird als (unterer Raum oben, oberer Raum unten) gespeichert
                    if lay.slot(a)[1][2] == "U":
                        t = (b, a, "oneway")
            conns.append(t)
        lay.connections = conns
        return lay


def _edge(side, off):
    return {"O": (off, 0), "U": (off, 7), "L": (0, off), "R": (9, off)}[side]


def _rom_type(rom, lay, a, b, flags):
    """Türtyp eines umwandelbaren Paares an den Objekten in den Räumen ablesen."""
    found = set()
    for sid in (a, b):
        _, s = lay.slot(sid)
        x, y = _edge(s[2], s[4][0])
        for o in RoomEditor(rom, lay.slot_room(sid)).objects:
            if (getattr(o, "x", None), getattr(o, "y", None)) == (x, y):
                found.add(o.type_id)
    if flags:
        # Bombenwand: Objekt oder Kachel einer Bombenwand am Rand (auch die versteckten in D8); sonst Schlüsseltür
        for sid in (a, b):
            _, s = lay.slot(sid)
            x, y = _edge(s[2], s[4][0])
            if RoomEditor(rom, lay.slot_room(sid)).getTileArray()[x + y * 10] in BOMB_TILES:
                return "bomb"
        return "bomb" if found & BOMB_TILES else "key"
    if found & {0xFA, 0xFB}:
        return "oneway"
    return "door"
