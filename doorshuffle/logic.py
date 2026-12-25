"""Baut die LADXR-Logik für einen gemischten Dungeon aus dem DoorLayout."""
from logic.requirements import AND, OR, FOUND, COUNT
from logic.location import Location
from doorshuffle.layout import peg_split, link_reqs, lock_needs
from locations.all import Chest, HeartPiece, DungeonChest, DroppedKey, OwlStatue, HeartContainer, Instrument, TunicFairy, HookshotDrop
from locations.keyLocation import KeyLocation
from locations.items import *


def _requirements(options, world_setup, r, data, lay):
    nr = dungeon_nr(data)   # 0 = Farb-Dungeon
    key = [KEY0, KEY1, KEY2, KEY3, KEY4, KEY5, KEY6, KEY7, KEY8][nr]
    nightmare = [NIGHTMARE_KEY0, NIGHTMARE_KEY1, NIGHTMARE_KEY2, NIGHTMARE_KEY3, NIGHTMARE_KEY4, NIGHTMARE_KEY5, NIGHTMARE_KEY6, NIGHTMARE_KEY7, NIGHTMARE_KEY8][nr]
    if nr == 0:   # Farb-Dungeon: zwei Minibosse, Boss-Zuordnung 8
        mb = None
        boss = r.boss_requirements[world_setup.boss_mapping[8]]
    else:
        mb = r.miniboss_requirements[world_setup.miniboss_mapping[nr - 1]]
        boss = r.boss_requirements[world_setup.boss_mapping[nr - 1]]
    # Die beiden Minibosse des Farb-Dungeons (bei "Full" auch in anderen Dungeons)
    mb_c1 = r.miniboss_requirements[world_setup.miniboss_mapping["c1"]]
    mb_c2 = r.miniboss_requirements[world_setup.miniboss_mapping["c2"]]
    if options.logic == "casual":
        mapchest = AND(r.enemy_requirements["STALFOS_EVASIVE"], r.enemy_requirements["KEESE"])
        spiked = r.enemy_requirements["SPIKED_BEETLE"]
    elif options.logic in ("hard", "glitched", "hell"):
        mapchest = r.enemy_requirements["KEESE"]
        spiked = OR(r.enemy_requirements["SPIKED_BEETLE"], r.shield_bump)
    else:
        mapchest = AND(OR(r.enemy_requirements["STALFOS_EVASIVE"], r.shield_bump), r.enemy_requirements["KEESE"])
        spiked = OR(r.enemy_requirements["SPIKED_BEETLE"], r.shield_bump)
    glitched = options.logic in ("glitched", "hell")
    # "Full": Miniboss-Räume aus anderen Dungeons behalten ihren Miniboss (MINIBOSS@<Herkunfts-Dungeon>)
    foreign_mb = {f"MINIBOSS@{n}": r.miniboss_requirements[world_setup.miniboss_mapping[n - 1]] for n in range(1, 9)}
    return foreign_mb | _route_requirements(data, lay) | {
        None: None,
        # Glitch-Verbindungen: nur in Glitched/Hell-Logik, sonst keine Verbindung
        "SUPERJUMP": AND(r.wall_clip, r.super_jump_feather) if glitched else False,
        "LOCK": FOUND(key, lay.lock_count()),
        **{f"LOCK#{n}": FOUND(key, n) for n in range(1, lay.lock_count() + 1)},   # je Schloss, siehe _lock_req
        "BOMB": BOMB,
        "FEATHER": FEATHER,
        "FEATHER_HOOKSHOT": OR(FEATHER, HOOKSHOT),
        "CRYSTAL": FEATHER if options.bowwow != "normal" else SWORD,
        "GEL": r.enemy_requirements["GEL"],
        "KEESE": r.enemy_requirements["KEESE"],
        "HARDHATKILL": r.enemy_requirements["HARDHAT_BEETLE"],
        "HARDHAT": OR(r.enemy_requirements["HARDHAT_BEETLE"], r.push_hardhat),
        "MAPCHEST": mapchest,
        "MOLDORMCHEST": OR(r.enemy_requirements["MINI_MOLDORM"], SHIELD),
        "THREEOFAKIND": r.enemy_requirements["THREE_OF_A_KIND"],
        "SPIKEDBEETLE": spiked,
        "MINIBOSS": mb,
        "MINIBOSS_C1": mb_c1,
        "MINIBOSS_C2": mb_c2,
        "BOSS": boss,
        "NIGHTMARE": nightmare,
        "BOSS_NIGHTMARE": AND(boss, nightmare),
        "SWITCH": r.hit_switch,
        "FIRE": r.fire,
        "BRACELET": POWER_BRACELET,
        "BOO": OR(r.fire, r.enemy_requirements["BOO_BUDDY"]),
        "MIMIC": r.enemy_requirements["MASKED_MIMIC_GORIYA"],
        "STALFOSDROP": AND(r.enemy_requirements["STALFOS_EVASIVE"], r.enemy_requirements["STALFOS_AGGRESSIVE"]),
        "BOMB_OR_SPIN": OR(BOMB, SWORD),
        # D3
        "BOOTS": PEGASUS_BOOTS,
        "FEATHER_BOOTS": AND(FEATHER, PEGASUS_BOOTS),
        "CHEST151": AND(r.enemy_requirements["GEL"], r.enemy_requirements["MOBLIN_SWORD"], r.enemy_requirements["BOUNCING_BOMBITE"]),
        "HIDINGZOL": r.enemy_requirements["HIDING_ZOL"],
        "GEL": r.enemy_requirements["GEL"],
        "ZOL": r.enemy_requirements["ZOL"],
        "ZOLGEL": AND(r.enemy_requirements["ZOL"], r.enemy_requirements["GEL"]),
        "STALFOSAGG": r.enemy_requirements["STALFOS_AGGRESSIVE"],
        "CHEST14E": AND("D3_GEL_CLEAR", r.enemy_requirements["STALFOS_EVASIVE"]),
        # 144: Truhe im Zaun-Gang. Gegner von oben aus besiegen (Bogen, Bumerang, Bomben, L2-Schwertstrahl) ...
        "RANGED144": OR(BOW, BOOMERANG, BOMB, r.sword_beam),
        # ... oder unten besiegen und ohne Etagenwechsel zum Zaun-Gang laufen (SAME_FLOOR)
        "KILL144": AND(r.enemy_requirements["ZOL"], r.enemy_requirements["STALFOS_AGGRESSIVE"]),
        "SWITCH3": "SWITCH3",
        "DROP154": AND(r.enemy_requirements["STALFOS_AGGRESSIVE"], r.enemy_requirements["MOBLIN"]),
        "DROP158": AND(r.enemy_requirements["HIDING_ZOL"], r.enemy_requirements["MOBLIN"], OR(r.enemy_requirements["PAIRODD"], BOOMERANG)),
        "DROP155": AND(r.enemy_requirements["HIDING_ZOL"], OR(r.enemy_requirements["PAIRODD"], BOOMERANG)),
        "DROP148": AND(r.enemy_requirements["HIDING_ZOL"], r.enemy_requirements["PAIRODD"]),
        "TIMERROOM": AND(r.enemy_requirements["HIDING_ZOL"], r.enemy_requirements["TIMER_BOMBITE"]),
        "BOUNCINGBOMBITE": r.enemy_requirements["BOUNCING_BOMBITE"],
        "PAIRODD": r.enemy_requirements["PAIRODD"],
        "MIMICDROP": AND(r.enemy_requirements["MASKED_MIMIC_GORIYA"], FEATHER, r.hit_switch),
        "ORDERCHEST": AND(r.enemy_requirements["KEESE"], r.enemy_requirements["MOBLIN"], OR(r.enemy_requirements["POLS_VOICE"], POWER_BRACELET)),
        "POTROOM_BRACELET": AND(OR(POWER_BRACELET, r.enemy_requirements["POLS_VOICE"]), r.enemy_requirements["ZOL"], POWER_BRACELET),
        "POTROOM": AND(OR(POWER_BRACELET, r.enemy_requirements["POLS_VOICE"]), r.enemy_requirements["ZOL"]),
        # D4
        "FLIPPERS": FLIPPERS,
        "BOMB_OR_FLIPPERS": OR(BOMB, FLIPPERS),
        "PITKEY_FLIPPERS": AND("D4_PITKEY", FLIPPERS),
        "BEETLEZOL": AND(spiked, r.enemy_requirements["ZOL"]),
        "PUZZLE4": AND("D4_PUZZLE_CLUE", OR(AND(FEATHER, PEGASUS_BOOTS), FLIPPERS)),
        "TIGHTJUMP": AND(FEATHER, r.tight_jump) if options.logic in ("hard", "glitched", "hell") else False,
        # D0 (Farb-Dungeon)
        "GHOULS": AND(r.enemy_requirements["COLOR_GHOUL_GREEN"], r.enemy_requirements["COLOR_GHOUL_RED"]),
        "GHOULS3": AND(r.enemy_requirements["COLOR_GHOUL_GREEN"], r.enemy_requirements["COLOR_GHOUL_RED"], r.enemy_requirements["COLOR_GHOUL_BLUE"]),
        "COLORSWITCH": r.hit_switch_color,
        "BRACELET_HOOKSHOT": AND(POWER_BRACELET, r.attack_hookshot),
        "ZOLS": AND(r.enemy_requirements["ZOL"], r.enemy_requirements["HIDING_ZOL"]),
        "SWITCH_OR_FEATHER": OR(r.hit_switch, FEATHER),
        "SWITCH_D0": OR(r.hit_switch, AND(PEGASUS_BOOTS, FEATHER), AND(FEATHER, r.tight_jump)) if options.logic in ("hard", "glitched", "hell")
            else OR(r.hit_switch, AND(PEGASUS_BOOTS, FEATHER)),   # D0 304: Schalter mit beliebiger Waffe, über die Blöcke zurück (wie LADXR; Hard: Quersprung)
        # D5
        "HOOKSHOT": HOOKSHOT,
        "HOOKSHOT_FEATHER": AND(HOOKSHOT, FEATHER),
        "FEATHER_BRACELET": AND(FEATHER, POWER_BRACELET),   # D2 122: Topf heben, über die Grube springen
        "SWORD": SWORD,
        "IRONMASK": r.enemy_requirements["IRON_MASK"],
        "MASTERSTALFOS": r.enemy_requirements["MASTER_STALFOS"],
        "MS3": AND("MS1_KILL", "MS2_KILL", r.enemy_requirements["MASTER_STALFOS"]),
        "MS4": AND("MS3_KILL", r.enemy_requirements["MASTER_STALFOS"]),
        "D5ZOL": AND(r.enemy_requirements["HIDING_ZOL"], OR(POWER_BRACELET, SWORD)),
        # D6
        "L2BRACELET": COUNT(POWER_BRACELET, 2),
        "WIZROBE": r.enemy_requirements["WIZROBE"],
        "WIZROBE_OR_BOW": OR(r.enemy_requirements["WIZROBE"], BOW),
        "D6WIZ": "D6_THREE_WIZROBE_CLEAR",
        "POLS": r.enemy_requirements["POLS_VOICE"],
        "DODONGO": r.miniboss_requirements["DODONGO"],
        "STAR": r.enemy_requirements["STAR"],
        "MOLDWIZ": AND(r.enemy_requirements["MINI_MOLDORM"], r.enemy_requirements["WIZROBE"]),
        "IRONMASK_KEESE": AND(r.enemy_requirements["IRON_MASK"], r.enemy_requirements["KEESE"]),
        # D8
        "VIRE": r.enemy_requirements["VIRE"],
        "SNAKE": r.enemy_requirements["SNAKE"],
        "VIRE_SNAKE": AND(r.enemy_requirements["VIRE"], r.enemy_requirements["SNAKE"]),
        "VIRE_DROP": r.attack_hookshot_no_bomb,
        "GIBDO": r.enemy_requirements["GIBDO"],
        "HINOX": r.miniboss_requirements["HINOX"],
        "COLLAPSE": FOUND("D7_PILLAR", 4),
        "LIKELIKE": r.enemy_requirements["LIKE_LIKE"],
        "ROLLINGBONES": r.miniboss_requirements["ROLLING_BONES"],
        "SMASHER": r.miniboss_requirements["SMASHER"],
        "CUEBALL": AND(FEATHER, r.miniboss_requirements["CUE_BALL"]),
        "MIMIC_FEATHER": AND(r.enemy_requirements["MIMIC"], FEATHER),
        "FEATHER_ROD": AND(FEATHER, MAGIC_ROD),
        "FEATHER_AND_HOOKSHOT": AND(FEATHER, HOOKSHOT),
        "ROD": MAGIC_ROD,
        "BOW": BOW,
        "BOSSFEATHER": AND(FEATHER, boss),
        "BOOTSFEATHER_HARD": AND(FEATHER, PEGASUS_BOOTS) if options.logic in ("hard", "glitched", "hell") else False,
    }


def _route_requirements(data, lay):
    """D7: Bedingungen, die vom Layout abhängen (Kugel zu den Säulen, Truhe der Drei Gleichen):
    Grundbedingungen plus die Items des Wegs ohne Etagenwechsel (siehe layout.route_requirements)."""
    if not hasattr(data, "ROUTES"):
        return {}
    from doorshuffle.layout import route_requirements
    item = {"FEATHER": FEATHER, "BOMB": BOMB, "HOOKSHOT": HOOKSHOT, "BRACELET": POWER_BRACELET}
    out = {}
    for name, (base, combos) in route_requirements(data, lay).items():
        opts = [AND(*[item.get(x, x) for x in list(base) + list(c)]) for c in combos]
        out[name] = (opts[0] if len(opts) == 1 else OR(*opts)) if opts else False
    return out


def dungeon_nr(data):
    """Dungeon-Nummer für Logik und Items: 1-8, 0 = Farb-Dungeon."""
    return getattr(data, "DUNGEON_NR", data.DUNGEON + 1)


class DoorShuffleDungeon:
    def __init__(self, options, world_setup, r, dungeon):
        lay = world_setup.door_layouts[dungeon]
        data = lay.data
        dnr = dungeon_nr(data)
        REQ = _requirements(options, world_setup, r, data, lay)
        # Schalterblock-Stellung (D6): jeder Bereich zweimal, Stellung 0 und 1; sonst nur eine Stellung
        states = (0, 1) if getattr(data, "PEG_STATES", False) else (0,)
        loc = {}
        for uname, u in data.UNITS.items():
            for area in u["areas"]:
                for st in states:
                    loc[(uname, area, st)] = Location(f"D{dnr} {uname}/{area}" + (f"/S{st}" if len(states) > 1 else ""), dungeon=dnr)
        self.entrance = loc[data.ENTRANCE + (0,)]
        self.entrance.name = f"D{dnr} Entrance"

        def link(a, b, fwd, back, tbl=loc):
            for st in states:
                # Durchgang über Schalterblöcke nur in der Stellung, in der diese Blöcke unten sind
                pf, f = peg_split(fwd)
                pk, k = peg_split(back)
                if pf is not None and pf != st:
                    f = False
                if pk is not None and pk != st:
                    k = False
                fr = REQ[f] if f is not False else False
                br = REQ[k] if k is not False else False
                if fr is False and br is False:
                    continue
                if fr is False:
                    tbl[b + (st,)].connect(tbl[a + (st,)], br, back=False)
                else:
                    tbl[a + (st,)].connect(tbl[b + (st,)], fr, back=br)

        def attach(area_key, target, req):
            for st in states:
                loc[area_key + (st,)].connect(target, req, back=False)

        # Instrumente-Räume gemischt: jedes Schloss verlangt nur so viele Schlüssel wie nötig (layout.lock_needs), sonst alle
        needs = lock_needs(data, lay) if hasattr(data, "BOSS_EXIT") else {}

        def _lock_req(req, lock):
            return req + f"#{needs[lock]}" if lock in needs and isinstance(req, str) and peg_split(req)[1] == "LOCK" else req

        flags = {}
        spots = {}
        for uname, u in data.UNITS.items():
            for n, (a, b, fwd, back) in enumerate(u["inner"]):
                link((uname, a), (uname, b), *(_lock_req(q, ("block", uname, n)) for q in (fwd, back)))
            for area, kind, room, req in u["checks"]:
                if kind == "owl":
                    if options.owlstatues not in ("dungeon", "both"):
                        continue
                    item = OwlStatue(room)
                    rq = [STONE_BEAK0, STONE_BEAK1, STONE_BEAK2, STONE_BEAK3, STONE_BEAK4, STONE_BEAK5, STONE_BEAK6, STONE_BEAK7, STONE_BEAK8][dnr]
                else:
                    if kind == "flag":
                        attach((uname, area), Location(dungeon=dnr).add(KeyLocation(room)), REQ[req])
                        flags[room] = flags.get(room, 0) + 1
                        continue
                    if kind == "hookshotdrop":
                        item = HookshotDrop()
                    else:
                        item = {"owchest": Chest, "owheart": HeartPiece, "chest": DungeonChest, "droppedkey": DroppedKey, "fairy": TunicFairy,
                                "heart": HeartContainer, "instrument": Instrument}[kind](room)
                    rq = REQ[req]
                spot = (Location() if kind in ("owchest", "owheart") else Location(dungeon=dnr)).add(item)   # Floß-Insel, Tal Tal: außerhalb
                attach((uname, area), spot, rq)
                spots[room] = spot
                if kind in ("instrument", "fairy"):
                    self.final_room = spot
        # Kristallschalter: Stellung wechseln
        if len(states) > 1:
            for un, ar in getattr(data, "SWITCHES", ()):
                loc[(un, ar, 0)].connect(loc[(un, ar, 1)], REQ["SWITCH"], back=REQ["SWITCH"])
        for a, b, typ in lay.connections:
            ua, sa = lay.slot(a)
            ub, sb = lay.slot(b)
            link((ua, sa[5]), (ub, sb[5]), *(_lock_req(q, ("tür", a, b)) for q in link_reqs(data, typ)))
        for fl in data.FIXED_LINKS:
            req = fl[2] if len(fl) > 2 else None
            back = fl[3] if len(fl) > 3 else req
            link(fl[0], fl[1], req, back)
        for p in data.PORTALS:
            link(p[0], p[1], p[2], False)

        # SAME_FLOOR (D3 144): Gegner besiegen, dann ohne Treppe/Etagenwechsel zur Truhe, bevor sie wieder erscheinen.
        # Das Spiel merkt sich nur 6 Räume (01:5F02): höchstens MAX_DOORS Übergänge bis zurück in den Raum. Eigene Kopie
        # des Dungeons ohne Treppen und Portale, je Zahl der Übergänge eine Ebene; angelegt werden nur Bereiche, die auf
        # einem genügend kurzen Weg liegen.
        MAX_DOORS = 6
        for start, targets, killreq, room in getattr(data, "SAME_FLOOR", ()):
            edges = {}   # Bereich -> [(Ziel, Bedingung, Übergänge)]

            def edge(a, b, req, doors):
                peg, rest = peg_split(req)
                rq = REQ[rest] if rest is not False else False
                if rq is not False:
                    for st in states:
                        if peg is None or peg == st:
                            edges.setdefault(a + (st,), []).append((b + (st,), rq, doors))
            for uname, u in data.UNITS.items():
                for n, (a, b, fwd, back) in enumerate(u["inner"]):
                    edge((uname, a), (uname, b), _lock_req(fwd, ("block", uname, n)), 0)
                    edge((uname, b), (uname, a), _lock_req(back, ("block", uname, n)), 0)
            if len(states) > 1:
                for sw in getattr(data, "SWITCHES", ()):
                    for st in states:
                        edges.setdefault(tuple(sw) + (st,), []).append((tuple(sw) + (1 - st,), REQ["SWITCH"], 0))
            for a, b, typ in lay.connections:
                ua, sa = lay.slot(a)
                ub, sb = lay.slot(b)
                req, back = (_lock_req(q, ("tür", a, b)) for q in link_reqs(data, typ))
                edge((ua, sa[5]), (ub, sb[5]), req, 1)
                edge((ub, sb[5]), (ua, sa[5]), back, 1)
            back_edges = {}
            for n, lst in edges.items():
                for m, rq, doors in lst:
                    back_edges.setdefault(m, []).append((n, rq, doors))

            def distances(graph, first):
                dist = {n: 0 for n in first}
                level = list(first)
                for step in range(MAX_DOORS + 1):
                    later = []
                    while level:
                        n = level.pop()
                        for m, _, doors in graph.get(n, ()):
                            if m not in dist and not doors:
                                dist[m] = step
                                level.append(m)
                            elif doors:
                                later.append(m)
                    if step < MAX_DOORS:
                        for m in later:
                            if m not in dist:
                                dist[m] = step + 1
                                level.append(m)
                return dist
            fwd_dist = distances(edges, [start + (st,) for st in states])
            back_dist = distances(back_edges, [t + (st,) for t in targets for st in states])
            layer = {(n, i): Location(dungeon=dnr) for n in fwd_dist if n in back_dist
                     for i in range(fwd_dist[n], MAX_DOORS - back_dist[n] + 1)}
            for (n, i), here in layer.items():
                for m, rq, doors in edges.get(n, ()):
                    if (m, i + doors) in layer:
                        here.connect(layer[m, i + doors], rq, back=False)
                if n[:2] in targets:
                    here.connect(spots[room], None, back=False)
            for st in states:
                if (start + (st,), 0) in layer:
                    loc[start + (st,)].connect(layer[start + (st,), 0], REQ[killreq], back=False)

        # Merker, die der Item-Pool für diesen Dungeon erwartet (itempool.STATIC_DUNGEON_ITEMS), die das
        # Door-Shuffle-Layout aber nicht braucht (z.B. D3_BOMBWALL, D4_BOSS_CLEAR): trotzdem anlegen,
        # sonst stimmt die Anzahl der Item-Plätze nicht. *_BOSS_CLEAR beim Boss, alles andere am Eingang.
        import itempool
        if hasattr(data, "SOURCE"):
            # "Full": Merker-Räume können in anderen Dungeons liegen; die Namen gehören zu ihrem Herkunfts-Dungeon
            flags = {}
            for other in world_setup.door_layouts.values():
                if hasattr(other.data, "SOURCE"):
                    for u in other.data.UNITS.values():
                        for c in u["checks"]:
                            if c[1] == "flag":
                                flags[c[2]] = flags.get(c[2], 0) + 1
        for name, count in itempool.STATIC_DUNGEON_ITEMS.get(dnr, {}).items():
            if name == "SWITCH7B_RANGE" and options.logic == "casual":
                continue   # nimmt itempool bei Casual aus dem Pool
            for _ in range(count - flags.get(name, 0)):
                at = self.final_room if name.endswith("_BOSS_CLEAR") and hasattr(self, "final_room") else self.entrance
                at.connect(Location(dungeon=dnr).add(KeyLocation(name)), None, back=False)
