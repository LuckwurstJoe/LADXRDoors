"""Overworld Shuffle: Die Bildschirmränder der Oberwelt führen in andere Bildschirme ("Wild", für "Grid" siehe grid.py).

Hin- und Rückweg gehören zusammen, rechts trifft immer auf links, unten auf oben, Land auf Land und Wasser auf Wasser.
Alle gemischten Raumteile hängen zusammen: Von jedem kommt man (mit allen Items) in jeden anderen und wieder zurück, ohne Höhlen.
Ob das auch mit den Regeln der Logik geht (Sprungweite, Fanghaken usw.), prüft generate_solvable.
"""
from .data import CONNECTIONS, DROPS
from . import grid
from .grid import together, usable


class LayoutError(Exception):
    pass


class OverworldLayout:
    """links: Liste (Verbindung i, Verbindung j): Seite a von CONNECTIONS[i] führt zu Seite b von CONNECTIONS[j]
    grid: nur bei Grid, Feld der Karte -> Raum"""
    def __init__(self, links, grid=None):
        self.links = links
        self.grid = grid

    def keeps(self, connection):
        """Führt diese Verbindung weiter dahin, wohin sie im Original führt?"""
        if self.grid:
            return together(connection[0], connection[4])
        return not connection[10]

    def falls_into(self, room):
        """Raum, in dem ein Sprung über den unteren Bildrand endet, None = gesperrt"""
        if room >= 0xF0 or self.grid and not together(room, room + 16):
            return None
        return room + 16

    def closed(self):
        """Grid: gesperrte Ausgänge [(Raum, Seite, Nummer der Verbindung)]"""
        used_a, used_b = {i for i, _ in self.links}, {j for _, j in self.links}
        result = []
        for i, c in enumerate(CONNECTIONS):
            if usable(c):
                if i not in used_a:
                    result.append((c[0], c[1], i))
                if i not in used_b:
                    result.append((c[4], {"R": "L", "U": "O"}[c[1]], i))
        return sorted(result)

    def describe(self):
        """Zeilen für das Spoiler-Log. Ausgang: Raum, Seite, Lage auf der Seite (Kachel ab 1, von links oder oben)"""
        opposite = {"R": "L", "U": "O"}
        side = {"R": "right", "L": "left", "O": "top", "U": "bottom"}
        lines = []
        if self.grid:
            for row in range(16):
                lines.append("Overworld: row %2d: %s" % (row + 1, " ".join("%02X" % room for room in self.grid[row * 16:row * 16 + 16])))
            for room, s, i in self.closed():
                c = CONNECTIONS[i]
                lines.append("Overworld: %02X %s %d closed" % (room, side[s], c[6 if s in "RU" else 7][0] + 1))
            return lines
        for i, j in self.links:
            a, b = CONNECTIONS[i], CONNECTIONS[j]
            lines.append("Overworld: %02X %s %d <-> %02X %s %d" % (a[0], side[a[1]], a[6][0] + 1, b[4], side[opposite[b[1]]], b[7][0] + 1))
        return lines


_POOL = [i for i, c in enumerate(CONNECTIONS) if c[10]]


def _nodes():
    index = {}
    for i in _POOL:
        c = CONNECTIONS[i]
        for n in ((c[0], c[8]), (c[4], c[9])):
            index.setdefault(n, len(index))
    return index


def _fixed_arcs(index):
    """Wege, die nicht gemischt werden (Kanten, feste Übergänge), auf die gemischten Raumteile zusammengefasst"""
    nxt = {}
    for a, b in DROPS:
        nxt.setdefault(a, set()).add(b)
    for c in CONNECTIONS:
        if not c[10]:
            a, b = (c[0], c[8]), (c[4], c[9])
            nxt.setdefault(a, set()).add(b)
            nxt.setdefault(b, set()).add(a)
    arcs = [set() for _ in index]
    for n, k in index.items():
        seen, todo = {n}, [n]
        while todo:
            for m in nxt.get(todo.pop(), ()):
                if m not in seen:
                    seen.add(m)
                    if m in index:
                        arcs[k].add(index[m])
                    else:
                        todo.append(m)
    return arcs


def _missing(ends_a, ends_b, target, arcs, back, count):
    """Anzahl Raumteile, die nicht in beide Richtungen mit dem größten Teil verbunden sind"""
    both = [[] for _ in range(count)]
    for i, j in target.items():
        a, b = ends_a[i], ends_b[j]
        both[a].append(b)
        both[b].append(a)

    def reach(start, extra):
        seen = bytearray(count)
        seen[start] = 1
        todo = [start]
        while todo:
            n = todo.pop()
            for m in both[n]:
                if not seen[m]:
                    seen[m] = 1
                    todo.append(m)
            for m in extra[n]:
                if not seen[m]:
                    seen[m] = 1
                    todo.append(m)
        return seen
    start = ends_a[_POOL[len(_POOL) // 2]]
    fwd, bwd = reach(start, arcs), reach(start, back)
    return sum(1 for f, b in zip(fwd, bwd) if not (f and b))


def generate(rnd):
    index = _nodes()
    arcs = _fixed_arcs(index)
    back = [set() for _ in index]
    for a, targets in enumerate(arcs):
        for b in targets:
            back[b].add(a)
    ends_a = {i: index[CONNECTIONS[i][0], CONNECTIONS[i][8]] for i in _POOL}
    ends_b = {i: index[CONNECTIONS[i][4], CONNECTIONS[i][9]] for i in _POOL}
    groups = {}
    for i in _POOL:
        groups.setdefault((CONNECTIONS[i][1], CONNECTIONS[i][5]), []).append(i)
    target = {}
    for key in sorted(groups):
        other = list(groups[key])
        rnd.shuffle(other)
        target.update(zip(groups[key], other))
    pools = [groups[key] for key in sorted(groups) for _ in groups[key]]   # große Gruppen öfter
    missing = _missing(ends_a, ends_b, target, arcs, back, len(index))
    for _ in range(40000):
        if not missing:
            return OverworldLayout(sorted(target.items()))
        i, j = rnd.sample(rnd.choice(pools), 2)
        target[i], target[j] = target[j], target[i]
        new = _missing(ends_a, ends_b, target, arcs, back, len(index))
        if new <= missing:
            missing = new
        else:
            target[i], target[j] = target[j], target[i]
    raise LayoutError("Overworld shuffle: %d parts of the overworld stay disconnected" % missing)


def _explore(settings, world_setup):
    """Logik mit allen Items des Seeds ablaufen: (Logik, erreichbare Orte)"""
    import logic.main
    import explorer
    import itempool
    import random
    log = logic.main.Logic(settings, world_setup=world_setup)
    for ii in log.iteminfo_list:
        if len(ii.OPTIONS) == 1:   # Ereignisse (Schalter, besiegte Gegner)
            ii.item = ii.OPTIONS[0]
    e = explorer.Explorer()
    for item, count in itempool.ItemPool(log, settings, random.Random(0), False).toDict().items():
        e.addItem(item, count)
    e.visit(log.start)
    return log, set(e.getAccessableLocations())


def _unreachable_checks(settings, world_setup):
    """Checks, die selbst mit allen Items nicht erreichbar sind"""
    log, found = _explore(settings, world_setup)
    # Ganz abgetrennte Checks stehen nicht in den Listen (sie werden vom Start aus gesammelt): mit der Oberwelt des Originals vergleichen
    layout, world_setup.overworld_layout = world_setup.overworld_layout, None
    original, original_found = _explore(settings, world_setup)
    world_setup.overworld_layout = layout
    expected = sorted(ii.nameId for ii in original.iteminfo_list)
    for ii in log.iteminfo_list:
        if ii.nameId in expected:
            expected.remove(ii.nameId)
    # Ereignisse, die auch im Original nie gehen, zählen nicht: Ohne Bumerang im Seed (Boomerang trade "Normal") ist das ein Schalter in D7
    never = [loc for loc in original.location_list if loc not in original_found and loc.items and all(len(ii.OPTIONS) == 1 for ii in loc.items)]
    never_ids = {ii.nameId for loc in never for ii in loc.items}
    never_names = {loc.friendlyName() for loc in never}
    return expected + [ii.nameId for ii in log.iteminfo_list if ii.location not in found and ii.nameId not in never_ids] \
        + [loc.friendlyName() for loc in log.location_list if loc not in found and loc.friendlyName() not in never_names]   # verlangt die Item-Verteilung auch


def generate_solvable(rnd, settings, world_setup):
    """Würfelt, bis mit allen Items jeder Check erreichbar ist. Liegt es an den Eingängen (Entrance Randomizer), würfelt der Aufrufer neu."""
    for _ in range(5):
        if settings.overworldshuffle == "grid":
            links_grid = grid.generate(rnd)
            world_setup.overworld_layout = OverworldLayout(links_grid[1], links_grid[0])
        else:
            world_setup.overworld_layout = generate(rnd)
        missing = _unreachable_checks(settings, world_setup)
        if not missing:
            return world_setup.overworld_layout
    raise LayoutError("Overworld shuffle: no layout where everything can be reached (%s)" % ", ".join(missing[:5]))
