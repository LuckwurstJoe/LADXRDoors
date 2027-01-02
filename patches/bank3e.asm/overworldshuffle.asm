; Overworld Shuffle: Ein Bildschirmrand der Oberwelt führt zu einem frei wählbaren Bildschirm.
; Tabelle in Bank $37, zusammen mit Door Shuffle in Bank $40 (patches/overworldShuffle.py): ab $6000 je Raum ein Zeiger (0 = alles wie im Original), dahinter Einträge zu 5 Bytes:
;   +0 Bit 7 letzter Eintrag des Raums, Bit 6 dieser Abschnitt bleibt wie im Original (+2 = 1: gesperrt),
;      Bit 2-5 Breite des Zieldurchgangs in Kacheln - 1, Bit 0-1 Richtung (0 rechts, 1 links, 2 hoch, 3 runter)
;   +1 Ende des Abschnitts (exklusiv, Links Koordinate quer zur Laufrichtung), die Einträge sind danach sortiert
;   +2 Zielraum   +3 Mitte der ersten Kachel des verlassenen Durchgangs   +4 Mitte der ersten Kachel des Zieldurchgangs

OverworldShuffleStep:
        db   $01, $FF, $F0, $10

; Raumwechsel (rst 8, Index $25), ersetzt in RoomTransitionPrepareHandler (02:7A84) das Ausrechnen des Nachbarraums.
; Auch Höhlen und Häuser kommen hier vorbei. c = Richtung, muss erhalten bleiben. Schreibt hMapRoom.
OverworldShuffleTransition:
        push bc
        ld   b, $00
        ld   hl, OverworldShuffleStep
        add  hl, bc
        ldh  a, [$FFF6]      ; hMapRoom
        ld   d, a
        add  a, [hl]
        ld   e, a            ; e = Nachbar im Original
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   nz, .done
        push de              ; e = Nachbar im Original
        call OverworldShuffleFind
        ld   a, d
        pop  de
        ld   d, a
        jr   nc, .done
        bit  6, d
        jr   nz, .done
        inc  hl
        call OverworldShuffleNext
        ld   e, a            ; e = Zielraum
        ; Neue Koordinate: Abstand von der ersten Kachel des verlassenen Durchgangs, höchstens so weit, wie der Zieldurchgang breit ist
        call OverworldShuffleNext
        cpl
        inc  a
        add  a, b            ; a = Koordinate - erste Kachel
        jr   c, .notLow
        xor  a               ; davor: auf die erste Kachel
.notLow:
        ld   b, a
        ld   a, d
        and  $3C
        add  a, a
        add  a, a            ; (Breite - 1) * 16
        cp   b
        jr   nc, .notHigh
        ld   b, a
.notHigh:
        call OverworldShuffleNext
        add  a, b
        ld   b, a
.set:
        ld   a, b
        bit  1, c
        jr   nz, .setX
        ldh  [$FF99], a      ; hLinkPositionY
        ldh  [$FFA0], a      ; hLinkFinalPositionY
        jr   .done
.setX:
        ldh  [$FF98], a      ; hLinkPositionX
        ldh  [$FF9F], a      ; hLinkFinalPositionX
.done:
        ld   a, e
        ldh  [$FFF6], a
        pop  bc
        ret

OverworldShuffleNext:
        ld   a, OVERWORLD_SHUFFLE_BANK
        rst  $28
        inc  hl
        ret

; Sucht den Eintrag für Richtung c und Links Lage. Ausgabe: Carry = gefunden, d = Flags, hl zeigt auf +1, b = Links Koordinate
OverworldShuffleFind:
        ldh  a, [$FF98]      ; hLinkPositionX
        bit  1, c
        jr   nz, .haveCoord
        ldh  a, [$FF99]      ; hLinkPositionY
.haveCoord:
        ld   b, a
        ldh  a, [$FFF6]      ; hMapRoom
        ld   l, a
        ld   h, $30
        add  hl, hl          ; $6000 + Raum * 2
        call OverworldShuffleNext
        ld   d, a
        call OverworldShuffleNext
        and  a
        ret  z
        ld   h, a
        ld   l, d
.loop:
        call OverworldShuffleNext
        ld   d, a            ; d = Flags
        and  $03
        cp   c
        jr   nz, .skip
        call OverworldShuffleNext
        dec  hl
        cp   b
        jr   z, .skip        ; Ende = Koordinate: gehört zum nächsten
        jr   nc, .found
.skip:
        bit  7, d
        jr   nz, .none
        inc  hl
        inc  hl
        inc  hl
        inc  hl
        jr   .loop
.none:
        and  a               ; Carry löschen
        ret
.found:
        scf
        ret

; Beginnt gerade ein Raumwechsel an einem gesperrten Rand? (rst 8, Index $26, aus 02:7CE0) c = Richtung.
; $DD93 = 1: ja
OverworldShuffleSealed:
        push bc
        xor  a
        ld   [$DD93], a
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   nz, .done
        call OverworldShuffleFind
        jr   nc, .done
        bit  6, d
        jr   z, .done
        inc  hl
        call OverworldShuffleNext
        ld   [$DD93], a
        and  a
        jr   z, .done
        ; Geräusch, einmal je Versuch: nur wenn es im letzten Augenblick nicht schon so war ($DD95 = Bildzähler beim letzten Mal)
        ld   hl, $DD95
        ldh  a, [$FFE7]      ; hFrameCounter
        ld   b, a
        sub  [hl]
        ld   [hl], b
        ld   d, a
        ld   a, [$C14A]      ; wIsRunningWithPegasusBoots
        and  a
        jr   z, .walking
        xor  a               ; mit den Stiefeln dagegen: anhalten
        ld   [$C14A], a
        ld   [$C14B], a
        ld   b, $0B          ; JINGLE_STRONG_BUMP
        jr   .play
.walking:
        ld   a, d
        cp   $03
        jr   c, .done
        ld   b, $09          ; JINGLE_BUMP
.play:
        ld   a, b
        ldh  [$FFF2], a      ; hJingle
.done:
        pop  bc
        ret

; Grid, für die Weltkarte (rst 8, Index $27): $DD94 = Tabelle[c], b = 0: Feld der Karte -> Raum, b = 1: Raum -> Feld
OverworldGridLookup:
        ld   a, $7C
        add  a, b
        ld   h, a
        ld   l, c
        ld   a, OVERWORLD_SHUFFLE_BANK
        rst  $28
        ld   [$DD94], a
        ret
