"""Overworld Shuffle "Grid": Die Bildschirme der Oberwelt liegen neu auf der 16x16-Karte, jeder Rand führt zum Nachbarn dort.

Gegenüberliegende Ausgänge gleicher Art (Land, Wasser) gehören der Reihe nach zusammen. Hat ein Ausgang drüben kein Gegenstück, ist er
gesperrt, ebenso am Rand der Karte. Der Würfler sucht erst nach passenden Rändern, dann danach, dass alle Raumteile zusammenhängen (hin und
zurück, ohne Höhlen). Gezählt werden Schritte und nicht die Zeit, damit ein Seed überall dieselbe Karte ergibt.
"""
import math
from .data import CONNECTIONS, DROPS, PLACES

OUTSIDE = 256
OPPOSITE = {"R": "L", "U": "O"}
SIDES = "RLOU"

# Bleiben am Stück, innen alles wie im Original
TOGETHER = (
    (0x48, 0x49, 0x4A, 0x58, 0x59, 0x5A, 0x68, 0x69, 0x6A, 0x78, 0x79, 0x7A),                  # Schloss Kanalet
    (0x3C, 0x3D, 0x3E, 0x3F) + tuple(y * 16 + x for y in range(4, 8) for x in range(12, 16)) + (0x8F,),   # Fluss mit Strömung, Floßfahrt, Ziel
    (0xB4, 0xC4, 0xC5, 0xD4, 0xD5),                                                            # Schilder-Labyrinth
    (0xC6, 0xC7, 0xD6, 0xD7),                                                                  # Löcher-Labyrinth bei Richard
    (0x00, 0x01, 0x02),                                                                        # Dach von D8
    (0x1B, 0x2B),                                                                              # Wasserfall über dem Eingang von D4
)
GROUP = list(range(256))
for _block in TOGETHER:
    for _room in _block:
        GROUP[_room] = _block[0]
_SINGLE = [room for room in range(256) if all(room not in block for block in TOGETHER)]
_SINGLE_SET = set(_SINGLE)
_RIVER = {0x2E, 0x2F}
_CLIFF = {(0x11, "R", 6), (0x12, "R", 6)}
# Wege zwischen Teilen eines Raums, die erst im Spiel aufgehen: Tor von Kanalet, Tauchstelle vor D5, Fanghaken über den Fluss, Affenbrücke
_SPECIAL = (((0x79, 0), (0x79, 3)), ((0x79, 3), (0x79, 0)), ((0xD9, 0), (0xD9, 1)), ((0xD9, 1), (0xD9, 0)),
            ((0xFA, 0), (0xFA, 1)), ((0xFA, 1), (0xFA, 0)), ((0x7B, 2), (0x7B, 1)))


def together(a, b):
    return GROUP[a] == GROUP[b]


def usable(connection):
    """Verbindung, deren beide Enden in Grid Ausgänge sind (die übrigen festen sind unerreichbare Kanten oder das Meer am Kartenrand)"""
    if not connection[6] or together(connection[0], connection[4]):
        return False
    # Fester Weg im Original, in Grid aber nötig: Fluss über der Floßfahrt, Klippe vor der Feuerhöhle (sonst hätte 13 keinen Ausgang)
    return bool(connection[10]) or connection[0] in _RIVER or connection[:3] in _CLIFF


class _Tables:
    """Einmal ausgerechnet: Ausgänge je Raum und Seite, Kosten je Raumpaar, Raumteile"""
    def __init__(self):
        index = {}
        for c in CONNECTIONS:
            if c[10] or usable(c):
                for part in ((c[0], c[8]), (c[4], c[9])):
                    index.setdefault(part, len(index))
        self.needed = len(index)   # diese Teile müssen zusammenhängen
        for c in CONNECTIONS:
            if c[6]:
                for part in ((c[0], c[8]), (c[4], c[9])):
                    index.setdefault(part, len(index))
        for a, b in tuple(DROPS) + _SPECIAL:
            index.setdefault(a, len(index))
            index.setdefault(b, len(index))
        for part in PLACES:
            index.setdefault(part, len(index))
        self.count = len(index)
        places = set(PLACES)
        self.place = [part in places for part in index]
        self.room_of = [0] * len(index)
        for (room, _), n in index.items():
            self.room_of[n] = room
        self.forward = [[] for _ in index]
        self.backward = [[] for _ in index]
        # Raum, Seite -> [Land, Wasser] -> [(Teil, Nummer der Verbindung)], nach Lage sortiert
        self.ends = {(room, side): ([], []) for room in range(257) for side in SIDES}
        self.total = 0
        for i, c in enumerate(CONNECTIONS):
            a, b = index.get((c[0], c[8])), index.get((c[4], c[9]))
            if usable(c):
                kind = 0 if c[5] == "L" else 1
                self.ends[c[0], c[1]][kind].append((c[2], a, i))
                self.ends[c[4], OPPOSITE[c[1]]][kind].append((c[2], b, i))
                self.total += 2
            elif c[6] and together(c[0], c[4]):
                self._arc(a, b)
                self._arc(b, a)
        for a, b in tuple(DROPS) + _SPECIAL:
            if together(a[0], b[0]):
                self._arc(index[a], index[b])
        self.family = []   # Teil -> alle Teile, zu denen feste Übergänge führen
        # Auch Teile, die nur über feste Übergänge zu einem Ort führen, sind nötig (Burggraben -> Herzteil in 78)
        for n in range(self.needed):
            todo, seen = [n], {n}
            for m in todo:
                self.place[n] = self.place[n] or self.place[m]
                for k in self.forward[m]:
                    if k not in seen:
                        seen.add(k)
                        todo.append(k)
            self.family.append(todo)
        for lists in self.ends.values():
            for ends in lists:
                ends.sort()
                ends[:] = [(part, i) for _, part, i in ends]
        # Teil -> Ausgänge (Raum, Seite, Art) seiner Familie, und umgekehrt die einzelnen Räume mit einem Ausgang dieser Seite und Art
        own = [[] for _ in index]
        self.rooms_with = {}
        for (room, side), lists in self.ends.items():
            for kind in (0, 1):
                for part, _ in lists[kind]:
                    own[part].append((room, side, kind))
                if lists[kind] and room in _SINGLE:
                    self.rooms_with.setdefault((side, kind), []).append(room)
        self.exits = [sorted({e for m in family for e in own[m]}) for family in self.family]
        # Blöcke: Ausgänge ihrer Teile. Von jedem Teil muss einer an ein einzelnes Bild grenzen, sonst lässt er sich nie anschließen
        self.block_exits = sorted({tuple((room, "LROU".index(side)) for room, side, _ in self.exits[n])
                                   for n in range(self.needed) if self.room_of[n] not in _SINGLE})
        self.right = self._costs("R", "L", 1)    # [links][rechts]
        self.down = self._costs("U", "O", 16)    # [oben][unten]

    def _arc(self, a, b):
        self.forward[a].append(b)
        self.backward[b].append(a)

    def _costs(self, side_a, side_b, step):
        size_a = [tuple(map(len, self.ends[room, side_a])) for room in range(257)]
        size_b = [tuple(map(len, self.ends[room, side_b])) for room in range(257)]
        rows = []
        for a, p in enumerate(size_a):
            row = [abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in size_b]
            if a + step < 256 and together(a, a + step):
                row[a + step] = 0
            rows.append(row)
        return rows


_tables = None


def _get_tables():
    global _tables
    if _tables is None:
        _tables = _Tables()
    return _tables


NEIGHBOURS = [(c - 1 if c & 15 else OUTSIDE, c + 1 if c & 15 < 15 else OUTSIDE, c - 16 if c > 15 else OUTSIDE, c + 16 if c < 240 else OUTSIDE)
              for c in range(256)]


def _blocks_open(t, grid):
    place = {room: c for c, room in enumerate(grid[:256])}
    return all(any(grid[NEIGHBOURS[place[room]][side]] in _SINGLE_SET for room, side in exits) for exits in t.block_exits)


def _start(t, rnd):
    while True:
        grid = [None] * 256
        for block in sorted(TOGETHER, key=len, reverse=True):
            spots = []
            for dy in range(-15, 16):
                for dx in range(-15, 16):
                    if all(0 <= (r >> 4) + dy < 16 and 0 <= (r & 15) + dx < 16 and grid[r + dy * 16 + dx] is None for r in block):
                        spots.append(dy * 16 + dx)
            if not spots:
                break
            offset = rnd.choice(spots)
            for room in block:
                grid[room + offset] = room
        else:
            rest = _SINGLE[:]
            rnd.shuffle(rest)
            grid = [rest.pop() if room is None else room for room in grid] + [OUTSIDE]   # grid[256] = außerhalb
            if _blocks_open(t, grid):
                return grid


def _total(t, grid):
    cost = 0
    for c, room in enumerate(grid[:256]):
        left, right, up, down = NEIGHBOURS[c]
        cost += t.right[room][grid[right]] + t.down[room][grid[down]]
        if left == OUTSIDE:
            cost += t.right[OUTSIDE][room]
        if up == OUTSIDE:
            cost += t.down[OUTSIDE][room]
    return cost


def _shift_block(t, grid, cells, rnd, reach=15):
    """Verschiebt einen Block, die verdrängten Bildschirme rücken in die frei werdenden Felder. Gibt (grid, cells) neu oder None"""
    block = TOGETHER[int(rnd.random() * len(TOGETHER))]
    here = grid.index(block[0]) - block[0]
    row, column = divmod(grid.index(block[0]), 16)
    row -= block[0] >> 4
    column -= block[0] & 15
    rows, columns = [r >> 4 for r in block], [r & 15 for r in block]
    dy = rnd.randint(max(-min(rows), row - reach), min(15 - max(rows), row + reach))
    dx = rnd.randint(max(-min(columns), column - reach), min(15 - max(columns), column + reach))
    old = [r + here for r in block]
    new = [r + dy * 16 + dx for r in block]
    free = set(cells) | set(old)
    if new == old or any(c not in free for c in new):
        return None
    vacant = [c for c in old if c not in new]
    moved = [grid[c] for c in new if c not in old]
    rnd.shuffle(moved)
    grid = grid[:]
    for room, c in zip(block, new):
        grid[c] = room
    for room, c in zip(moved, vacant):
        grid[c] = room
    return (grid, sorted(free - set(new))) if _blocks_open(t, grid) else None


def _match_edges(t, rnd, steps, warm=1.1, cold=0.2):
    """Simuliertes Abkühlen: einzelne Bildschirme tauschen, ab und zu einen Block verschieben"""
    grid = _start(t, rnd)
    right, down, random = t.right, t.down, rnd.random
    cells = [c for c in range(256) if grid[c] in _SINGLE_SET]
    size = len(cells)
    cost = _total(t, grid)
    heat = warm
    for n in range(steps):
        if not n & 1023:
            heat = warm * (cold / warm) ** (n / steps)
        if n % 60 == 59:
            other = _shift_block(t, grid, cells, rnd)
            if other:
                diff = _total(t, other[0]) - cost
                if diff <= 0 or random() < math.exp(-diff / heat):
                    grid, cells = other
                    cost += diff
            continue
        i, j = cells[int(random() * size)], cells[int(random() * size)]
        if i == j:
            continue
        a, b = grid[i], grid[j]
        l, r, o, u = NEIGHBOURS[i]
        l2, r2, o2, u2 = NEIGHBOURS[j]
        before = (right[grid[l]][a] + right[a][grid[r]] + down[grid[o]][a] + down[a][grid[u]]
                  + right[grid[l2]][b] + right[b][grid[r2]] + down[grid[o2]][b] + down[b][grid[u2]])
        grid[i], grid[j] = b, a
        diff = (right[grid[l]][b] + right[b][grid[r]] + down[grid[o]][b] + down[b][grid[u]]
                + right[grid[l2]][a] + right[a][grid[r2]] + down[grid[o2]][a] + down[a][grid[u2]]) - before
        if diff > 0 and random() >= math.exp(-diff / heat):
            grid[i], grid[j] = a, b
        elif diff:
            cost += diff if j not in (l, r, o, u) else _total(t, grid) - cost
    return grid


def _pair(t, grid, choice):
    """Ausgänge verbinden: [(Teil, Teil, Verbindung, Verbindung)], gesperrt: [(Feld, Seite, Art, Teil)]. choice: welcher überzählige zu ist"""
    links, closed = [], []
    for c in range(256):
        left, right, up, down = NEIGHBOURS[c]
        room = grid[c]
        edges = [(c, "R", right, "L"), (c, "U", down, "O")]
        if left == OUTSIDE:
            edges.append((OUTSIDE, "R", c, "L"))
        if up == OUTSIDE:
            edges.append((OUTSIDE, "U", c, "O"))
        for ca, side_a, cb, side_b in edges:
            a, b = grid[ca], grid[cb]
            if a != OUTSIDE and b != OUTSIDE and GROUP[a] == GROUP[b]:
                continue
            ends_a, ends_b = t.ends[a, side_a], t.ends[b, side_b]
            for kind in (0, 1):
                p, q = ends_a[kind], ends_b[kind]
                extra = len(p) - len(q)
                if extra:
                    k = choice.get((a, b, side_a, kind), 0)
                    if extra > 0:
                        p = p[:]
                        for _ in range(extra):
                            k, w = divmod(k, len(p))
                            closed.append((ca, side_a, kind, p.pop(w)[0]))
                    else:
                        q = q[:]
                        for _ in range(-extra):
                            k, w = divmod(k, len(q))
                            closed.append((cb, side_b, kind, q.pop(w)[0]))
                for e, f in zip(p, q):
                    links.append((e[0], f[0], e[1], f[1]))
    return links, closed


def _reach(start, count, fixed, both):
    seen = bytearray(count)
    seen[start] = 1
    todo = [start]
    for n in todo:
        for m in fixed[n]:
            if not seen[m]:
                seen[m] = 1
                todo.append(m)
        for m in both[n]:
            if not seen[m]:
                seen[m] = 1
                todo.append(m)
    return seen


def _missing(t, links):
    both = [[] for _ in range(t.count)]
    for link in links:
        both[link[0]].append(link[1])
        both[link[1]].append(link[0])
    best = None
    for start in range(0, t.needed, 23):
        forward = _reach(start, t.count, t.forward, both)
        if best is None or sum(forward) > sum(best[1]):
            best = start, forward
        if sum(forward) * 2 > t.count:
            break
    forward, backward = best[1], _reach(best[0], t.count, t.backward, both)
    lost = [n for n in range(t.needed) if not (forward[n] and backward[n])]
    if not lost:
        return lost, lost
    seen = {t.room_of[n] for n in range(t.count) if forward[n]}
    return lost, [n for n in lost if t.place[n] or forward[n] or t.room_of[n] not in seen]


def _join(t, grid, rnd, steps, polish):
    """Tauscht gezielt um abgeschnittene Raumteile herum, bis alles zusammenhängt, danach noch etwas weiter für weniger gesperrte Ausgänge"""
    right, down, random = t.right, t.down, rnd.random
    single = _SINGLE_SET
    cells = [c for c in range(256) if grid[c] in single]
    place = [0] * 257
    for c, room in enumerate(grid):
        place[room] = c
    choice = {}
    links, closed = _pair(t, grid, choice)
    missing, bad = _missing(t, links)
    best = None

    def around(c):
        l, r, o, u = NEIGHBOURS[c]
        room = grid[c]
        return right[grid[l]][room] + right[room][grid[r]] + down[grid[o]][room] + down[room][grid[u]]

    end = steps
    n = 0
    while n < end:
        n += 1
        heat = 0.8 * (0.15 / 0.8) ** min(1, n / steps)
        weight = 1.5 + 5 * min(1, n / 4000)   # was fehlt, zählt mit der Zeit immer mehr
        cost = len(closed) + 0.8 * len(missing) + weight * len(bad)
        key = other_grid = None
        if random() < 0.05:
            for _ in range(8):
                other_grid = _shift_block(t, grid, cells, rnd, 2 if random() < 0.7 else 15)
                if other_grid and _total(t, other_grid[0]) <= len(closed) + 8:
                    break
                other_grid = None
            if not other_grid:
                continue
            (grid, cells), other_grid = other_grid, (grid, cells)
        elif closed and random() < 0.15:
            c, side, kind, _ = rnd.choice(closed)
            l, r, o, u = NEIGHBOURS[c] if c != OUTSIDE else (OUTSIDE,) * 4
            a, b, s = {"R": (c, r, "R"), "L": (l, c, "R"), "U": (c, u, "U"), "O": (o, c, "U")}[side]
            key = grid[a], grid[b], s, kind
            old = choice.get(key, 0)
            choice[key] = rnd.randrange(12)
        else:
            which = random()
            pool = None
            if missing and which < 0.6:
                lost = rnd.choice(bad if bad and random() < 0.7 else missing)
                i = place[t.room_of[lost]]
                if random() < 0.7 and t.exits[lost]:   # einem Ausgang des abgeschnittenen Teils ein passendes Gegenstück geben
                    room, side, kind = rnd.choice(t.exits[lost])
                    i = NEIGHBOURS[place[room]]["LROU".index(side)]
                    pool = t.rooms_with[{"L": "R", "R": "L", "O": "U", "U": "O"}[side], kind]
            elif closed and which < 0.84:
                i = rnd.choice(closed)[0]
            else:
                i = rnd.choice(cells)
            if i == OUTSIDE or grid[i] not in single:
                continue
            j = None
            least = 7 if pool else 4
            for _ in range(25):
                other = place[pool[int(random() * len(pool))]] if pool else cells[int(random() * len(cells))]
                if other == i:
                    continue
                before = around(i) + around(other)
                grid[i], grid[other] = grid[other], grid[i]
                diff = around(i) + around(other) - before
                grid[i], grid[other] = grid[other], grid[i]
                if diff < least:
                    least, j = diff, other
            if j is None:
                continue
            grid[i], grid[j] = grid[j], grid[i]
        links2, closed2 = _pair(t, grid, choice)
        missing2, bad2 = _missing(t, links2)
        cost2 = len(closed2) + 0.8 * len(missing2) + weight * len(bad2)
        if cost2 <= cost or random() < math.exp((cost - cost2) / heat):
            links, closed, missing, bad = links2, closed2, missing2, bad2
            if other_grid:
                for c, room in enumerate(grid):
                    place[room] = c
            elif key is None:
                place[grid[i]], place[grid[j]] = i, j
            if not bad and (best is None or len(closed) + 2 * len(missing) < best[0]):
                if best is None:
                    end = min(steps, n + polish)
                best = len(closed) + 2 * len(missing), grid[:256], [(a, b) for _, _, a, b in links]
        elif other_grid:
            grid, cells = other_grid
        elif key is not None:
            choice[key] = old
        else:
            grid[i], grid[j] = grid[j], grid[i]
    return best


def generate(rnd):
    """(grid: Feld -> Raum, links). Etwa jeder zweite Versuch gelingt, sonst hängen am Ende noch Teile nicht zusammen"""
    from . import LayoutError
    t = _get_tables()
    for _ in range(20):
        best = _join(t, _match_edges(t, rnd, 1500000), rnd, 8000, 5000)
        if best:
            return best[1], sorted(best[2])
    raise LayoutError("Overworld shuffle: no grid found where everything is connected")
