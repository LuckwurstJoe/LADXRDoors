from roomEditor import RoomEditor, ObjectWarp
import worldSetup


def changeEntrances(rom, mapping):
    warp_to = {}
    warp_from_rooms = {}
    warp_vanilla = {}
    for key in mapping.keys():
        if key.endswith(":inside"):
            continue
        info = worldSetup.ENTRANCE_INFO[key]
        re = RoomEditor(rom, info.alt_room if info.alt_room is not None else info.room)
        warp = re.getWarps()[info.index if info.index not in (None, "all") else 0]
        warp_to[f"{key}:inside"] = warp
        warp_vanilla[key] = warp.room
        assert info.target == warp.room, "%s != %03x" % (key, warp.room)
        warp_from_rooms[f"{key}:inside"] = [info.target]
        if info.instrument_room:
            warp_from_rooms[f"{key}:inside"].append(info.instrument_room)

        re = RoomEditor(rom, warp.room)
        for warp in re.getWarps():
            if warp.room == info.room:
                warp_to[key] = warp
                warp_vanilla[f"{key}:inside"] = warp.room
        assert key in warp_to, "Missing warp to outdoor on %s" % (key)

        warp_from_rooms[key] = [info.room]
        if info.alt_room:
            warp_from_rooms[key].append(info.alt_room)

    # First collect all the changes we need to do per room
    changes_per_room = {}
    def addChange(source_room, target_room, new_warp):
        if source_room not in changes_per_room:
            changes_per_room[source_room] = {}
        changes_per_room[source_room][target_room] = new_warp
    for key, target in mapping.items():
        # Change the entrance to point to the new indoor room
        for room in warp_from_rooms[key]:
            addChange(room, warp_vanilla[key], warp_to[target])

    # Finally apply the changes, we need to do this once per room to prevent A->B->C issues.
    for room, changes in changes_per_room.items():
        re = RoomEditor(rom, room)
        for idx, obj in enumerate(re.objects):
            if isinstance(obj, ObjectWarp) and obj.room in changes:
                re.objects[idx] = changes[obj.room].copy()
        re.store(rom)


# Dungeon dive: the room of its small overworld that has the entrance of each dungeon (patches/overworld/dive)
DIVE_ROOMS = {"d1": 0xA1, "d2": 0x91, "d3": 0x93, "d4": 0x81, "d5": 0x83, "d6": 0x73, "d7": 0x62, "d8": 0x71, "d0": 0xA3}


def _diveWarp(rom, room):
    """The dungeon entrance in this room (None if there is not exactly one)"""
    targets = {worldSetup.ENTRANCE_INFO[key].target for key in DIVE_ROOMS}
    warps = [(re, idx) for re in [RoomEditor(rom, room)] for idx, obj in enumerate(re.objects)
             if isinstance(obj, ObjectWarp) and obj.room in targets]
    return warps[0] if len(warps) == 1 else None


def changeDiveEntrances(rom, mapping):
    """Dungeon shuffle for dungeon dive (after createDungeonOnlyOverworld): same as changeEntrances, but with its own overworld"""
    into, out = {}, {}
    for key, room in DIVE_ROOMS.items():
        re, idx = _diveWarp(rom, room)
        into[key] = re.objects[idx].copy()
        info = worldSetup.ENTRANCE_INFO[key]
        assert into[key].room == info.target, "%s != %03x" % (key, into[key].room)
        out[key] = next(warp for warp in RoomEditor(rom, info.target).getWarps() if warp.room == room).copy()
    for key, room in DIVE_ROOMS.items():
        inside = mapping[key].partition(":")[0]
        re, idx = _diveWarp(rom, room)
        re.objects[idx] = into[inside].copy()
        re.store(rom)
        # The way back: from the entrance room and from the instrument room
        info = worldSetup.ENTRANCE_INFO[inside]
        for source in (info.target, info.instrument_room):
            re = RoomEditor(rom, source)
            for idx, obj in enumerate(re.objects):
                if isinstance(obj, ObjectWarp) and obj.room == DIVE_ROOMS[inside]:
                    re.objects[idx] = out[key].copy()
            re.store(rom)


def readDiveEntrances(rom):
    result = {}
    by_target = {worldSetup.ENTRANCE_INFO[key].target: key for key in DIVE_ROOMS}
    for key, room in DIVE_ROOMS.items():
        warp = _diveWarp(rom, room)
        if warp is None:
            return None   # not the dungeon dive overworld
        inside = by_target[warp[0].objects[warp[1]].room]
        result[key] = f"{inside}:inside"
        result[f"{inside}:inside"] = key
    return result


def readEntrances(rom):
    result = {}
    for key, info in worldSetup.ENTRANCE_INFO.items():
        re = RoomEditor(rom, info.alt_room if info.alt_room is not None else info.room)
        index = info.index if info.index not in (None, "all") else 0
        warps = re.getWarps()
        if index >= len(warps):
            continue
        warp = warps[index]
        for other_key, other_info in worldSetup.ENTRANCE_INFO.items():
            if warp.room == other_info.target:
                result[key] = f"{other_key}:inside"
            if (warp.room == other_info.room
                and (other_info.x == None
                     or (other_info.x == warp.target_x
                         and other_info.y == warp.target_y))):
                result[key] = other_key

        re = RoomEditor(rom, info.target)
        warps = re.getWarps()
        if not warps:
            continue
        warp = warps[0]
        for other_key, other_info in worldSetup.ENTRANCE_INFO.items():
            if warp.room == other_info.target:
                result[f"{key}:inside"] = f"{other_key}:inside"
            if (warp.room == other_info.room
                and (other_info.x == None
                     or (other_info.x == warp.target_x
                         and other_info.y == warp.target_y))):
                result[f"{key}:inside"] = other_key
    return result
