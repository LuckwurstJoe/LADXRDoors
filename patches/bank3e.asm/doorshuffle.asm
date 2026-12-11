; Door Shuffle: echte Türen. Jeder Ausgang führt über eine Tabelle zu einem frei wählbaren Raum.
;
; Die Tabelle liegt in Bank $37 ab $6000 (freier Bereich, siehe patches/doorShuffle.py), ihre Adresse
; steht in DoorShuffleTablePtr. Gelesen wird Byte für Byte über DoorShuffleRead (rst $28 in Bank 0
; schaltet kurz auf Bank $37 und zurück auf $3E). Einträge zu je 8 Bytes, Ende mit $80:
;   +0 MapId (hMapId)
;   +1 Raum (hMapRoom) des Raums, der verlassen wird
;   +2 Bewegungsrichtung (0 rechts, 1 links, 2 hoch, 3 runter, wie wRoomTransitionDirection)
;   +3 Koordinate von (Y bei rechts/links, X bei hoch/runter) - inklusive
;   +4 Koordinate bis - exklusive
;   +5 Zielposition im 8x8-Raster (wIndoorRoom des Zielraums)
;   +6 neue Koordinate für Link im Zielraum (Y bzw. X)
;   +7 Flags: Bit 0 = Schloss (Schlüsseltür/Bombenwand) an diesem Ausgang
;             Bit 1 = Wechsel in einen anderen Dungeon (Warp statt Scrollen). Dann gilt:
;             +5 = Zielraum (hMapRoom), Bit 4-7 der Flags = Ziel-MapId (0-15)

; Sucht einen Eintrag. Eingabe: c = Richtung, b = Links Koordinate,
;   oder b = $FF: nur Einträge mit Schloss-Flag, b = $FE: erster Eintrag dieser Richtung.
; Ausgabe: Carry gesetzt + hl zeigt auf +5 des Eintrags, wenn gefunden.
DoorShuffleRead:
        ld   a, $37      ; Bank der Tabelle
        rst  $28         ; a = [Bank $37:hl], danach wieder Bank $3E
        ret

DoorShuffleFind:
        ldh  a, [$FFF7] ; hMapId
        ld   d, a
        ldh  a, [$FFF6] ; hMapRoom
        ld   e, a
        ld   hl, DoorShuffleTablePtr
        ldi  a, [hl]
        ld   h, [hl]
        ld   l, a
.loop:
        call DoorShuffleRead
        cp   $80             ; Tabellenende ($FF ist die Karten-Nummer der Farb-Dungeon)
        jr   z, .notFound
        cp   d
        jr   nz, .next
        inc  hl
        call DoorShuffleRead
        dec  hl
        cp   e
        jr   nz, .next
        inc  hl
        inc  hl
        call DoorShuffleRead
        dec  hl
        dec  hl
        cp   c
        jr   nz, .next
        ld   a, b
        cp   $FF
        jr   z, .checkLock
        cp   $FE
        jr   z, .found
        push hl
        inc  hl
        inc  hl
        inc  hl
        call DoorShuffleRead ; a = von
        cp   b
        jr   z, .loOk
        jr   nc, .popNext    ; von > Koordinate
.loOk:
        inc  hl
        call DoorShuffleRead ; a = bis (exklusiv)
        cp   b
        jr   c, .popNext     ; bis < Koordinate
        jr   z, .popNext     ; bis = Koordinate
        inc  hl              ; +5
        pop  af              ; gespeichertes hl verwerfen
        scf
        ret
.popNext:
        pop  hl
        jr   .next
.checkLock:
        push hl
        ld   a, l
        add  $07
        ld   l, a
        ld   a, h
        adc  $00
        ld   h, a
        call DoorShuffleRead
        pop  hl
        bit  0, a
        jr   z, .next
.found:
        ld   a, l
        add  $05
        ld   l, a
        ld   a, h
        adc  $00
        ld   h, a
        scf
        ret
.next:
        ld   a, l
        add  $08
        ld   l, a
        ld   a, h
        adc  $00
        ld   h, a
        jr   .loop
.notFound:
        and  a ; Carry löschen
        ret

DoorShuffleIndoorIncrement:
        db   $01, $FF, $F8, $08

; Raumübergang (rst 8, Index $19), ersetzt in RoomTransitionPrepareHandler (02:7A48)
; "xor a / ld [wEggMazeProgress], a". c = Richtung muss erhalten bleiben.
DoorShuffleTransition:
        push bc
        xor  a
        ld   [$C5AA], a ; wEggMazeProgress
        ld   b, $00
        ld   a, c
        cp   $02
        jr   nc, .vertical
        ldh  a, [$FF99] ; hLinkPositionY
        jr   .haveCoord
.vertical:
        ldh  a, [$FF98] ; hLinkPositionX
.haveCoord:
        ld   b, a
        call DoorShuffleFind
        jr   nc, .done
        ; wIndoorRoom = Ziel - Schrittweite, das Spiel addiert die Schrittweite danach selbst
        call DoorShuffleRead
        inc  hl
        push hl
        ld   hl, DoorShuffleIndoorIncrement
        ld   b, $00
        add  hl, bc
        sub  [hl]
        ld   [$DBAE], a ; wIndoorRoom
        pop  hl
        call DoorShuffleRead ; neue Koordinate
        ld   b, a
        ld   a, c
        cp   $02
        ld   a, b
        jr   nc, .setX
        ldh  [$FF99], a ; hLinkPositionY
        ldh  [$FFA0], a ; hLinkFinalPositionY
        jr   .done
.setX:
        ldh  [$FF98], a ; hLinkPositionX
        ldh  [$FF9F], a ; hLinkFinalPositionX
.done:
        pop  bc
        ret

; Wandelt eine Türseite (0 oben, 1 unten, 2 links, 3 rechts) in eine Bewegungsrichtung um.
DoorShuffleSideToDir:
        db   $02, $03, $01, $00

DoorShuffleAdjacentStep:
        db   $F8, $08, $FF, $01

; Gemeinsamer Teil: a = Türseite (0-3). Ausgabe: e = Rasterposition des Nachbarraums, d = 0.
DoorShuffleAdjacent:
        push bc
        and  $03
        ld   c, a
        ld   b, $00
        ld   hl, DoorShuffleAdjacentStep
        add  hl, bc
        ld   a, [$DBAE] ; wIndoorRoom
        add  [hl]
        ld   e, a        ; Standard: Nachbar im Raster
        push de
        ld   hl, DoorShuffleSideToDir
        add  hl, bc
        ld   c, [hl]
        push bc
        ld   b, $FF      ; zuerst Ausgänge mit Schloss
        call DoorShuffleFind
        pop  bc
        jr   c, .found
        ld   b, $FE      ; sonst irgendein Ausgang dieser Seite (z.B. Shutter)
        call DoorShuffleFind
.found:
        pop  de
        jr   nc, .done
        call DoorShuffleRead
        ld   e, a
.done:
        ld   d, $00
        pop  bc
        ret

; Schlüsseltür geöffnet (rst 8, Index $1A), ersetzt in 02:5B83 die Berechnung des Nachbarraums.
DoorShuffleKeyDoor:
        ld   a, [$C189] ; wDoorEvent (Türtyp)
        jr   DoorShuffleAdjacent

; Bombenwand gesprengt (rst 8, Index $1B), ersetzt in 03:68A0 die Berechnung des Nachbarraums. c = Seite.
DoorShuffleBombWall:
        ld   a, c
        jr   DoorShuffleAdjacent


; Beginn eines Raumwechsels (rst 8, Index $1C), ersetzt in Bank 2 ($6DE8) "ld a, $01 / ld [wRoomTransitionState], a".
; Normalerweise wird wRoomTransitionState = 1 gesetzt (Scrollen). Führt der Ausgang laut Tabelle in einen
; anderen Dungeon (Flag Bit 1), wird stattdessen ein Warp mit Abblenden ausgelöst.
DoorShuffleStartTransition:
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   z, .scroll
        ld   a, [$C125]      ; wRoomTransitionDirection
        ld   c, a
        cp   $02
        jr   nc, .vertical
        ldh  a, [$FF99]      ; hLinkPositionY
        jr   .haveCoord
.vertical:
        ldh  a, [$FF98]      ; hLinkPositionX
.haveCoord:
        ld   b, a
        call DoorShuffleFind
        jr   nc, .scroll
        ; hl zeigt auf +5 (Zielraum); Flags an +7
        push hl
        inc  hl
        inc  hl
        call DoorShuffleRead
        pop  hl
        bit  1, a
        jr   z, .scroll
        swap a
        and  $0F
        ld   [$D402], a      ; wWarp0Map
        ld   a, $01
        ld   [$D401], a      ; wWarp0MapCategory = Innenraum
        call DoorShuffleRead
        ld   [$D403], a      ; wWarp0Room
        inc  hl
        call DoorShuffleRead ; neue Koordinate (Y bei rechts/links, X bei hoch/runter)
        ld   b, a
        ; Ankunft an der gegenüberliegenden Seite des Zielraums
        ld   a, c
        and  a
        jr   nz, .notRight
        ld   a, $10          ; nach rechts gegangen: Ankunft links
        ld   [$D404], a
        ld   a, b
        ld   [$D405], a
        jr   .warp
.notRight:
        dec  a
        jr   nz, .notLeft
        ld   a, $90          ; nach links gegangen: Ankunft rechts
        ld   [$D404], a
        ld   a, b
        ld   [$D405], a
        jr   .warp
.notLeft:
        dec  a
        jr   nz, .down
        ld   a, b            ; nach oben gegangen: Ankunft unten
        ld   [$D404], a
        ld   a, $78
        ld   [$D405], a
        jr   .warp
.down:
        ld   a, b            ; nach unten gegangen: Ankunft oben
        ld   [$D404], a
        ld   a, $20
        ld   [$D405], a
.warp:
        xor  a
        ld   [$C124], a      ; wRoomTransitionState: kein Scrollen
        call $0C83           ; ApplyMapFadeOutTransition
        ret
.scroll:
        ld   a, $01
        ld   [$C124], a      ; wRoomTransitionState = ROOM_TRANSITION_LOAD_ROOM
        ret


; Adresse der Übergangstabelle in Bank $37
DoorShuffleTablePtr:
        dw   $6000
