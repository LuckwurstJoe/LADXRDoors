"""Löcher mischen (Option "dropdowns").

Im Original führen alle Löcher eines Raums in denselben Raum darunter, an dieselbe Stelle. Hier bekommt jedes Loch ein
eigenes Ziel: einen Landespot in einem zufälligen Raum desselben Dungeons, auch in Räumen, die aus anderen Dungeons
stammen. Zusammenhängende Lochkacheln zählen als ein Loch.

- Es geht nur abwärts. Einen Rückweg muss es nicht geben: Aus einer Sackgasse kommt man mit Save & Quit zum Eingang.
  Bei der Prüfung des Layouts zählt der Landespot deshalb als Weg zurück (SQ_AREAS, layout._Index.goal). Erreichbar
  sein muss trotzdem alles. Kleine Schlüssel können nicht fehlen: Alle liegen vor dem ersten Schloss (layout._valid).
- Im Spiel sucht ein Patch das Loch in einer Tabelle (patches/bank3e.asm/dropdown.asm, Tabelle in Bank $37).
- Die Räume unter den Löchern hängen nicht mehr an ihnen und wandern bei "Full" einzeln.

Bossraum von D1 (106): Die Löcher führen weiter in den 2D-Verbinder 11A/11B, und zwar bei jedem Boss (Boss Shuffle macht
daraus sonst normale Gruben, patches/enemies.py). Sind auch die Treppen gemischt ("sidescrollers" = Mixed), führt die
Leiter des Verbinders nicht mehr in den Vorraum 10B, sondern an eine beliebige andere Treppe (sidescroll.CONNECTOR).

Nicht dabei: die Löcher auf D7 3F (fest) und das Loch mit dem Schlüssel in D4 (169).
"""
from types import SimpleNamespace

# Raum -> Löcher: (Kennung, Kacheln (None = alle im Raum), Bereiche "lochN" aus d7.py, die zu diesem Loch gehören)
HOLES = {
    # 16 Bodenplatten fliegen weg und hinterlassen Löcher: 6 getrennte Gruppen, jede mit eigenem Ziel
    "213": [("a", [(4, 1), (5, 1)], ["loch1"]), ("b", [(1, 2), (1, 3), (1, 4)], ["loch2"]),
            ("c", [(8, 2), (8, 3), (8, 4)], ["loch3"]), ("d", [(4, 3), (5, 3), (4, 4), (5, 4)], ["loch4"]),
            ("e", [(3, 5), (3, 6)], ["loch5"]), ("f", [(6, 5), (6, 6)], ["loch6"])],
    "214": [("a", [(2, 3), (2, 4)], ["loch1"]), ("b", [(7, 6)], ["loch2"])],
    "215": [("a", None, ["loch1", "loch2", "loch3", "loch4", "loch5"])],
    "219": [("a", [(4, 1), (5, 1), (6, 1)], ["loch1", "loch2"]), ("b", [(7, 2)], ["loch3"]),
            ("c", [(1, 3), (2, 3)], ["loch4", "loch5"])],
    "21A": [("a", None, ["loch1"])],
    "21B": [("a", [(4, 1)], ["loch1"]), ("b", [(1, 2)], ["loch2"]), ("c", [(7, 2)], ["loch3"]),
            ("d", [(1, 4)], ["loch4"]), ("e", [(7, 4)], ["loch5"]), ("f", [(4, 6)], ["loch6"])],
    "21C": [("a", None, ["loch1"])],
}
# Bleibt in D7, auch wenn er nicht mehr an seinem Loch hängt: Der Weg für "Drei Gleiche" (ROUTES) gilt nur dort.
HOME = {0x21C}

# Landespots: (Dungeon, Einheit) -> [(Bereich, Raum, Spalte, Reihe)]. Berechnet mit work/landespots.py aus der ROM:
# normaler Boden, von dem man ohne Hindernis zu einem Ausgang dieses Bereichs kommt. Bei Klapptüren ist es der Bereich innen:
# Hinaus geht es erst, wenn die Bedingung der Tür erfüllt ist (Gegner, Schalter ...). Ohne Eingänge, Bosse, Minibosse, die
# Master-Stalfos-Räume und D7 3F/4F.
SPOTS = {
    (1, '116'): [('room', 0x116, 5, 4)],
    (1, '115'): [('room', 0x115, 3, 5)],
    (1, '113'): [('room', 0x113, 2, 2)],
    (1, '114'): [('room', 0x114, 5, 3)],
    (1, '112'): [('room', 0x112, 6, 5)],
    (1, 'halle_nord'): [('main', 0x107, 4, 3), ('pit', 0x108, 4, 5), ('walk', 0x108, 7, 1)],
    (1, '109'): [('walk', 0x109, 2, 2), ('east', 0x109, 7, 4)],
    (1, '10D'): [('main', 0x10D, 2, 2), ('main', 0x10D, 5, 4)],
    (1, '10E'): [('room', 0x10E, 2, 4)],
    (1, '10F'): [('top', 0x10F, 2, 2), ('bottom', 0x10F, 6, 4)],
    (1, '10C'): [('room', 0x10C, 5, 4)],
    (1, '104'): [('main', 0x104, 4, 3), ('south', 0x104, 5, 6)],
    (1, '105'): [('room', 0x105, 5, 5)],
    (1, '103'): [('door', 0x103, 5, 3)],
    (1, '11D'): [('room', 0x11D, 4, 4)],
    (1, '11C'): [('room', 0x11C, 4, 2)],
    (1, '101'): [('room', 0x101, 4, 5)],
    (1, '110'): [('west', 0x110, 2, 5)],
    (1, '10A'): [('room', 0x10A, 5, 4)],
    (2, '120'): [('a1', 0x120, 6, 3)],
    (2, '121'): [('a1', 0x121, 4, 4)],
    (2, '123'): [('a4', 0x123, 2, 6), ('a2', 0x123, 5, 2)],
    (2, '124'): [('a1', 0x124, 7, 5)],
    (2, '125'): [('a2', 0x125, 3, 3)],
    (2, '126'): [('a1', 0x126, 7, 5)],
    (2, '127'): [('a1', 0x127, 5, 2)],
    (2, '129'): [('a2', 0x129, 1, 5), ('a1', 0x129, 8, 2)],
    (2, '12C'): [('a1', 0x12C, 2, 5)],
    (2, '12E'): [('a2', 0x12E, 5, 5)],
    (2, '12F'): [('a1', 0x12F, 6, 4)],
    (2, '130'): [('a1', 0x130, 5, 2)],
    (2, '131'): [('a1', 0x131, 7, 4)],
    (2, '132'): [('a1', 0x132, 5, 5)],
    (2, '133'): [('a1', 0x133, 4, 4)],
    (2, '134'): [('a2', 0x134, 2, 4), ('a1', 0x134, 5, 5)],
    (2, '135'): [('a1', 0x135, 7, 4)],
    (2, '137'): [('a1', 0x137, 5, 2)],
    (2, '138'): [('a1', 0x138, 6, 2)],
    (3, '140'): [('a1', 0x140, 3, 5)],
    (3, '141'): [('a1', 0x141, 2, 3)],
    (3, '142'): [('a1', 0x142, 7, 3)],
    (3, '143'): [('a1', 0x143, 5, 4)],
    (3, '144'): [('a1', 0x144, 4, 4), ('a3', 0x144, 8, 4)],
    (3, '146'): [('a2', 0x146, 2, 2)],
    (3, '147'): [('a1', 0x147, 5, 3)],
    (3, '148'): [('a1', 0x148, 5, 4)],
    (3, '149'): [('a2', 0x149, 6, 5)],
    (3, '14A'): [('a2', 0x14A, 5, 4)],
    (3, '14B'): [('a1', 0x14B, 2, 4)],
    (3, '14C'): [('a3', 0x14C, 1, 4), ('a2', 0x14C, 6, 3)],
    (3, '14D'): [('a1', 0x14D, 7, 5)],
    (3, '14E'): [('a1', 0x14E, 1, 5), ('a2', 0x14E, 7, 4)],
    (3, '14F'): [('a2', 0x14F, 5, 5)],
    (3, '150'): [('a1', 0x150, 1, 4)],
    (3, '151'): [('a1', 0x151, 6, 4)],
    (3, '153'): [('a1', 0x153, 6, 4)],
    (3, '154'): [('a1', 0x154, 7, 5)],
    (3, '155'): [('a2', 0x155, 8, 4)],
    (3, '156'): [('a1', 0x156, 4, 3)],
    (3, '157'): [('a1', 0x157, 1, 4)],
    (3, '158'): [('a1', 0x158, 5, 2)],
    (3, '15C'): [('a2', 0x15C, 6, 4)],
    (4, '160'): [('a1', 0x160, 7, 4)],
    (4, '163'): [('a1', 0x163, 5, 2)],
    (4, '168'): [('a1', 0x168, 2, 4)],
    (4, '169'): [('a1', 0x169, 5, 2)],
    (4, '16A'): [('a1', 0x16A, 7, 2), ('a3', 0x16A, 7, 6)],
    (4, '16D'): [('a1', 0x16D, 7, 5)],
    (4, '16E'): [('a4', 0x16E, 1, 4)],
    (4, '16F'): [('a1', 0x16F, 3, 6)],
    (4, '170'): [('a2', 0x170, 5, 1), ('a4', 0x170, 6, 6)],
    (4, '171'): [('a1', 0x171, 2, 3)],
    (4, '172'): [('a2', 0x172, 2, 5)],
    (4, '175'): [('a1', 0x175, 6, 1)],
    (4, '176'): [('a1', 0x176, 2, 2)],
    (4, '178'): [('a2', 0x178, 7, 4)],
    (5, '181'): [('a1', 0x181, 7, 2)],
    (5, '187'): [('a2', 0x187, 3, 5), ('a1', 0x187, 6, 4)],
    (5, '188'): [('a1', 0x188, 3, 5)],
    (5, '18A'): [('a1', 0x18A, 5, 4)],
    (5, '18B'): [('a1', 0x18B, 5, 1), ('a2', 0x18B, 4, 5)],
    (5, '18C'): [('a4', 0x18C, 5, 6)],
    (5, '18E'): [('a1', 0x18E, 4, 2), ('a2', 0x18E, 7, 2)],
    (5, '18F'): [('a3', 0x18F, 2, 6)],
    (5, '190'): [('a1', 0x190, 5, 5)],
    (5, '191'): [('a2', 0x191, 2, 4), ('a4', 0x191, 4, 5), ('a1', 0x191, 4, 2), ('a4', 0x191, 6, 4)],
    (5, '194'): [('a1', 0x194, 6, 2), ('a2', 0x194, 7, 5)],
    (5, '196'): [('a1', 0x196, 5, 5)],
    (5, '197'): [('a1', 0x197, 3, 3)],
    (5, '198'): [('a1', 0x198, 1, 6)],
    (5, '199'): [('a1', 0x199, 4, 5)],
    (5, '19A'): [('a1', 0x19A, 4, 2)],
    (5, '19B'): [('a1', 0x19B, 7, 3)],
    (5, '19C'): [('a1', 0x19C, 7, 2)],
    (5, '19D'): [('a1', 0x19D, 3, 2), ('a1', 0x19D, 7, 4)],
    (5, '19E'): [('a1', 0x19E, 2, 3)],
    (5, '19F'): [('a1', 0x19F, 2, 5), ('a1', 0x19F, 7, 5)],
    (5, '1A0'): [('a3', 0x1A0, 7, 5)],
    (6, '1B0'): [('a3', 0x1B0, 5, 6)],
    (6, '1B1'): [('a3', 0x1B1, 7, 6)],
    (6, '1B2'): [('a1', 0x1B2, 1, 2), ('a3', 0x1B2, 5, 4), ('a4', 0x1B2, 7, 4)],
    (6, '1B3'): [('a1', 0x1B3, 4, 4), ('a1', 0x1B3, 8, 5)],
    (6, '1B7'): [('a6', 0x1B7, 3, 6), ('a1', 0x1B7, 5, 2)],
    (6, '1B8'): [('a1', 0x1B8, 4, 5)],
    (6, '1B9'): [('a1', 0x1B9, 4, 2), ('a3', 0x1B9, 4, 5)],
    (6, '1BB'): [('a2', 0x1BB, 5, 2)],
    (6, '1BD'): [('a1', 0x1BD, 5, 4)],
    (6, '1BE'): [('a1', 0x1BE, 1, 5)],
    (6, '1BF'): [('a1', 0x1BF, 3, 4)],
    (6, '1C0'): [('a1', 0x1C0, 2, 2), ('a2', 0x1C0, 8, 3)],
    (6, '1C1'): [('a4', 0x1C1, 2, 5), ('a1', 0x1C1, 7, 5)],
    (6, '1C2'): [('a1', 0x1C2, 7, 4)],
    (6, '1C3'): [('a2', 0x1C3, 5, 4)],
    (6, '1C7'): [('a1', 0x1C7, 6, 5)],
    (6, '1C9'): [('a1', 0x1C9, 5, 2), ('a2', 0x1C9, 2, 6)],
    (6, '1CA'): [('a1', 0x1CA, 7, 3)],
    (6, '1CB'): [('a3', 0x1CB, 2, 5), ('a1', 0x1CB, 6, 1)],
    (6, '1CC'): [('a1', 0x1CC, 5, 5)],
    (6, '1CD'): [('a1', 0x1CD, 5, 2)],
    (6, '1CF'): [('a1', 0x1CF, 2, 4)],
    (6, '1D0'): [('a1', 0x1D0, 5, 3)],
    (6, '1D1'): [('a1', 0x1D1, 4, 5)],
    (6, '1D2'): [('a1', 0x1D2, 7, 2)],
    (6, '1D3'): [('a1', 0x1D3, 4, 5)],
    (6, '1D5'): [('a3', 0x1D5, 2, 3), ('a4', 0x1D5, 7, 3)],
    (6, '1D6'): [('a1', 0x1D6, 5, 4)],
    (6, '1D7'): [('a1', 0x1D7, 4, 2), ('a2', 0x1D7, 8, 4)],
    (7, '201'): [('e1', 0x201, 1, 4), ('e3', 0x201, 5, 1), ('e2', 0x201, 5, 3), ('e2', 0x201, 6, 6)],
    (7, '202'): [('e3', 0x202, 5, 1), ('e2', 0x202, 6, 4)],
    (7, '203'): [('e1', 0x203, 5, 1), ('e3', 0x203, 5, 4)],
    (7, '204'): [('e4', 0x204, 5, 1), ('e1', 0x204, 5, 5), ('e3', 0x204, 8, 4)],
    (7, '205'): [('e1', 0x205, 1, 4), ('e4', 0x205, 5, 4), ('e6', 0x205, 7, 4)],
    (7, '207'): [('e6', 0x207, 7, 3)],
    (7, '208'): [('e3', 0x208, 8, 4)],
    (7, '209'): [('e1', 0x209, 1, 4), ('e2', 0x209, 7, 3), ('e4', 0x209, 5, 6)],
    (7, '20A'): [('e6', 0x20A, 5, 4)],
    (7, '20C'): [('e2', 0x20C, 2, 4), ('e3', 0x20C, 5, 4), ('e1', 0x20C, 8, 4)],
    (7, '20D'): [('e1', 0x20D, 2, 6), ('e2', 0x20D, 4, 3)],
    (7, '20F'): [('e1', 0x20F, 7, 2)],
    (7, '210'): [('e1', 0x210, 2, 3), ('e3', 0x210, 8, 5)],
    (7, '211'): [('e1', 0x211, 5, 4)],
    (7, '212'): [('e1', 0x212, 4, 5)],
    (7, '214'): [('e3', 0x214, 4, 5), ('e5', 0x214, 8, 4)],
    (7, '215'): [('e1', 0x215, 6, 3)],
    (7, '217'): [('e1', 0x217, 7, 3)],
    (7, '218'): [('e1', 0x218, 2, 4), ('e3', 0x218, 6, 5)],
    (7, '219'): [('e1', 0x219, 2, 2), ('e3', 0x219, 5, 3)],
    (7, '21A'): [('e4', 0x21A, 1, 4), ('e1', 0x21A, 6, 2)],
    (7, '21B'): [('e1', 0x21B, 5, 4)],
    (7, '21C'): [('e1', 0x21C, 2, 2), ('e3', 0x21C, 4, 4)],
    (7, '21D'): [('e1', 0x21D, 5, 3)],
    (8, '231'): [('a1', 0x231, 6, 4)],
    (8, '232'): [('a1', 0x232, 1, 4)],
    (8, '235'): [('a2', 0x235, 5, 4)],
    (8, '237'): [('a3', 0x237, 7, 6)],
    (8, '238'): [('a1', 0x238, 1, 5), ('a2', 0x238, 8, 5)],
    (8, '239'): [('a1', 0x239, 2, 5), ('a2', 0x239, 8, 4)],
    (8, '23A'): [('a3', 0x23A, 5, 4)],
    (8, '23B'): [('a2', 0x23B, 1, 5), ('a2', 0x23B, 8, 4)],
    (8, '23C'): [('a1', 0x23C, 1, 4), ('a3', 0x23C, 7, 2)],
    (8, '23D'): [('a4', 0x23D, 4, 4)],
    (8, '23E'): [('a2', 0x23E, 3, 2)],
    (8, '240'): [('a1', 0x240, 5, 5)],
    (8, '241'): [('a1', 0x241, 4, 4)],
    (8, '242'): [('a1', 0x242, 3, 5)],
    (8, '243'): [('a2', 0x243, 7, 4)],
    (8, '244'): [('a2', 0x244, 7, 5)],
    (8, '246'): [('a1', 0x246, 4, 1), ('a2', 0x246, 5, 4)],
    (8, '247'): [('a1', 0x247, 3, 2), ('a2', 0x247, 7, 4)],
    (8, '248'): [('a1', 0x248, 4, 3), ('a2', 0x248, 2, 5)],
    (8, '249'): [('a1', 0x249, 2, 2), ('a3', 0x249, 6, 4)],
    (8, '24A'): [('a1', 0x24A, 6, 5), ('a2', 0x24A, 2, 5)],
    (8, '24B'): [('a1', 0x24B, 7, 2)],
    (8, '24C'): [('a1', 0x24C, 6, 3)],
    (8, '24D'): [('a4', 0x24D, 3, 5), ('a1', 0x24D, 5, 1), ('a3', 0x24D, 7, 4)],
    (8, '24F'): [('a4', 0x24F, 5, 6), ('a1', 0x24F, 7, 2)],
    (8, '250'): [('a8', 0x250, 2, 6)],
    (8, '251'): [('a2', 0x251, 6, 3)],
    (8, '252'): [('a1', 0x252, 7, 5)],
    (8, '253'): [('a1', 0x253, 2, 2)],
    (8, '254'): [('a1', 0x254, 5, 4)],
    (8, '255'): [('a1', 0x255, 2, 3)],
    (8, '256'): [('a1', 0x256, 6, 2)],
    (8, '257'): [('a2', 0x257, 5, 5), ('a1', 0x257, 5, 2)],
    (8, '258'): [('a3', 0x258, 7, 5)],
    (8, '259'): [('a3', 0x259, 2, 4), ('a4', 0x259, 7, 4)],
    (8, '25A'): [('a2', 0x25A, 2, 6), ('a1', 0x25A, 7, 2)],
    (8, '25B'): [('a1', 0x25B, 5, 4)],
    (8, '25C'): [('a1', 0x25C, 6, 5)],
    (8, '25E'): [('a1', 0x25E, 7, 4)],
    (0, '302'): [('a2', 0x302, 7, 4)],
    (0, '304'): [('a2', 0x304, 8, 4)],
    (0, '305'): [('a1', 0x305, 5, 4)],
    (0, '306'): [('a1', 0x306, 6, 2)],
    (0, '307'): [('a1', 0x307, 7, 4)],
    (0, '308'): [('a1', 0x308, 5, 4)],
    (0, '309'): [('a1', 0x309, 5, 4)],
    (0, '30A'): [('a1', 0x30A, 5, 3)],
    (0, '30B'): [('a1', 0x30B, 6, 3)],
    (0, '30D'): [('a1', 0x30D, 5, 3)],
    (0, '30E'): [('a1', 0x30E, 5, 4)],
    (0, '30F'): [('a1', 0x30F, 5, 4)],
    (0, '310'): [('a1', 0x310, 5, 3)],
    (0, '311'): [('a1', 0x311, 6, 3)],
    (0, '313'): [('a1', 0x313, 5, 4)],
    (0, '314'): [('a1', 0x314, 5, 4)],
    (0, '315'): [('a1', 0x315, 6, 4)],
}


def _is_hole(area):
    return area.startswith("loch")


def _copy(src):
    return SimpleNamespace(**{k: v for k, v in vars(src).items() if not k.startswith("_")})


def split_sources(sources, connector):
    """Kopie der Dungeon-Daten: D7 ohne feste Loch-Verbindungen, 213 und 21B mit einem Bereich je Loch. connector: D1 ohne den Weg vom
    Verbinder in den Vorraum 10B."""
    out = dict(sources)
    if connector:
        d1 = out[1] = _copy(sources[1])
        u = d1.UNITS["bossweg"]
        d1.UNITS = {**d1.UNITS, "bossweg": dict(u, inner=[e for e in u["inner"] if e[:2] != ("basement", "fourblade")])}
    src = sources[7]
    data = _copy(src)
    data.FIXED_LINKS = [fl for fl in src.FIXED_LINKS if not _is_hole(fl[0][1])]
    data.HOME_EXTRA = HOME
    data.UNITS = dict(src.UNITS)
    for un in ("213", "21B"):   # in beiden kommt man von jedem Eingang frei zu allen Löchern
        u = data.UNITS[un]
        names = [a for _, _, areas in HOLES[un] for a in areas]
        data.UNITS[un] = dict(u, areas=[a for a in u["areas"] if not _is_hole(a)] + names,
                              inner=[e for e in u["inner"] if not _is_hole(e[1])] + [("e1", a, None, False) for a in names])
    out[7] = data
    return out


class Hole:
    def __init__(self, unit, name, tiles, areas):
        self.unit, self.name, self.tiles, self.areas = unit, name, tiles, areas
        self.room = int(unit, 16)
        self.target = None   # (Einheit, Bereich, Raum, Spalte, Reihe)

    @property
    def id(self):
        return self.unit + "." + self.name


def assign(rnd, dungeon, names, units, gname):
    """Jedem Loch in diesem Dungeon einen Landespot geben, möglichst jedes Mal in einem anderen Raum.
    names: Einheiten im Dungeon. Ergebnis: Liste von Hole"""
    present = set(names)
    holes = [Hole(un, *h) for un in sorted(HOLES) if un in present for h in HOLES[un]]
    if not holes:
        return []
    rooms = {}   # Raum -> Landespots
    for (src, un), spots in SPOTS.items():
        n = gname(src, un)
        if n in present:
            for area, room, x, y in spots:
                rooms.setdefault(room, []).append((n, area, room, x, y))
    order = []
    for hole in holes:
        opts = [r for r in order if r != hole.room]
        if not opts:   # alle Räume einmal vergeben: von vorn
            order = sorted(rooms)
            rnd.shuffle(order)
            opts = [r for r in order if r != hole.room]
        order.remove(opts[0])
        hole.target = rnd.choice(rooms[opts[0]])
    return holes


def links(holes):
    return [((h.unit, a), h.target[:2], None, False) for h in holes for a in h.areas]


# ---------- ROM ----------
TABLE_BANK = 0x37
TABLE_START = 0x3C00   # $7C00, hinter der Tür-Tabelle (patches/doorShuffle.py)
TABLE_SIZE = 0x200    # bis $7DFF, danach Umrechnungen für die Ankunft (CLASS_START in patches/doorShuffle.py)


def pixel(x, y):
    """Link-Position (Pixel) auf der Mitte einer Kachel, wie das Spiel sie beim Sturz setzt"""
    return x * 16 + 8, y * 16 + 16


def apply(rom, layouts):
    """Tabelle schreiben und den Sturz umlenken (02:5136). Einträge zu 6 Bytes: Karte, Raum, Kachel (Reihe/Spalte, $FF = alle),
    Zielraum, X, Y (Y < $20: Seitenansicht). Ende mit $80."""
    from roomEditor import RoomEditor
    from assembler import ASM
    table = bytearray()
    for nr, lay in sorted(layouts.items()):
        data = lay.data
        slots = lay.full.slots if getattr(lay, "full", None) is not None else {}
        first = {}
        for hole in getattr(data, "HOLES", ()):
            _, _, room, x, y = hole.target
            px, py = pixel(x, y)
            first.setdefault(hole.room, (room, px, py))
            for tile in ([0xFF] if hole.tiles is None else [ty << 4 | tx for tx, ty in hole.tiles]):
                table += bytes([getattr(data, "MAP_ID", data.DUNGEON), slots.get(hole.room, hole.room) & 0xFF, tile,
                                slots.get(room, room) & 0xFF, px, py])
        if getattr(data, "STAIR_HOLE", False) and "21A" in data.UNITS and not any(h.unit == "21A" for h in getattr(data, "HOLES", ())):
            table += _stair_hole(data, slots)
        if getattr(data, "BOSS_HOLES", False):   # Y < $20: Seitenansicht, oben hineinfallen
            table += bytes([data.DUNGEON, slots.get(0x106, 0x106) & 0xFF, 0xFF, slots.get(0x11A, 0x11A) & 0xFF, 40, 19])
        # Warp des Raums selbst: zeigt sonst auf den alten Raum darunter, der jetzt woanders liegen kann.
        # Nicht bei 21A: dort gehört der Warp zur Treppe.
        for room, (target, px, py) in first.items():
            if room == 0x21A:
                continue
            re = RoomEditor(rom, room)
            warps = re.getWarps()
            assert len(warps) == 1, "Raum %03X: ein Warp erwartet" % room
            # Karte passend zur Raumgruppe der Original-Nummer; die echte Karte setzt patches/roomMix.py (apply_plan)
            warps[0].map_nr = {1: 0x00, 2: 0x06, 3: 0xFF}[target >> 8]
            warps[0].room, warps[0].target_x, warps[0].target_y = target, px, py
            re.store(rom)
    if not table:
        return
    table += b"\x80"
    bank = rom.banks[TABLE_BANK]
    assert len(table) <= TABLE_SIZE and not any(bank[TABLE_START:TABLE_START + TABLE_SIZE]), "kein Platz für die Loch-Tabelle"
    bank[TABLE_START:TABLE_START + len(table)] = table
    # Sturz durch ein Loch mit Warp: "ld a, [wWarp0MapCategory] / cp $02 / jr nz, .jr_5145". Danach weiter bei
    # "call ClearLinkPositionIncrement", alles dazwischen macht DropdownFall.
    rom.patch(0x02, 0x1136, "FA01D4FE022008", ASM("ld a, $22\nrst 8\njp $515F"), fill_nop=True)
    # Raum 213: Löcher einer Gruppe hängen sichtbar zusammen (FlyingTileHole). Diese Stelle nutzt nur der Plattenraum 213.
    rom.patch(0x04, 0x1615, "1103563E1D180C", ASM("ld a, $24\nrst 8\njp $562A"), fill_nop=True)


STAIR_HOLE = ("20C", "e1", 0x20C, 8, 4)


def _stair_hole(data, slots):
    """D7 21A: Loch und Treppe teilen sich im Original einen Warp. Führt die Treppe jetzt woanders hin, fällt man weiter nach 20C."""
    _, _, room, x, y = STAIR_HOLE
    return bytes([data.DUNGEON, slots.get(0x21A, 0x21A) & 0xFF, 0xFF, slots.get(room, room) & 0xFF, *pixel(x, y)])


def in_rom(rom):
    """Löcher gemischt? Nur für Basic. Der Eintrag für das Loch in 21A kann allein stehen (_stair_hole)."""
    if rom.banks[0x02][0x1136] == 0xFA:
        return False
    bank, i = rom.banks[TABLE_BANK], TABLE_START
    while bank[i] != 0x80:
        if (bank[i], bank[i + 1]) != (6, 0x1A):
            return True
        i += 6
    return False


def from_rom(rom):
    """Löcher von D7 aus der Loch-Tabelle einer fertigen Basic-ROM zurücklesen (Liste von Hole)"""
    bank, i, table = rom.banks[TABLE_BANK], TABLE_START, {}
    while bank[i] != 0x80:
        if bank[i] == 6:
            table[0x200 | bank[i + 1], bank[i + 2]] = tuple(bank[i + 3:i + 6])
        i += 6
    spots = {(room & 0xFF,) + pixel(x, y): (un, area, room, x, y) for (src, un), spots in SPOTS.items() if src == 7 for area, room, x, y in spots}
    holes = [Hole(un, *h) for un in sorted(HOLES) for h in HOLES[un]]
    for hole in holes:
        x, y = hole.tiles[0] if hole.tiles else (0xF, 0xF)
        hole.target = spots[table[hole.room, y << 4 | x]]
    return holes


def lines(nr, lay, dungeon_name):
    """Zeilen für das Spoiler-Log"""
    out = []
    for h in getattr(lay.data, "HOLES", ()):
        where = "any hole" if h.tiles is None else "hole at column %d, row %d" % h.tiles[0]
        out.append("Hole: %s %03X (%s) -> %03X" % (dungeon_name, h.room, where, h.target[2]))
    return out
