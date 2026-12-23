; Löcher mischen: Sturz durch ein Loch mit Warp (rst 8, Index $22), ersetzt 02:5136 bis 02:515E.
; Steht das Loch in der Tabelle (Bank $37 ab $7C00, siehe doorshuffle/dropdown.py), wird dessen Ziel eingesetzt.
; Sonst gilt das Original: gleiche Stelle im Raum darunter bzw. oben in der Seitenansicht.
; Einträge zu je 6 Bytes, Ende mit $80: Karte, Raum, Kachel (Reihe/Spalte, $FF = alle), Zielraum, X, Y
; (Y < $20: Zielraum ist eine Seitenansicht, z.B. unter dem Bossraum von D1)
DropdownFall:
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   z, .original
        ldh  a, [$FFF7]      ; hMapId
        ld   d, a
        ldh  a, [$FFF6]      ; hMapRoom
        ld   e, a
        ldh  a, [$FF98]      ; hLinkPositionX
        swap a
        and  $0F
        ld   c, a
        ldh  a, [$FF99]      ; hLinkPositionY
        sub  $08
        and  $F0
        or   c
        ld   c, a            ; Kachel, in der Link verschwindet
        ld   hl, $7C00
.loop:
        call DoorShuffleRead
        cp   $80
        jr   z, .original
        inc  hl
        ld   b, $00          ; b = passt nicht
        cp   d
        jr   z, .mapOk
        inc  b
.mapOk:
        call DoorShuffleRead
        inc  hl
        cp   e
        jr   z, .roomOk
        inc  b
.roomOk:
        call DoorShuffleRead
        inc  hl
        cp   $FF
        jr   z, .tileOk
        cp   c
        jr   z, .tileOk
        inc  b
.tileOk:
        ld   a, b
        and  a
        jr   z, .found
        inc  hl
        inc  hl
        inc  hl
        jr   .loop
.found:
        ld   a, $01
        ld   [$D401], a      ; wWarp0MapCategory = Innenraum
        ld   a, d
        ld   [$D402], a      ; wWarp0Map
        call DoorShuffleRead
        inc  hl
        ld   [$D403], a      ; wWarp0Room
        call DoorShuffleRead
        inc  hl
        ld   [$D404], a      ; wWarp0DestinationX
        call DoorShuffleRead
        ld   [$D405], a      ; wWarp0DestinationY
        cp   $20
        jr   nc, .fallIn
        ld   a, $02
        ld   [$D401], a      ; Seitenansicht
        xor  a
        ld   [$DBC8], a
        ret
.original:
        ld   a, [$D401]
        cp   $02
        jr   nz, .sameSpot
        ; Seitenansicht: oben hineinfallen (wie 02:513D)
        ldh  a, [$FF99]
        ld   [$D404], a
        xor  a
        ld   [$DBC8], a      ; wMapEntrancePositionZ
        ret
.sameSpot:
        ldh  a, [$FF98]
        and  $F0
        add  $08
        ld   [$D404], a
        ldh  a, [$FF99]
        and  $F0
        ld   [$D405], a
.fallIn:
        ld   a, $01
        ld   [$D475], a
        ld   a, $70
        ld   [$DBC8], a      ; wMapEntrancePositionZ: von oben hereinfallen
        ret

; Raum 213: Loch, das eine wegfliegende Bodenplatte hinterlässt (rst 8, Index $24, ersetzt 04:5615, danach weiter bei 04:562A).
; Im Original ist jedes ein Einzelloch mit Rand oben und unten. Hier hängen übereinanderliegende Löcher zusammen, damit man die
; Gruppen erkennt: Rand nur dort, wo daneben weder ein Loch ($1C-$1F) noch eine Platte ($DA, wird noch zum Loch) liegt.
; Ergebnis: Objekt in hMultiPurpose0, de -> vier Kacheln (links oben, links unten, rechts oben, rechts unten) in $DD92-$DD95.
FlyingTileHole:
        push bc
        ldh  a, [$FFEF]      ; hActiveEntityPosY
        sub  $0F
        and  $F0
        ld   e, a
        ldh  a, [$FFEE]      ; hActiveEntityPosX
        sub  $07
        swap a
        and  $0F
        or   e
        ld   e, a
        ld   d, $00
        ld   hl, $D701       ; wRoomObjects, eine Reihe darüber
        add  hl, de
        ld   bc, $7649       ; Kachel oben / unten: Rand
        ld   d, $1D          ; Einzelloch
        call .isHole
        jr   nz, .noneAbove
        ld   b, $48          ; oben offen
        ld   d, $1F
.noneAbove:
        ld   a, l
        add  a, $20
        ld   l, a
        jr   nc, .noCarry
        inc  h
.noCarry:
        call .isHole
        jr   nz, .noneBelow
        ld   c, $48          ; unten offen
        ld   a, d
        ld   d, $1E
        cp   $1D
        jr   z, .noneBelow
        ld   d, $1C          ; oben und unten offen
.noneBelow:
        ld   a, d
        ldh  [$FFD7], a      ; hMultiPurpose0: neues Objekt
        ld   hl, $DD92
        ld   a, b
        ldi  [hl], a
        ld   a, c
        ldi  [hl], a
        ld   a, b
        ldi  [hl], a
        ld   [hl], c
        ld   de, $DD92
        pop  bc
        ret
.isHole:                     ; z = Loch oder Platte bei hl
        ld   a, [hl]
        cp   $DA
        ret  z
        and  $FC
        cp   $1C
        ret
