"""Nightmare-Türen mischen (immer, bei Door Shuffle Basic, Grouped und Full).

Im Original sitzt die Nightmare-Tür fest im Vorraum des Bosses. Hier ist die Tür oben im Vorraum ein gewöhnlicher Ausgang, und
der Bossraum bekommt unten einen eigenen Ausgang (Art "boss"). layout.py verbindet ihn mit irgendeinem umwandelbaren Ausgang oben
in einem Raum desselben Dungeons (Verbindungstyp "nightmare"): Dort sitzt dann die Nightmare-Tür. Je Dungeon gibt es genau eine.

- Die Tür gibt es im Spiel nur für die obere Raumseite, dort aber in jeder Spalte (sie ist wie eine Schlüsseltür gebaut, 02:7139).
- Sie nutzt das "Tür offen"-Bit der oberen Raumseite: kein zweites Schloss an dieser Seite. Und sie zeichnet mit denselben Kacheln
  wie die Drehwand: keine Drehwand oben im selben Raum (layout._assign_types).
- Bei Grouped und Full sind die Vorräume dann Räume wie alle anderen (kein 1:1-Tausch, beliebige Rasterposition).
- D7 bleibt, wie es ist (Bossweg auf 3F/4F). Der Vorraum von D1 (10B) bleibt in D1, solange die Leiter aus dem Keller unter dem
  Bossraum fest in ihm endet.

Option "instrumentrooms" (Mixed): Auch der Instrumente-Raum löst sich vom Bossraum (_split_instrument). Der Ausgang hinter dem Boss
führt irgendwo in den Dungeon weiter, der Instrumente-Raum hängt an irgendeinem passenden Ausgang seines Dungeons.
- Den Teil hinter dem Boss erreicht man nur durch den Bossraum (layout._behind_boss, _behind_open). Sonst käme man ohne Nightmare
  Key von hinten hinein und stünde nach dem Kampf innen vor der verschlossenen Nightmare-Tür.
- Wie groß dieser Teil ist, wird frei gewürfelt (ein Raum bis fast der ganze Dungeon). Kleine Schlüssel dürfen dort liegen, der
  Nightmare Key nicht (layout.lock_needs, _keys_fit).
"""

ROM_FLAG = 0x3FFE   # Bank $37, fürs Zurücklesen (spoiler.py, Tracker): Bit 0 = Nightmare-Türen gemischt, Bit 1 = Instrumente-Räume

# Dungeon -> (Bossraum, Seite und Position seines Ausgangs dahinter, Instrumente-Raum, Seite und Position seines Eingangs)
INSTRUMENT = {d: (boss, "O", 4, room, "U", 4) for d, boss, room in (
    (1, 0x106, 0x102), (3, 0x15A, 0x159), (4, 0x166, 0x162), (5, 0x185, 0x182), (6, 0x1BC, 0x1B5), (8, 0x234, 0x230))}
INSTRUMENT[2] = (0x12B, "L", 4, 0x12A, "R", 4)
INSTRUMENT[0] = (0x300, "R", 3, 0x301, "L", 3)


def split_sources(sources, connector=False, instruments=False):
    """Kopien der Dungeon-Daten (Dungeon -> Daten) mit gelösten Vorräumen und den beiden neuen Ausgängen.
    connector: Leiter aus dem D1-Keller ist gelöst (full.generate); instruments: Instrumente-Räume lösen"""
    from . import full
    pres = {d: p for d, p in full.pre_boss(True).items() if d in sources}
    out = full._split_bossweg(sources, pres)
    for d, (pre, door, (boss, area), back, (px, py)) in pres.items():
        data = out[d]
        bw = data.UNITS[boss]
        cell = (px - bw["pos"][0], py - 1 - bw["pos"][1])
        room = bw["cells"][cell]   # Raum über dem Vorraum
        data.UNITS[boss] = dict(bw, slots=bw["slots"] + [("%03X.U" % room, cell, "U", "boss", [4], area)])
        u = data.UNITS[pre]
        assert not any(s[2] == "O" for s in u["slots"]), f"D{d}: Vorraum {pre} hat oben schon einen Ausgang"
        data.UNITS[pre] = dict(u, slots=u["slots"] + [(pre + ".O", (0, 0), "O", "nightmare", [4], door)])
        data.BOSS_BACK = back
        if d == 1 and not connector:   # Leiter aus dem Keller unter dem Bossraum
            data.FIXED_LINKS = data.FIXED_LINKS + [(("bossweg", "basement"), ("10B", "fourblade"), None, None)]
        if instruments:
            _split_instrument(d, data)
    return out


def _split_instrument(d, data):
    """Instrumente-Raum als eigene Einheit, dafür ein Ausgang im Bossraum (Bereich "hinten", offen, wenn der Boss besiegt ist)"""
    boss_room, side, off, room, iside, ioff = INSTRUMENT[d]
    bw = data.UNITS["bossweg"]
    cell = {r: c for c, r in bw["cells"].items()}
    gone = {"instrument", "fee"}
    req = next((e[2] for e in bw["inner"] if e[1] in gone), "BOSS")   # D8: BOSSFEATHER
    prize = ("instrument", "fairy")
    exit_ = "%03X.%s" % (boss_room, side)
    data.UNITS["bossweg"] = dict(
        bw, cells={c: r for c, r in bw["cells"].items() if r != room},
        slots=bw["slots"] + [(exit_, cell[boss_room], side, "shutter", [off], "hinten")],
        areas=[a for a in bw["areas"] if a not in gone] + ["hinten"],
        inner=[e for e in bw["inner"] if e[1] not in gone] + [("boss", "hinten", req, "BOSS")],
        checks=[c for c in bw["checks"] if c[1] not in prize])
    x, y = cell[room]
    pos = (bw["pos"][0] + x, bw["pos"][1] + y)
    data.UNITS["instrument"] = dict(
        fixed=pos, pos=pos, cells={(0, 0): room},
        slots=[("%03X.%s" % (room, iside), (0, 0), iside, "shutter", [ioff], "a1")], areas=["a1"], inner=[],
        checks=[("a1", c[1], c[2], None) for c in bw["checks"] if c[1] in prize], notes=["Instrumente-Raum (aus dem Bossweg gelöst)"])
    need = dict(data.REQUIRED_AREAS)
    need["bossweg"] = [a for a in need.get("bossweg", ()) if a not in gone] + ["hinten"]
    need["instrument"] = ["a1"]
    data.REQUIRED_AREAS = need
    data.BOSS_EXIT = exit_
    data.BOSS_BACK = "BOSS_NIGHTMARE"   # nur mit Glitches käme man von hinten in den Bossraum: dann ist die Tür unten noch zu


def pre_units():
    """Einheiten der Boss-Vorräume"""
    from . import full
    return {p[0] for p in full.pre_boss(True).values()}


def dungeon_data(dungeon, instruments=False):
    """Daten für "Basic" """
    from . import layout
    return split_sources({dungeon: layout.DATA[dungeon]}, instruments=instruments)[dungeon]


def apply(rom, layouts):
    if any(hasattr(lay.data, "BOSS_BACK") for lay in layouts.values()):
        assert rom.banks[0x37][ROM_FLAG] == 0
        rom.banks[0x37][ROM_FLAG] = 1 | 2 * any(hasattr(lay.data, "BOSS_EXIT") for lay in layouts.values())
        _open_instrument_rooms(rom, layouts)


def _open_instrument_rooms(rom, layouts):
    """Die Gittertür des Instrumente-Raums geht im Original erst auf, wenn man das Instrument nimmt. Damit man nicht im Raum festsitzt
    und den Dungeon verlassen muss, nur weil man hineingeschaut hat, ist es hier eine offene Tür."""
    from roomEditor import RoomEditor
    for d, lay in layouts.items():
        if hasattr(lay.data, "BOSS_EXIT"):
            re = RoomEditor(rom, INSTRUMENT[d][3])
            doors = [obj for obj in re.objects if obj.type_id in (0xF0, 0xF1, 0xF2, 0xF3)]
            assert len(doors) == 1, f"D{d}: Tür des Instrumente-Raums nicht gefunden"
            doors[0].type_id += 4   # Gittertür -> offene Tür derselben Seite
            re.store(rom)
            if d == 0:   # Die Fee mit den Tuniken lässt Link nicht an den Rand des Raums (unsichtbare Sperre, 14:54AC)
                rom.patch(0x36, 0x109C, "CD4D39", "000000")


def in_rom(rom):
    """(Nightmare-Türen gemischt, Instrumente-Räume gemischt)"""
    flag = rom.banks[0x37][ROM_FLAG]
    return bool(flag & 1), bool(flag & 2)
