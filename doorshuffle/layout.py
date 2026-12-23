"""Door Shuffle: verbindet die Ausgänge der Räume eines Dungeons neu.

Die Räume bleiben an ihrer Original-Position im 8x8-Raster. Welcher Ausgang
wohin führt, steht in einer Tabelle, die ein ASM-Patch beim Raumwechsel
auswertet (patches/bank3e.asm/doorshuffle.asm). Ein Ausgang links führt immer
zu einem Eingang rechts (und umgekehrt), oben immer zu unten. Mehrere
Ausgänge auf derselben Seite können in verschiedene Räume führen.
"""
from . import d0, d1, d2, d3, d4, d5, d6, d7, d8

DATA = {1: d1, 2: d2, 3: d3, 4: d4, 0: d0, 5: d5, 6: d6, 8: d8, 7: d7}
SUPPORTED = list(DATA)   # 0 = Farb-Dungeon; neue Dungeons hinten anhängen, damit sich die Würfel der anderen nicht verschieben

OPPOSITE = {"O": "U", "U": "O", "L": "R", "R": "L"}
CONVERTIBLE = {"door", "key", "bomb", "oneway"}
# Verbindungen, die nur mit Glitches gehen: zählen bei der Prüfung des Layouts nie
GLITCH_REQS = {"SUPERJUMP", "TIGHTJUMP", "BOOTSFEATHER_HARD"}   # TIGHTJUMP: nur Hard-Logik und höher
# Bedingungen, die Merker brauchen (siehe doorshuffle/logic.py). Ein Merker gilt bei der Prüfung erst,
# wenn der Bereich erreicht ist, in dem er gesetzt wird (sonst Henne-Ei, z.B. Puzzle-Hinweis hinter der Puzzle-Treppe).
FLAG_REQS = {
    "SWITCH3": ["SWITCH3"],
    "CHEST14E": ["D3_GEL_CLEAR"],
    "PUZZLE4": ["D4_PUZZLE_CLUE"],
    "PITKEY_FLIPPERS": ["D4_PITKEY"],
    "MS3": ["MS1_KILL", "MS2_KILL"],
    "MS4": ["MS3_KILL"],
    "D6WIZ": ["D6_THREE_WIZROBE_CLEAR"],
    "PILLAR_NW": ["D7_BALL"], "PILLAR_NE": ["D7_BALL"], "PILLAR_SE": ["D7_BALL"], "PILLAR_SW": ["D7_BALL"],
    "COLLAPSE": ["D7_PILLAR"],
    "TOAKCHEST": ["D7_TOAK_CLEAR"],
}


# Check-Arten, auf denen ein kleiner Schlüssel liegen kann (Instrument, Eule, Merker usw. zählen nicht)
KEY_SPOTS = ("chest", "droppedkey", "heart", "hookshotdrop")


def peg_split(req):
    """'PEGS0' / 'PEGS1:BEDINGUNG' -> (Stellung, Bedingung); sonst (None, req)."""
    if isinstance(req, str) and req.startswith("PEGS"):
        return int(req[4]), (req[6:] or None)
    return None, req


class DoorLayout:
    def __init__(self, data):
        self.data = data
        self.connections = []   # (slotA, slotB, typ)

    def slot(self, slot_id):
        index = getattr(self, "_slot_index", None)
        if index is None:
            index = self._slot_index = {s[0]: (uname, s) for uname, u in self.data.UNITS.items() for s in u["slots"]}
        return index[slot_id]

    def slot_room(self, slot_id):
        uname, s = self.slot(slot_id)
        return self.data.UNITS[uname]["cells"][s[1]]

    def slot_grid_index(self, slot_id):
        uname, s = self.slot(slot_id)
        ox, oy = self.data.UNITS[uname]["pos"]
        return (ox + s[1][0]) + (oy + s[1][1]) * 8

    def slot_state(self):
        """Slot-ID -> Typ für verbundene Slots, sonst nicht enthalten."""
        result = {}
        for a, b, typ in self.connections:
            result[a] = typ
            if typ != "loop":   # Ziel einer Schleife behält den Typ seiner eigenen Verbindung
                result[b] = typ
        return result

    def lock_count(self):
        return self.data.FIXED_LOCKS + sum(1 for c in self.connections if c[2] == "key")

    def text(self):
        lines = []
        for a, b, typ in sorted(self.connections):
            lines.append(f"  {a} <-> {b}: {typ}")
        return "\n".join(lines)


class DoorShuffleFailed(Exception):
    pass


def _try_connect(data, rnd):
    """Verbindet alle Einheiten mit Ausgängen zu einem zusammenhängenden Graphen."""
    units_with_slots = [u for u in data.UNITS if data.UNITS[u]["slots"]]
    start = data.ENTRANCE[0]
    connected = {start}
    extra = set(getattr(data, "EXTRA_EXITS", ()))
    free = {s[0]: (u, s) for u in units_with_slots for s in data.UNITS[u]["slots"] if s[0] not in extra}
    links = []

    def take(a, b):
        del free[a]
        del free[b]
        links.append((a, b))

    pre = {}

    def absorb(v):
        todo = [v]
        while todo:
            x = todo.pop()
            if x in connected and x != v:
                continue
            connected.add(x)
            todo += [y for y in pre.get(x, []) if y not in connected]
    absorb(start)

    while len(connected) < len(units_with_slots):
        opts = []
        for sid, (u, s) in free.items():
            if u not in connected:
                continue
            for tid, (v, t) in free.items():
                if v in connected or t[2] != OPPOSITE[s[2]]:
                    continue
                # Eine Einheit, deren einziger Ausgang hier verbraucht würde, darf nur angehängt werden,
                # wenn danach noch andere freie Ausgänge im verbundenen Teil übrig sind (sonst Sackgasse)
                opts.append((sid, tid, v))
        if not opts:
            raise DoorShuffleFailed()
        # Einheiten mit mehreren Ausgängen bevorzugen, solange noch viele Einheiten fehlen
        rnd.shuffle(opts)
        remaining = len(units_with_slots) - len(connected)
        open_in_comp = sum(1 for sid, (u, s) in free.items() if u in connected)
        if open_in_comp <= 1 and remaining > 1:
            multi = [o for o in opts if len(data.UNITS[o[2]]["slots"]) > 1]
            if multi:
                opts = multi
        sid, tid, v = opts[0]
        take(sid, tid)
        absorb(v)

    # Restliche freie Ausgänge zufällig paaren (Schleifen); nicht gepaarte werden zugemauert.
    # ALL_CONNECTED (D4): jeder Ausgang muss verbunden werden, weil viele Ausgänge auf Gängen am Rand liegen
    # und Zumauern den Gang selbst blockieren würde. Türen zuerst untereinander, damit genug Schlüsseltüren möglich sind.
    all_conn = getattr(data, "ALL_CONNECTED", False)
    rest = list(free.keys())
    rnd.shuffle(rest)
    if all_conn:
        rest.sort(key=lambda sid: free[sid][1][3] not in CONVERTIBLE)
    for sid in rest:
        if sid not in free or (not all_conn and rnd.random() > 0.7):
            continue
        u, s = free[sid]
        cands = [tid for tid, (v, t) in free.items() if v != u and t[2] == OPPOSITE[s[2]]]
        if all_conn and s[3] in CONVERTIBLE:
            cands = [tid for tid in cands if free[tid][1][3] in CONVERTIBLE] or cands
        if cands:
            take(sid, rnd.choice(cands))
    if all_conn and free:
        raise DoorShuffleFailed()
    return links


def _try_connect_areas(data, rnd):
    """Wie _try_connect, aber auf Ebene der Bereiche (D4): Ein Raum gilt erst als erreicht, wenn der Bereich
    erreicht ist, zu dem ein Ausgang gehört. Jeder Ausgang wird verbunden; die Schlüsseltüren werden zuerst gelegt."""
    extra = set(getattr(data, "EXTRA_EXITS", ()))
    free = {s[0]: (u, s) for u in data.UNITS for s in data.UNITS[u]["slots"] if s[0] not in extra}
    free_all = dict(free)
    links = []
    water = set(getattr(data, "WATER_SLOTS", ()))

    partners = _partners(data)

    def take(a, b):
        del free[a]
        del free[b]
        links.append((a, b))

    for _ in range(data.MAX_KEY_DOORS):
        conv = [sid for sid, (u, s) in free.items() if s[3] in CONVERTIBLE]
        pairs = [(a, b) for a in conv for b in conv if a < b and b in partners[a]]
        if not pairs:
            raise DoorShuffleFailed()
        take(*rnd.choice(pairs))

    static = []
    for un, u in data.UNITS.items():
        for x, y, fwd, back in u["inner"]:
            if fwd is not False and fwd not in GLITCH_REQS:
                static.append(((un, x), (un, y)))
            if back is not False and back not in GLITCH_REQS:
                static.append(((un, y), (un, x)))
    for fl in data.FIXED_LINKS:
        req = fl[2] if len(fl) > 2 else None
        back = fl[3] if len(fl) > 3 else req
        if req is not False:
            static.append((fl[0], fl[1]))
        if back is not False:
            static.append((fl[1], fl[0]))
    for p in data.PORTALS:
        static.append((p[0], p[1]))
    slot_area = {s[0]: (u, s[5]) for u in data.UNITS for s in data.UNITS[u]["slots"]}

    def closure():
        edges = list(static)
        for a, b in links:
            edges.append((slot_area[a], slot_area[b]))
            edges.append((slot_area[b], slot_area[a]))
        adj = {}
        for x, y in edges:
            adj.setdefault(x, []).append(y)
        seen = {data.ENTRANCE}
        todo = [data.ENTRANCE]
        while todo:
            n = todo.pop()
            for y in adj.get(n, []):
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen

    static_adj = {}
    for x, y in static:
        static_adj.setdefault(x, []).append(y)
    targets = set(slot_area.values())
    for un, u in data.UNITS.items():
        targets |= {(un, c[0]) for c in u["checks"]}
        targets |= {(un, a) for a in getattr(data, "REQUIRED_AREAS", {}).get(un, [])}
    while True:
        reach = closure()
        if targets <= reach:
            break
        new = [tid for tid in free if slot_area[tid] not in reach]
        opts = [(sid, tid) for sid in free if slot_area[sid] in reach for tid in new if tid in partners[sid]]
        if not opts:
            raise DoorShuffleFailed()
        # Vorausschau: nach dem Verbinden sollen im erreichten Teil für jede Achse (oben/unten, links/rechts),
        # die die noch fehlenden Bereiche brauchen, freie Ausgänge übrig bleiben; Sackgassen zuletzt.
        # (Je Ziel einmal berechnet; die Zählung für ein Paar ergibt sich durch Abziehen der beiden Ausgänge.)
        AXIS = {"O": "v", "U": "v", "L": "h", "R": "h"}
        per_tid = {}
        def tid_info(tid):
            info = per_tid.get(tid)
            if info is None:
                start = slot_area[tid]
                g = {start}
                todo = [start]
                while todo:
                    n = todo.pop()
                    for y in static_adj.get(n, ()):
                        if y not in g and y not in reach:
                            g.add(y)
                            todo.append(y)
                front = {"v": 0, "h": 0}
                need = {"v": 0, "h": 0}
                for t, (_, sl) in free.items():
                    a = slot_area[t]
                    if a in reach or a in g:
                        front[AXIS[sl[2]]] += 1
                    elif t != tid:
                        need[AXIS[sl[2]]] += 1
                info = per_tid[tid] = (front, need, len(g))
            return info
        scores = {}   # hängt nur vom Ziel und der Achse des Ausgangs ab
        def score(o):
            sid, tid = o
            key = (tid, AXIS[free[sid][1][2]])
            if key not in scores:
                front, need, glen = tid_info(tid)
                f = dict(front)
                f[key[1]] -= 1
                f[AXIS[free[tid][1][2]]] -= 1
                scores[key] = min([f[a] for a in ("v", "h") if need[a]] or [99]), glen
            return scores[key]
        scored = [(score(o), o) for o in opts]
        best = max(sc[0] for sc, o in scored)
        if best < 3:
            # keine Sackgasse, sofern möglich; sonst nur die besten (nicht immer nur das eine beste Ziel,
            # sonst führt z.B. der D4-Eingang immer in denselben Raum)
            opts = [o for sc, o in scored if sc[0] >= min(best, 1)]
        else:
            opts = [o for sc, o in scored if sc[0] >= 2]
        take(*rnd.choice(opts))

    # Restliche Ausgänge zufällig paaren; geht das nicht auf, diesen Schritt mehrmals neu würfeln
    before_free, before_links = dict(free), list(links)
    for _ in range(20):
        free.clear()
        free.update(before_free)
        links[:] = before_links
        rest = list(free.keys())
        rnd.shuffle(rest)
        for sid in rest:
            if sid not in free:
                continue
            cands = [tid for tid in free if tid in partners[sid]]
            if cands:
                take(sid, rnd.choice(cands))
        if not free:
            return links
    raise DoorShuffleFailed()


def _assign_types(data, lay, links, rnd):
    """Vergibt Türtypen. Es entstehen immer genau so viele Schlüsseltüren wie im Original
    (MAX_KEY_DOORS), nur an anderen Stellen. Gibt None zurück, wenn das nicht möglich ist."""
    locked_sides = set()   # (Raum, Seite): pro Raumseite höchstens ein Schloss (ein "Tür offen"-Bit pro Seite)
    types = {}
    convertible = []
    for a, b in links:
        _, sa = lay.slot(a)
        _, sb = lay.slot(b)
        if sa[3] in CONVERTIBLE and sb[3] in CONVERTIBLE:
            convertible.append((a, b))
        elif "dropin" in (sa[3], sb[3]):
            types[(a, b)] = "drop"
        elif "shutter" in (sa[3], sb[3]):
            types[(a, b)] = "shutter"
        elif "opening" in (sa[3], sb[3]):
            types[(a, b)] = "opening"
        else:
            types[(a, b)] = "door"
    rnd.shuffle(convertible)

    def sides(a, b):
        return (lay.slot_room(a), lay.slot(a)[1][2]), (lay.slot_room(b), lay.slot(b)[1][2])

    def narrow(a, b):
        # Ein Kachel breite Durchgänge (z.B. Bombenwände): Schlüsseltür und Drehwand sind im Spiel immer
        # zwei Kacheln breit und säßen eine halbe Kachel daneben. Hier nur Bombenwand oder offenes Loch.
        w = getattr(data, "WIDTHS", {})
        return w.get(a, 2) == 1 or w.get(b, 2) == 1

    keys = 0
    for a, b in convertible:
        if keys == data.MAX_KEY_DOORS:
            break
        sa, sb = sides(a, b)
        if sa in locked_sides or sb in locked_sides or narrow(a, b):
            continue
        types[(a, b)] = "key"
        locked_sides.update((sa, sb))
        keys += 1
    if keys != data.MAX_KEY_DOORS:
        return None
    order = {}
    for a, b in convertible:
        if (a, b) in types:
            continue
        sa, sb = sides(a, b)
        roll = rnd.random()
        side_a = lay.slot(a)[1][2]
        # Drehwände nur mittig (Spalte 4-5) wie im Original, sonst wird die Drehwand falsch gezeichnet
        centered = lay.slot(a)[1][4][0] == 4 and lay.slot(b)[1][4][0] == 4 and not narrow(a, b)
        if side_a in "OU" and centered and roll < 0.15:
            # Einbahn nur nach oben: Drehwand oben im unteren Raum, Pfeil unten im oberen Raum
            types[(a, b)] = "oneway"
            if side_a == "U":
                order[(a, b)] = (b, a)
        elif sa not in locked_sides and sb not in locked_sides and roll < 0.45 \
                and a not in getattr(data, "NO_BOMB", ()) and b not in getattr(data, "NO_BOMB", ()):
            types[(a, b)] = "bomb"
            locked_sides.update((sa, sb))
        else:
            types[(a, b)] = "door"
    # Einbahn-Verbindungen werden als (von, nach) gespeichert: Drehwand (unten.O -> oben.U), Sprung (X -> dropin)
    for a, b in links:
        if types[(a, b)] == "drop" and lay.slot(a)[1][3] == "dropin":
            order[(a, b)] = (b, a)
    return [order.get((a, b), (a, b)) + (types[(a, b)],) for a, b in links]


def _expand_pegs(data, edges):
    """Schalterblock-Stellung: Knoten (Einheit, Bereich, Stellung); Block-Durchgänge nur in ihrer Stellung."""
    out = []
    for a, b, req in edges:
        ps, rest = peg_split(req)
        for st in (0, 1):
            if ps is not None:
                if ps == st:
                    out.append((a + (st,), b + (st,), rest))
            else:
                out.append((a + (st,), b + (st,), req))
    return out


def _static_edges(data):
    """Kanten, die nicht vom Layout abhängen (innerhalb der Einheiten, feste Verbindungen, Portale).
    Werden einmal je Dungeon-Daten berechnet und am Daten-Objekt zwischengespeichert."""
    cache = getattr(data, "_static_edges_cache", None)
    if cache is not None:
        return cache
    edges = []
    for uname in data.UNITS:
        for a, b, fwd, back in data.UNITS[uname]["inner"]:
            if fwd is not False and fwd not in GLITCH_REQS:
                edges.append(((uname, a), (uname, b), fwd))
            if back is not False and back not in GLITCH_REQS:
                edges.append(((uname, b), (uname, a), back))
    for link in data.FIXED_LINKS:
        x, y = link[0], link[1]
        req = link[2] if len(link) > 2 else None
        back = link[3] if len(link) > 3 else req
        if req is not False:
            edges.append((x, y, req))
        if back is not False:
            edges.append((y, x, back))
    for p in data.PORTALS:
        edges.append((p[0], p[1], p[2]))
    if getattr(data, "PEG_STATES", False):
        edges = _expand_pegs(data, edges)
        # Kristallschalter wechseln die Stellung
        for un, ar in getattr(data, "SWITCHES", ()):
            edges.append(((un, ar, 0), (un, ar, 1), "SWITCH"))
            edges.append(((un, ar, 1), (un, ar, 0), "SWITCH"))
    data._static_edges_cache = edges
    return edges


def _areas_graph(data, lay):
    """Kanten zwischen (Einheit, Bereich) für die Prüfung: (von, nach, Anforderung).
    Wird am Layout zwischengespeichert, solange sich die Verbindungen nicht ändern."""
    key = tuple(lay.connections)
    cache = getattr(lay, "_graph_cache", None)
    if cache is not None and cache[0] == key:
        return cache[1]
    edges = []
    for a, b, typ in lay.connections:
        ua, sa = lay.slot(a)
        ub, sb = lay.slot(b)
        req = {"key": "LOCK", "bomb": "BOMB"}.get(typ)
        edges.append(((ua, sa[5]), (ub, sb[5]), req))
        if typ not in ("oneway", "drop", "loop"):
            edges.append(((ub, sb[5]), (ua, sa[5]), req))
    if getattr(data, "PEG_STATES", False):
        edges = _expand_pegs(data, edges)
    edges = _static_edges(data) + edges
    lay._graph_cache = (key, edges)
    return edges


def _nodes(data, uname, area):
    """Prüf-Knoten eines Bereichs (mit Schalterblock-Stellung: einer je Stellung)."""
    return [(uname, area, 0), (uname, area, 1)] if getattr(data, "PEG_STATES", False) else [(uname, area)]


def _start(data):
    return data.ENTRANCE + (0,) if getattr(data, "PEG_STATES", False) else data.ENTRANCE


def _flags_in(data, areas):
    return _index(data).flags_in(areas.bits)


class _NodeSet:
    """Menge von Prüf-Knoten als Bitmuster (Bit = Nummer des Knotens in _Index)"""
    __slots__ = ("bits", "number")

    def __init__(self, bits, number):
        self.bits, self.number = bits, number

    def __contains__(self, node):
        return node in self.number and self.bits >> self.number[node] & 1 == 1


class _Index:
    """Was für die Erreichbarkeit nicht von den Türen abhängt, einmal je Dungeon-Daten vorgerechnet: Knoten nummeriert,
    und je Knoten, was man von dort ohne Türen erreicht (Bitmuster). Danach muss man nur noch die Türen verfolgen."""

    def __init__(self, data):
        self.edges = _static_edges(data)
        nodes = {n: None for un, u in data.UNITS.items() for ar in u["areas"] for n in _nodes(data, un, ar)}
        nodes.update((n, None) for e in self.edges for n in e[:2])
        nodes.update((n, None) for n in _nodes(data, *data.ENTRANCE))
        self.number = {n: i for i, n in enumerate(nodes)}

        def bits(un, ar):
            return sum(1 << self.number[n] for n in _nodes(data, un, ar))
        self.start = 1 << self.number[_start(data)]
        # SQ_AREAS: Landespots der gemischten Löcher (dropdown.py). Von dort zählt Save & Quit als Weg zurück zum Eingang.
        self.goal = 0
        for area in [data.ENTRANCE] + list(getattr(data, "SQ_AREAS", ())):
            self.goal |= bits(*area)
        self.slots = {s[0]: [self.number[n] for n in _nodes(data, un, s[5])] for un, u in data.UNITS.items() for s in u["slots"]}
        self.flags = {}   # Merker -> Knoten, an denen man ihn bekommt
        for un, u in data.UNITS.items():
            for c in u["checks"]:
                if c[1] == "flag":
                    self.flags[c[2]] = self.flags.get(c[2], 0) | bits(un, c[0])
        self.known = {f for e in self.edges for f in FLAG_REQS.get(e[2], ())}
        # Für _problems: Bereiche (mit Wiederholungen), nötige Bereiche, Bereiche mit Tür, Item-Plätze
        self.areas = [bits(un, ar) for un, u in data.UNITS.items() for ar in u["areas"]]
        self.needed = [bits(un, ar) for un, u in data.UNITS.items()
                       for need in [{c[0] for c in u["checks"]} | set(getattr(data, "REQUIRED_AREAS", {}).get(un, []))]
                       for ar in u["areas"] if ar in need]
        self.door_areas = [bits(un, ar) for un, ar in _door_areas(data)]
        self.spots = [bits(un, c[0]) for un, u in data.UNITS.items() for c in u["checks"] if c[1] in KEY_SPOTS]
        self.cache = {}

    def flags_in(self, seen):
        return {f for f, b in self.flags.items() if b & seen}

    def closure(self, allow_locks, reverse, banned, have):
        """Je Knoten: was man ohne Türen erreicht (starke Zusammenhangskomponenten, Nachfolger zuerst)"""
        key = (allow_locks, reverse, banned, frozenset(self.known & have))
        if key in self.cache:
            return self.cache[key]
        adj = [[] for _ in self.number]
        for a, b, req in self.edges:
            if (allow_locks or req != "LOCK") and req not in banned and all(f in have for f in FLAG_REQS.get(req, ())):
                a, b = self.number[a], self.number[b]
                if reverse:
                    a, b = b, a
                adj[a].append(b)
        size = len(adj)
        result, index, low, stack, count = [0] * size, [-1] * size, [0] * size, [], 0
        for root in range(size):
            if index[root] >= 0:
                continue
            index[root] = low[root] = count
            count += 1
            stack.append(root)
            work = [(root, iter(adj[root]))]
            while work:
                v, it = work[-1]
                for w in it:
                    if index[w] < 0:
                        index[w] = low[w] = count
                        count += 1
                        stack.append(w)
                        work.append((w, iter(adj[w])))
                        break
                    if not result[w] and index[w] < low[v]:   # noch auf dem Stapel
                        low[v] = index[w]
                else:
                    work.pop()
                    if work and low[v] < low[work[-1][0]]:
                        low[work[-1][0]] = low[v]
                    if low[v] == index[v]:
                        members = []
                        while True:
                            members.append(stack.pop())
                            if members[-1] == v:
                                break
                        reach = 0
                        for m in members:
                            reach |= 1 << m
                            for w in adj[m]:
                                reach |= result[w]
                        for m in members:
                            result[m] = reach
        self.cache[key] = result
        return result


def _index(data):
    cache = data.__dict__.get("_index_cache")
    if cache is None:
        cache = data._index_cache = _Index(data)
    return cache


def _door_graph(data, lay, locks, reverse):
    """Türen des Layouts als (Nachbarlisten der Knoten-Nummern, Bitmuster der Quellen); locks: auch Schlüsseltüren"""
    key = tuple(lay.connections)
    cache = getattr(lay, "_door_graph_cache", None)
    if cache is None or cache[0] != key:
        cache = lay._door_graph_cache = (key, {})
    graph = cache[1].get((locks, reverse))
    if graph is None:
        slots = _index(data).slots
        adj, sources = {}, 0
        for a, b, typ in key:
            if typ == "key" and not locks:
                continue
            both = typ not in ("oneway", "drop", "loop")
            for x, y in zip(slots[a], slots[b]):
                if reverse:
                    x, y = y, x
                if x in adj:
                    adj[x].append(y)
                else:
                    adj[x] = [y]
                    sources |= 1 << x
                if both:
                    if y in adj:
                        adj[y].append(x)
                    else:
                        adj[y] = [x]
                        sources |= 1 << y
        graph = cache[1][locks, reverse] = adj, sources
    return graph


def _reachable(data, lay, allow_locks, reverse=False, flags=None, banned=()):
    """Erreichbare Bereiche. Merker-Bedingungen gelten erst, wenn der Merker gesetzt werden kann:
    vorwärts aus den erreichten Bereichen, rückwärts aus dem übergebenen Satz (vorwärts ermittelt)."""
    index = _index(data)
    doors, sources = _door_graph(data, lay, bool(allow_locks), bool(reverse))
    # rückwärts: Ziel ist der Eingang in jeder Stellung
    seen = index.goal if reverse else index.start
    while True:
        have = flags if reverse else index.flags_in(seen)
        closure = index.closure(bool(allow_locks), bool(reverse), tuple(banned), have)
        before, todo, seen = seen, seen, 0
        while todo:
            bit = todo & -todo
            seen |= closure[bit.bit_length() - 1]
            todo &= ~seen
        todo = seen & sources
        while todo:
            bit = todo & -todo
            todo ^= bit
            for n in doors[bit.bit_length() - 1]:
                if not seen >> n & 1:
                    new = closure[n] & ~seen
                    seen |= new
                    todo |= new & sources
        if reverse or seen == before or index.flags_in(seen) == have:
            return _NodeSet(seen, index.number)


def _early_ok(data, lay):
    """EARLY_AREAS: diese Bereiche müssen vom Eingang aus ohne Schlüssel (Schlüsseltür/-block) und ohne
    Miniboss erreichbar sein, z.B. D3: der Schalter in 154 (öffnet zwei Truhen)."""
    early = getattr(data, "EARLY_AREAS", ())
    if not early:
        return True
    banned = {"LOCK", "MINIBOSS"}   # bei "Full": auch MINIBOSS@n (Miniboss aus Dungeon n)
    adj = {}
    for a, b, req in _areas_graph(data, lay):
        if req not in banned and not str(req).startswith("MINIBOSS@"):
            adj.setdefault(a, []).append(b)
    seen = {_start(data)}
    todo = list(seen)
    while todo:
        n = todo.pop()
        for m in adj.get(n, ()):
            if m not in seen:
                seen.add(m)
                todo.append(m)
    return all(any(n in seen for n in _nodes(data, un, ar)) for un, ar in early)


def _nightmare_spots(data, lay):
    """Item-Plätze vor der Master-Tür: dort müssen alle kleinen Schlüssel und der Master-Schlüssel Platz haben."""
    reach = _reachable(data, lay, True, banned=("NIGHTMARE",))
    return sum(1 for uname, u in data.UNITS.items() for c in u["checks"]
               if any(n in reach for n in _nodes(data, uname, c[0])) and c[1] in KEY_SPOTS)


def _door_areas(data):
    """Bereiche mit mindestens einer Tür (ohne EXTRA_EXITS): Sie müssen alle erreichbar sein, sonst gibt es Räume
    oder Raumteile, die man nie sieht, und Türen, die nirgends hinführen (z.B. zwei Ausgänge eines abgetrennten
    Raumteils, die beide in denselben Nachbarraum führen)."""
    cache = getattr(data, "_door_areas_cache", None)
    if cache is None:
        extra = set(getattr(data, "EXTRA_EXITS", ()))
        cache = sorted({(un, s[5]) for un, u in data.UNITS.items() for s in u["slots"] if s[0] not in extra})
        try:
            data._door_areas_cache = cache
        except (AttributeError, TypeError):
            pass
    return cache


def _unseen(data, full):
    return sum(1 for un, area in _door_areas(data) if not any(n in full for n in _nodes(data, un, area)))


def _valid(data, lay):
    # Alles muss mit allen Items erreichbar sein, und von überall muss man zum Eingang zurückkommen
    # (keine Sackgassen hinter Einbahn-Türen)
    # Bereiche ohne Checks (z.B. kleine Nischen) müssen auch erreichbar sein, sobald sie eine Tür haben, und mit Rückweg.
    full = _reachable(data, lay, True)
    if _unseen(data, full):
        return False
    back = _reachable(data, lay, True, reverse=True, flags=_flags_in(data, full))
    for uname, u in data.UNITS.items():
        needed = {c[0] for c in u["checks"]} | set(getattr(data, "REQUIRED_AREAS", {}).get(uname, []))
        for area in u["areas"]:
            nodes = _nodes(data, uname, area)
            if any(n in full and n not in back for n in nodes):
                return False
            if area in needed and not any(n in full for n in nodes):
                return False
        # Checks mit Merker-Bedingung: die Merker müssen erreichbar sein
        have = _flags_in(data, full)
        for area, kind, room, req in u["checks"]:
            if not all(f in have for f in FLAG_REQS.get(req, ())):
                return False
    if not _early_ok(data, lay):
        return False
    if _routes_missing(data, lay):
        return False
    # Worst case Schlüssel: vor dem ersten Schloss müssen genug Item-Plätze erreichbar sein
    open_ = _reachable(data, lay, False)
    spots = sum(1 for uname, u in data.UNITS.items() for c in u["checks"]
                if any(n in open_ for n in _nodes(data, uname, c[0])) and c[1] in KEY_SPOTS)
    if spots < lay.lock_count():
        return False
    return _nightmare_spots(data, lay) > lay.lock_count()


def _route_reach(data, lay, spec, items):
    """ROUTES (D7): Welche Ziele erreicht man von den Startbereichen aus ohne Etagenwechsel, d.h. nur über Türen
    (keine Treppe, kein Loch: dort lädt das Spiel neu), wenn nur die Bedingungen spec["free"] und `items` gehen?
    - Kugel: in der Hand gehen keine Items (werfen und mit Feder folgen / ablegen und Wand sprengen schon).
      Sie kann abgelegt werden; zum Umschalten der Schalterblöcke darf man ohne sie auch Treppen nehmen (walk_stairs).
    - Drei Gleiche: nach dem Besiegen der Gegner bis zur Truhe kein Etagenwechsel, auch nicht zum Umschalten.
    - Räume aus anderen Dungeons ("Full"): mit der Kugel nur, was man frei hin und zurück laufen kann."""
    ok = set(spec["free"]) | set(items)

    def expand(a, b, req):
        """Kante je Stellung der Schalterblöcke; leer, wenn die Bedingung nicht erfüllt ist"""
        st, rest = peg_split(req)
        return [(a + (s,), b + (s,)) for s in (0, 1) if st is None or st == s] if rest in ok else ()

    # Was nicht von den Türen abhängt, nur einmal je Dungeon-Daten, Weg und Items aufbauen
    static = data.__dict__.setdefault("_route_static_cache", {})
    key = (tuple(spec["targets"]), tuple(sorted(items)))
    if key not in static:
        source = getattr(data, "SOURCE", {})
        route, walk = {}, {}

        def add(tbl, a, b, req):
            for x, y in expand(a, b, req):
                tbl[x] = tbl.get(x, ()) + (y,)
        drops = set(getattr(data, "DROPS", ())) if spec.get("carry") else set()
        for un, u in data.UNITS.items():
            for a, b, fwd, back in u["inner"]:
                for x, y, r in (((un, a), (un, b), fwd), ((un, b), (un, a), back)):
                    if r is not False:
                        if spec.get("carry") and source.get(un, 7) != 7 and (fwd is False or back is False or peg_split(r)[1] is not None):
                            pass
                        elif (un, x[1], y[1]) not in drops:      # mit der Kugel in der Hand nicht hinunterspringen
                            add(route, x, y, r)
                        add(walk, x, y, r)
        if spec.get("walk_stairs"):
            for link in data.FIXED_LINKS:
                req = link[2] if len(link) > 2 else None
                back = link[3] if len(link) > 3 else req
                if req is not False:
                    add(walk, link[0], link[1], req)
                if back is not False:
                    add(walk, link[1], link[0], back)
        for un, ar in data.SWITCHES:
            for s in (0, 1):
                walk[un, ar, s] = walk.get((un, ar, s), ()) + ((un, ar, 1 - s),)
        rev_walk = {}
        for x, lst in walk.items():
            for y in lst:
                rev_walk[y] = rev_walk.get(y, ()) + (x,)
        static[key] = route, walk, rev_walk
    route, walk, rev_walk = (dict(t) for t in static[key])
    for a, b, typ in lay.connections:
        ua, sa = lay.slot(a)
        ub, sb = lay.slot(b)
        req = {"key": "LOCK", "bomb": "BOMB"}.get(typ)
        edges = expand((ua, sa[5]), (ub, sb[5]), req)
        if edges and typ not in ("oneway", "drop", "loop"):
            edges = edges + [(y, x) for x, y in edges]
        for x, y in edges:
            route[x] = route.get(x, ()) + (y,)
            walk[x] = walk.get(x, ()) + (y,)
            rev_walk[y] = rev_walk.get(y, ()) + (x,)

    if spec.get("max_doors"):   # höchstens so viele Übergänge, Umwege zu einem Kristallschalter zählen mit
        dist = {st + (s,): 0 for st in spec["start"] for s in (0, 1)}
        level = list(dist)
        for step in range(spec["max_doors"] + 1):
            later = []
            while level:
                n = level.pop()
                for m in walk.get(n, ()):
                    if m[0] == n[0]:
                        if m not in dist:
                            dist[m] = step
                            level.append(m)
                    else:
                        later.append(m)
            if step == spec["max_doors"]:
                break
            for m in later:
                if m not in dist:
                    dist[m] = step + 1
                    level.append(m)
        return {name for name, (un, ar) in spec["targets"].items() if (un, ar, 0) in dist or (un, ar, 1) in dist}

    def bfs(adj, start):
        seen = set(start)
        todo = list(start)
        while todo:
            n = todo.pop()
            for m in adj.get(n, ()):
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return seen
    # Umschalten: von n zu Fuß zu einem Kristallschalter und zurück an dieselbe Stelle in der anderen Stellung. Jeder solche
    # Weg führt über einen Schalter; Schalter, die gegenseitig erreichbar sind, haben dieselben Mengen (nur einmal rechnen).
    via = []   # (von hier aus erreicht man den Schalter, von ihm aus erreicht man das)
    for un, ar in data.SWITCHES:
        sw = (un, ar, 0)
        if not any(sw in to and sw in fro for to, fro in via):
            via.append((bfs(rev_walk, [sw]), bfs(walk, [sw])))

    def toggle_ok(n, other):
        return any(n in to and other in fro for to, fro in via)

    seen = set()
    graph = {}
    todo = [st + (s,) for st in spec["start"] for s in (0, 1)]
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        nxt = list(route.get(n, ()))
        other = n[:2] + (1 - n[2],)
        if toggle_ok(n, other):
            nxt.append(other)
        graph[n] = nxt
        todo += [m for m in nxt if m not in seen]
    found = {name for name, (un, ar) in spec["targets"].items() if (un, ar, 0) in seen or (un, ar, 1) in seen}
    if spec.get("carry") and found:
        # Die Kugel bleibt liegen, wo man sie ablegt, und lässt sich nicht zurücksetzen: von jeder Säule aus (in jeder
        # Schalterstellung, in der man dort ankommen kann) müssen alle anderen Säulen noch erreichbar sein, sonst
        # führt schon die Reihenfolge der Säulen in eine Sackgasse.
        rev = {}
        for n, nxt in graph.items():
            for m in nxt:
                rev.setdefault(m, []).append(n)
        at = {name: [t for t in ((un, ar, 0), (un, ar, 1)) if t in seen] for name, (un, ar) in spec["targets"].items()}
        # Feste Reihenfolge (sortiert): Das Entfernen hängt von der Reihenfolge ab, und die einer Menge von Texten ändert
        # sich bei Python von Prozess zu Prozess (Hash-Zufall). Sonst gibt derselbe Seed nicht immer dasselbe Spiel.
        for name in sorted(found):
            back = bfs(rev, at[name])
            if any(not set(at[o]) <= back for o in found if o != name):
                found.discard(name)
    return found


def route_requirements(data, lay):
    """Je Ziel (Bedingungsname): (Grundbedingungen, Liste der kleinsten Item-Mengen) für die Logik."""
    import itertools
    result = {}
    for spec in getattr(data, "ROUTES", {}).values():
        items = spec["items"]
        res = {name: [] for name in spec["targets"]}
        for n in range(len(items) + 1):
            for combo in itertools.combinations(items, n):
                for name in _route_reach(data, lay, spec, combo):
                    if not any(set(c) <= set(combo) for c in res[name]):
                        res[name].append(combo)
        for name, combos in res.items():
            result[name] = (spec["base"], combos)
    return result


def _routes_missing(data, lay):
    return sum(len(spec["targets"]) - len(_route_reach(data, lay, spec, spec["items"]))
               for spec in getattr(data, "ROUTES", {}).values())


def _make_fits(data):
    """Wie fits() in _try_connect_areas: darf Ausgang a mit Ausgang b verbunden werden?"""
    slots = {s[0]: (u, s) for u in data.UNITS for s in data.UNITS[u]["slots"]}
    water = set(getattr(data, "WATER_SLOTS", ()))
    STEP = {"O": (0, -1), "U": (0, 1), "L": (-1, 0), "R": (1, 0)}

    def gridpos(sid):
        un, sl = slots[sid]
        u = data.UNITS[un]
        return (u["pos"][0] + sl[1][0], u["pos"][1] + sl[1][1])

    def fits(a, b):
        if not (slots[a][0] != slots[b][0] and slots[b][1][2] == OPPOSITE[slots[a][1][2]] and ((a in water) == (b in water))):
            return False
        pa, pb = gridpos(a), gridpos(b)
        dx, dy = STEP[slots[a][1][2]]
        if (pa[0] + dx, pa[1] + dy) == pb:
            sa, sb = slots[a][1], slots[b][1]
            ra = set(range(sa[4][0], sa[4][0] + data.WIDTHS.get(sa[0], 2)))
            rb = set(range(sb[4][0], sb[4][0] + data.WIDTHS.get(sb[0], 2)))
            return bool(ra & rb)
        return True
    return fits


def _partners(data):
    """Ausgang -> Menge der Ausgänge, mit denen er verbunden werden darf (einmal je Dungeon-Daten)"""
    cache = data.__dict__.get("_partners_cache")
    if cache is None:
        fits = _make_fits(data)
        sids = [s[0] for u in data.UNITS.values() for s in u["slots"]]
        cache = data._partners_cache = {a: frozenset(b for b in sids if fits(a, b)) for a in sids}
    return cache


def _problems(data, lay, limit=None):
    """Anzahl der Verstöße gegen die Prüfregeln (0 = gültig, ohne Merker-Checks).
    limit: Sind es sicher mehr, wird nicht zu Ende gezählt (die Zahl ist dann nur größer als limit)."""
    index = _index(data)
    full = _reachable(data, lay, True)
    missing = ~full.bits
    bad = len([1 for m in index.door_areas if m & missing == m]) + 2 * len([1 for m in index.needed if m & missing == m])
    if limit is not None and bad > limit:
        return bad
    back = _reachable(data, lay, True, reverse=True, flags=_flags_in(data, full))
    stuck = full.bits & ~back.bits
    if stuck:
        bad += sum(bin(m & stuck).count("1") for m in index.areas)
        if limit is not None and bad > limit:
            return bad
    open_ = _reachable(data, lay, False)
    spots = sum(1 for m in index.spots if m & open_.bits)
    if not _early_ok(data, lay):
        bad += 2
    bad += max(0, lay.lock_count() - spots)
    if bad == 0:   # Wege ohne Etagenwechsel (D7) und Plätze vor der Master-Tür erst prüfen, wenn der Rest stimmt (spart Zeit)
        bad += 2 * _routes_missing(data, lay)
        bad += max(0, lay.lock_count() + 1 - _nightmare_spots(data, lay))
    return bad


def _plain_types(lay, links):
    """Vorläufige Typen für die Reparatur: umwandelbare Paare als normale Tür."""
    out = []
    for a, b in links:
        ka, kb = lay.slot(a)[1][3], lay.slot(b)[1][3]
        if ka in CONVERTIBLE and kb in CONVERTIBLE:
            t = "door"
        elif "dropin" in (ka, kb):
            t = "drop"
            if ka == "dropin":
                a, b = b, a
        else:
            t = "shutter" if "shutter" in (ka, kb) else "opening" if "opening" in (ka, kb) else "door"
        out.append((a, b, t))
    return out


def _repair(data, links, rnd, iters=4000):
    """Verbesserung durch Tauschen von Partnern, bis das Layout (ohne Türtypen) die Prüfregeln erfüllt."""
    partners = _partners(data)
    lay = DoorLayout(data)
    links = list(links)
    lay.connections = _plain_types(lay, links)
    cur = _problems(data, lay)
    keep = data.MAX_KEY_DOORS   # die vorab gelegten Schlüssel-Paare bleiben
    for _ in range(iters):
        if cur == 0:
            break
        i, j = rnd.sample(range(keep, len(links)), 2)
        (a, b), (c, d) = links[i], links[j]
        opts = [p for p in (((a, d), (c, b)), ((a, c), (b, d))) if p[0][1] in partners[p[0][0]] and p[1][1] in partners[p[1][0]]]
        if not opts:
            continue
        new = list(links)
        new[i], new[j] = rnd.choice(opts)
        lay.connections = _plain_types(lay, new)
        n = _problems(data, lay, cur)
        if n <= cur:
            links, cur = new, n
    return links if cur == 0 else None


def _extra_exits(data, lay, rnd):
    """EXTRA_EXITS: Ausgänge ohne eigenes Gegenstück (z.B. D6 1BD oben, im Original eine Schleife nach 1CC).
    Sie führen als Einbahn zu einem zufälligen passenden Ausgang eines anderen Raums (Typ "loop")."""
    out = []
    fits = None
    for sid in getattr(data, "EXTRA_EXITS", ()):
        if fits is None:
            fits = _make_fits(data)
        _, s = lay.slot(sid)
        cands = [o[0] for u in data.UNITS.values() for o in u["slots"]
                 if o[0] not in data.EXTRA_EXITS and o[3] != "dropin" and fits(sid, o[0])]
        out.append((sid, rnd.choice(cands), "loop"))
    return out


def generate(rnd, dungeon=1):
    return generate_data(rnd, DATA[dungeon], dungeon)


def generate_data(rnd, data, dungeon, attempts=20000):
    """Wie generate, aber mit beliebigen Dungeon-Daten (z.B. bei "Full" zusammengesetzt, siehe full.py).
    Gibt bei zu wenigen Versuchen eine DoorShuffleFailed-Ausnahme."""
    for attempt in range(attempts):
        lay = DoorLayout(data)
        try:
            links = (_try_connect_areas if getattr(data, "ALL_CONNECTED", False) else _try_connect)(data, rnd)
        except DoorShuffleFailed:
            continue
        if getattr(data, "REPAIR", False):
            links = _repair(data, links, rnd, getattr(data, "REPAIR_ITERS", 4000))
            if links is None:
                continue
        for _ in range(20):
            conns = _assign_types(data, lay, links, rnd)
            if conns is None:
                break
            lay.connections = conns + _extra_exits(data, lay, rnd)
            if _valid(data, lay):
                lay.dungeon = dungeon
                return lay
    raise DoorShuffleFailed(f"Kein gültiges Layout für D{dungeon} gefunden")
