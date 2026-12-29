import copy
from rom import ROM
from pointerTable import PointerTable
from assembler import ASM
from entranceInfo import ENTRANCE_INFO


def _roomsReadByTrackers(base, count):
    """
        The Magpie autotracker reads the entrances, bosses and minibosses from the rom, with a LADXR version that does not know
        RoomOverflow. It fails if one of these rooms is in an overflow bank, so they are stored first, in their home bank.
    """
    from patches.enemies import BOSS_ROOMS, MINIBOSS_ROOMS
    rooms = {info.target for info in ENTRANCE_INFO.values()} | {info.room for info in ENTRANCE_INFO.values()}
    rooms |= {info.alt_room for info in ENTRANCE_INFO.values()} | set(BOSS_ROOMS) | set(MINIBOSS_ROOMS.values())
    return {room - base for room in rooms if isinstance(room, int) and base <= room < base + count}


class Texts(PointerTable):
    END_OF_DATA = (0xfe, 0xff)

    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x2B0,
            "pointers_addr": 1,
            "pointers_bank": 0x1C,
            "banks_addr": 0x741,
            "banks_bank": 0x1C,
        })


class Entities(PointerTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x320,
            "pointers_addr": 0,
            "pointers_bank": 0x16,
            "data_bank": 0x16,
        })

class RoomsTable(PointerTable):
    HEADER = 2

    def _readData(self, rom, bank_nr, pointer):
        bank = rom.banks[bank_nr]
        start = pointer
        pointer += self.HEADER
        while bank[pointer] != 0xFE:
            obj_type = (bank[pointer] & 0xF0)
            if obj_type == 0xE0:
                pointer += 5
            elif obj_type == 0xC0 or obj_type == 0x80:
                pointer += 3
            else:
                pointer += 2
        pointer += 1
        self._addStorage(bank_nr, start, pointer)
        return bank[start:pointer]


class RoomOverflow:
    """
        Extra storage for indoor room data that does not fit in its home bank ($0A or $0B).
        Room pointers are always $4000-$7FFF, so bit 15 is free to mark a room that lives in an overflow bank,
        and bit 14 then selects which one:
            $4000-$7FFF: home bank, as in the original game
            $8000-$BFFF: bank $3C
            $C000-$FFFF: bank $3D
        The game side of this is patched in by patchRoomLoader.
    """
    BANKS = (0x3C, 0x3D)
    STORAGE = ((0x3C, 0x2C00, 0x4000), (0x3D, 0x2600, 0x3200))   # 3D:3200-3FFF: item names (patches/bank3e.py)
    CODE_ADDR = 0x00E0
    # Room identity (patches/roomMix.py): a room that was moved to another place keeps its original number and dungeon
    # for all code that checks for specific rooms or dungeons. Table in bank $3C: original room (low byte) and map,
    # for $100-$2FF, and behind the code for the color dungeon ($300-$31F). LoadRoom copies it to two HRAM bytes that
    # the original game never uses.
    IDENTITY_TABLE = 0x2C00
    IDENTITY_CODE = 0x3000
    IDENTITY_TABLE_COLOR = 0x3060
    IDENTITY_END = 0x30A0
    HRAM_ROOM = 0xFFCA
    HRAM_MAP = 0xFFFC

    def __init__(self, rom):
        self.__free = []
        self.__done = {}
        self.identity = None  # (original rooms, original maps), one byte for each of $100-$31F
        # True if this rom was already saved with overflow support, the overflow area is then ours to overwrite.
        self.__patched = rom.banks[0x00][self.CODE_ADDR] != 0x00

    @classmethod
    def bankFromPointer(cls, pointer):
        return cls.BANKS[(pointer >> 14) & 1]

    def reset(self, rom):
        self.__free = [[bank, start, end] for bank, start, end in self.STORAGE]
        if self.identity is not None:
            self.__free[0][1] = self.IDENTITY_END
        self.__done = {}
        for bank, start, end in self.STORAGE:
            assert self.__patched or not any(rom.banks[bank][start:end]), "Room overflow area in bank $%02X is already in use" % (bank)
            rom.banks[bank][start:end] = bytes(end - start)
        self.__patched = True
        if self.identity is not None:
            self.__writeIdentity(rom)

    def __writeIdentity(self, rom):
        rooms, maps = self.identity
        assert len(rooms) == 0x220 and len(maps) == 0x220
        rom.banks[0x3C][self.IDENTITY_TABLE:self.IDENTITY_TABLE + 0x400] = bytes(rooms[:0x200]) + bytes(maps[:0x200])
        rom.banks[0x3C][self.IDENTITY_TABLE_COLOR:self.IDENTITY_TABLE_COLOR + 0x40] = bytes(rooms[0x200:]) + bytes(maps[0x200:])
        code = ASM("""
            push bc
            ldh  a, [$FFF7]      ; hMapId
            cp   $FF
            jr   z, color        ; color dungeon
            ld   hl, $%04X
            sub  $06
            cp   $14
            jr   nc, indoorA
            inc  h
        indoorA:
            ldh  a, [$FFF6]      ; hMapRoom
            ld   l, a
            ld   a, [hl]
            ldh  [$%04X], a
            inc  h
            inc  h
            ld   a, [hl]
            cp   $FE             ; not a dungeon room
            jr   nz, setMap
            ldh  a, [$FFF7]
            jr   setMap
        color:
            ldh  a, [$FFF6]      ; hMapRoom
            add  a, $%02X
            ld   l, a
            ld   h, $%02X
            ld   a, [hl]
            ldh  [$%04X], a
            ld   a, l
            add  a, $20
            ld   l, a
            ld   a, [hl]
        setMap:
            ldh  [$%04X], a
            pop  bc
            ; Room pointer, see bankFromPointer
            ld   a, b
            rlca
            ret  nc
            rlca
            and  $01
            or   $3C
            ldh  [$FFE8], a
            res  7, b
            set  6, b
            ret
        """ % (0x4000 + self.IDENTITY_TABLE, self.HRAM_ROOM, self.IDENTITY_TABLE_COLOR & 0xFF,
               0x40 + (self.IDENTITY_TABLE_COLOR >> 8), self.HRAM_ROOM, self.HRAM_MAP))
        code = bytes.fromhex(code.decode("ascii"))
        assert len(code) <= self.IDENTITY_TABLE_COLOR - self.IDENTITY_CODE
        rom.banks[0x3C][self.IDENTITY_CODE:self.IDENTITY_CODE + len(code)] = code

    def add(self, rom, data):
        if data in self.__done:
            return self.__done[data]
        for st in self.__free:
            bank, start, end = st
            if end - start >= len(data):
                rom.banks[bank][start:start+len(data)] = data
                st[1] += len(data)
                pointer = 0x8000 | (self.BANKS.index(bank) << 14) | start
                self.__done[data] = pointer
                return pointer
        assert False, "Not enough room in the room overflow banks: %s" % (self.__free)

    def patchRoomLoader(self, rom):
        """Teach LoadRoom (bank 0) about the overflow banks. Only indoor rooms, the overworld path is unchanged."""
        # Select bank and pointer table for indoor rooms. The original code shares the pointer lookup with the
        # overworld, we need our own for indoor rooms. This code is written a bit tighter to make that fit.
        rom.patch(0x00, 0x31A6, ASM("""
            ld   hl, $4000
            ldh  a, [$FFF7]
            cp   $1A
            jr   nc, $75
            cp   $06
            jr   c, $71
            ld   a, $0B
            ld   [$2100], a
            ldh  [$FFE8], a
            ld   hl, $4000
            jr   $65
        """), ASM("""
            ldh  a, [$FFF7] ; hMapId
            sub  $06
            cp   $14
            jr   nc, indoorA
            ld   a, $0B
            ldh  [$FFE8], a ; hRoomBank
            ld   [$2100], a
        indoorA:
            ld   hl, $4000
            add  hl, bc     ; $31B8, the color dungeon enters here with its own pointer table
            ldi  a, [hl]
            ld   c, a
            ld   b, [hl]
            jp   $%04X
        """ % (self.CODE_ADDR)))
        rom.patch(0x00, 0x318C, ASM("jp $3224"), ASM("jp $31B8"))
        if self.identity is not None:
            self.__patchIdentityLoader(rom)
            return
        # bc = room pointer. Switch to the overflow bank if needed, and continue parsing the room at $323A
        code = ASM("""
            ld   a, b
            rlca
            jr   nc, done
            rlca
            and  $01
            or   $3C
            ldh  [$FFE8], a ; hRoomBank, the bank is restored from this after loading the room template
            ld   [$2100], a
            res  7, b
            set  6, b
        done:
            jp   $323A
        """)
        rom.patch(0x00, self.CODE_ADDR, "00" * (len(code) // 2), code)

    def __patchIdentityLoader(self, rom):
        addr = self.CODE_ADDR
        # Indoor rooms: bank $3C looks up the identity and decodes the room pointer
        code = ASM("""
            ld   a, $3C
            ld   [$2100], a
            call $%04X
            ldh  a, [$FFE8]
            ld   [$2100], a
            jp   $323A
        """ % (0x4000 + self.IDENTITY_CODE))
        assert len(code) == 2 * 16
        # $00F0: identity of rooms that never move (overworld, alternative goriya room): the room itself. Returns a = hMapRoom
        code += ASM("ldh a, [$FFF7]\nldh [$%04X], a\nldh a, [$FFF6]\nldh [$%04X], a\nret" % (self.HRAM_MAP, self.HRAM_ROOM))
        assert len(code) == 2 * 25
        # $00F9: alternative goriya room, skips the normal pointer lookup
        code += ASM("call $%04X\njp $323A" % (addr + 16))
        rom.patch(0x00, addr, "00" * (len(code) // 2), code)
        rom.patch(0x00, 0x31A3, ASM("jp $323A"), ASM("jp $%04X" % (addr + 25)))
        # Overworld rooms. $322F is the entry for the alternative overworld rooms.
        rom.patch(0x00, 0x3224, ASM("""
            add  hl, bc
            ldi  a, [hl]
            ld   c, a
            ld   a, [hl]
            ld   b, a
            ld   a, [$DBA5]
            and  a
            jr   nz, $0B
            ldh  a, [$FFF6]
            cp   $80
            jr   c, $05
            ld   a, $1A
            ld   [$2100], a
        """), ASM("""
            add  hl, bc
            ldi  a, [hl]
            ld   c, a
            ld   b, [hl]
            call $%04X           ; $3228
            jr   $04
            nop
            nop
            jr   $F7             ; $322F -> $3228
            cp   $80             ; $3231
            jr   c, $05
            ld   a, $1A
            ld   [$2100], a
        """ % (addr + 16)))


class RoomsOverworldTop(RoomsTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x080,
            "pointers_addr": 0x000,
            "pointers_bank": 0x09,
            "data_bank": 0x09,
            "alt_pointers": {
                "Alt06": (0x00, 0x31FD),
                "Alt0E": (0x00, 0x31CD),
                "Alt1B": (0x00, 0x320D),
                "Alt2B": (0x00, 0x321D),
                "Alt79": (0x00, 0x31ED),
            }
        })


class RoomsOverworldBottom(RoomsTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x080,
            "pointers_addr": 0x100,
            "pointers_bank": 0x09,
            "data_bank": 0x1A,
            "alt_pointers": {
                "Alt8C": (0x00, 0x31DD),
            }
        })


class RoomsIndoorA(RoomsTable):
    # TODO: The color dungeon tables are in the same bank, but the pointer table is after the room data.
    def __init__(self, rom, overflow):
        super().__init__(rom, {
            "count": 0x100,
            "pointers_addr": 0x000,
            "pointers_bank": 0x0A,
            "data_bank": 0x0A,
            "overflow": overflow,
            "home_first": _roomsReadByTrackers(0x100, 0x100),
            "alt_pointers": {
                "Alt1F5": (0x00, 0x31A1),
            }
        })


class RoomsIndoorB(RoomsTable):
    # Most likely, this table can be expanded all the way to the end of the bank,
    # giving a few 100 extra bytes to work with.
    def __init__(self, rom, overflow):
        super().__init__(rom, {
            "count": 0x0FF,
            "pointers_addr": 0x000,
            "pointers_bank": 0x0B,
            "data_bank": 0x0B,
            "overflow": overflow,
            "home_first": _roomsReadByTrackers(0x200, 0x0FF),
        })


class RoomsColorDungeon(RoomsTable):
    def __init__(self, rom, overflow):
        super().__init__(rom, {
            "count": 0x016,
            "pointers_addr": 0x3B77,
            "pointers_bank": 0x0A,
            "data_bank": 0x0A,
            "overflow": overflow,
            "home_first": _roomsReadByTrackers(0x300, 0x016),
            "expand_to_end_of_bank": True
        })


class BackgroundTable(PointerTable):
    def _readData(self, rom, bank_nr, pointer):
        bank = rom.banks[bank_nr]
        start = pointer
        while bank[pointer] != 0x00:
            addr = bank[pointer] << 8 | bank[pointer + 1]
            amount = (bank[pointer + 2] & 0x3F) + 1
            repeat = (bank[pointer + 2] & 0x40) == 0x40
            vertical = (bank[pointer + 2] & 0x80) == 0x80
            pointer += 3
            if not repeat:
                pointer += amount
            if repeat:
                pointer += 1
        pointer += 1
        self._addStorage(bank_nr, start, pointer)
        return bank[start:pointer]


class BackgroundTilesTable(BackgroundTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x26,
            "pointers_addr": 0x052B,
            "pointers_bank": 0x20,
            "data_bank": 0x08,
            "expand_to_end_of_bank": True
        })


class BackgroundAttributeTable(BackgroundTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x26,
            "pointers_addr": 0x1C4B,
            "pointers_bank": 0x24,
            "data_bank": 0x24,
            "expand_to_end_of_bank": True
        })


class OverworldRoomSpriteData(PointerTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x100,
            "pointers_addr": 0x30D3,
            "pointers_bank": 0x20,
            "data_bank": 0x20,
            "data_addr": 0x33F3,
            "data_size": 4,
            "claim_storage_gaps": True,
        })


class IndoorRoomSpriteData(PointerTable):
    def __init__(self, rom):
        super().__init__(rom, {
            "count": 0x220,
            "pointers_addr": 0x31D3,
            "pointers_bank": 0x20,
            "data_bank": 0x20,
            "data_addr": 0x363B,
            "data_size": 4,
            "claim_storage_gaps": True,
        })


class ROMWithTables(ROM):
    def __init__(self, filestream):
        super().__init__(filestream)
        # Optional last step before saving. Runs on a copy, so this object keeps the state before it.
        self.finalize = None

        # Ability to patch any text in the game with different text
        self.texts = Texts(self)
        # Ability to modify rooms
        self.entities = Entities(self)
        self.rooms_overworld_top = RoomsOverworldTop(self)
        self.rooms_overworld_bottom = RoomsOverworldBottom(self)
        self.room_overflow = RoomOverflow(self)
        self.rooms_indoor_a = RoomsIndoorA(self, self.room_overflow)
        self.rooms_indoor_b = RoomsIndoorB(self, self.room_overflow)
        self.rooms_color_dungeon = RoomsColorDungeon(self, self.room_overflow)
        self.room_sprite_data_overworld = OverworldRoomSpriteData(self)
        self.room_sprite_data_indoor = IndoorRoomSpriteData(self)

        # Backgrounds for things like the title screen.
        self.background_tiles = BackgroundTilesTable(self)
        self.background_attributes = BackgroundAttributeTable(self)

    def save(self, filename, *, name=None):
        if self.finalize is not None:
            finalize, self.finalize = self.finalize, None
            target = copy.deepcopy(self)
            self.finalize = finalize
            finalize(target)
            target.save(filename, name=name)
            return
        self.texts.store(self)
        self.entities.store(self)
        self.rooms_overworld_top.store(self)
        self.rooms_overworld_bottom.store(self)
        self.room_overflow.reset(self)
        self.room_overflow.patchRoomLoader(self)
        self.rooms_indoor_a.store(self)
        self.rooms_indoor_b.store(self)
        self.rooms_color_dungeon.store(self)
        leftover_storage = self.room_sprite_data_overworld.store(self)
        self.room_sprite_data_indoor.addStorage(leftover_storage)
        self.patch(0x00, 0x0DFA, ASM("ld hl, $763B"), ASM("ld hl, $%04x" % (leftover_storage[0]["start"] | 0x4000)))
        self.room_sprite_data_indoor.adjustDataStart(leftover_storage[0]["start"])
        self.room_sprite_data_indoor.store(self)
        self.background_tiles.store(self)
        self.background_attributes.store(self)
        super().save(filename, name=name)
