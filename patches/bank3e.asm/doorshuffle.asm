; Door Shuffle: echte Türen. Jeder Ausgang führt über eine Tabelle zu einem frei wählbaren Raum.
;
; Die Tabelle liegt in Bank $37 ab $6000 (freier Bereich, siehe patches/doorShuffle.py), ihre Adresse
; steht in DoorShuffleTablePtr. Gelesen wird Byte für Byte über DoorShuffleRead (rst $28 in Bank 0
; schaltet kurz auf Bank $37 und zurück auf $3E). Einträge zu je 8 Bytes, Ende mit $80:
;   +0 MapId (hMapId)
;   +1 Raum (hMapRoom) des Raums, der verlassen wird
;   +2 Bit 0-1 Bewegungsrichtung (0 rechts, 1 links, 2 hoch, 3 runter, wie wRoomTransitionDirection)
;      Bit 2-6 Mitte dieses Ausgangs / 8 (Koordinate wie +3), nur wenn Bit 4-7 der Flags nicht 0 sind
;   +3 Koordinate von (Y bei rechts/links, X bei hoch/runter) - inklusive
;   +4 Koordinate bis - exklusive
;   +5 Zielposition im 8x8-Raster (wIndoorRoom des Zielraums)
;   +6 Mitte des Zieleingangs: neue Koordinate für Link im Zielraum (Y bzw. X)
;   +7 Flags: Bit 0 = Schloss (Schlüsseltür/Bombenwand) an diesem Ausgang
;             Bit 4-7 (ohne Bit 1) = breiter Durchgang: Link behält seinen Abstand zur Mitte, höchstens so viele mal
;             8 Pixel (0 = immer genau in die Mitte)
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
        and  $03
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
        ld   a, l        ; innerhalb eines Eintrags ändert sich h nie (Tabelle beginnt bei $6000, 8 Bytes je Eintrag)
        add  $07
        ld   l, a
        call DoorShuffleRead
        pop  hl
        bit  0, a
        jr   z, .next
.found:
        ld   a, l
        add  $05
        ld   l, a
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

; Neue Koordinate für Link. hl zeigt auf +6 des Eintrags, b = seine Koordinate beim Verlassen. Ausgabe: a
DoorShuffleArrival:
        push de
        call DoorShuffleRead
        ld   d, a        ; Mitte des Zieleingangs
        inc  l
        call DoorShuffleRead
        and  $F0
        srl  a
        ld   e, a        ; größter erlaubter Abstand in Pixeln (0: immer genau in die Mitte)
        ld   a, l
        sub  $05         ; +2: Mitte des verlassenen Ausgangs
        ld   l, a
        call DoorShuffleRead
        and  $7C
        add  a, a
        ld   h, a
        ld   a, b
        sub  h           ; Abstand zur Mitte
        jr   c, .before
        cp   e
        jr   c, .addIt
        ld   a, e
.addIt:
        add  a, d
        pop  de
        ret
.before:
        add  a, e        ; Übertrag: Abstand ist kleiner als erlaubt
        jr   c, .inside
        xor  a
.inside:
        add  a, d
        sub  e
        pop  de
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
        push bc         ; b = Links Koordinate beim Verlassen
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
        pop  bc
        call DoorShuffleArrival ; neue Koordinate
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
        ; Ankunft an der gegenüberliegenden Seite des Zielraums ($D404 = X, $D405 = Y)
        ld   hl, $D404
        ld   a, c
        cp   $02
        jr   nc, .upDown
        and  a
        ld   a, $10          ; nach rechts gegangen: Ankunft links
        jr   z, .storeX
        ld   a, $90          ; nach links gegangen: Ankunft rechts
.storeX:
        ldi  [hl], a
        ld   [hl], b
        jr   .warp
.upDown:
        ld   [hl], b
        inc  hl
        ld   [hl], $78       ; nach oben gegangen: Ankunft unten
        jr   z, .warp
        ld   [hl], $20       ; nach unten gegangen: Ankunft oben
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
