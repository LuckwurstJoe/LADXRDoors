; Door Shuffle "Full": Räume aus anderen Dungeons mit den Grafiken ihres Heimat-Dungeons zeichnen.
;
; Ein Dungeon lädt beim Betreten seine Boden-, Wand- und Einrichtungs-Kacheln (LoadIndoorTiles, je nach hMapId).
; Liegt ein Raum aus einem anderen Dungeon darin, passen diese Kacheln nicht. Deshalb wird hier in jedem Bild
; (Hauptschleife) geprüft, welcher Kachelsatz zum aktuellen Raum gehört; passt der geladene nicht, wird der
; richtige in 16 Häppchen zu je $40 Bytes nachgeladen (ein Häppchen pro Bild, Schreiben nur wenn VRAM frei).
;
; WRAM (unbenutzter Bereich $DD00-$DDD0):
;   $DD80 geladener Kachelsatz (0-7, 8 = Farb-Dungeon), $FF = der von hMapId (nach einem vollständigen Laden durch das Spiel)
;   $DD81 Kachelsatz, der gerade nachgeladen wird
;   $DD82 Häppchen 0-15, $FF = nichts zu tun
;
; Tabelle (gefüllt von patches/dungeonGfx.py, Kennung "DGFX"):
;   +4       1 = eingeschaltet (nur bei Door Shuffle "Full")
;   +5       je Kachelsatz 0-8: Bank Boden/Wände, Seite Boden, Seite Wände, Bank Einrichtung, Seite Einrichtung
;   +5+45    272 Bytes: Heimat-Kachelsatz je Raum $100-$31F, 4 Bit je Raum (gerade Räume unten), $F = keiner (wie hMapId)

; Nachgeladen wird nur die Einrichtung (Häppchen 12-15, z.B. Wandstatuen). Boden und Wände bleiben die des
; aktuellen Dungeons (gewünscht). Ausnahme Farb-Dungeon (Satz 8): Seine Farbfelder liegen im letzten Viertel der
; Bodenkacheln (Häppchen 3, Kacheln $1C-$1F), bei den anderen ist dort rissiger Boden. Dieses Häppchen kommt daher vom
; Heimat-Dungeon, sobald der Farb-Dungeon beteiligt ist, sonst vom aktuellen Dungeon.

DungeonGfxMainLoop:
        call DungeonDoorTiles
        call DungeonSwitchBlockFix
        call $7E80           ; DungeonButtonRemember (dungeonbuttons.asm)
        call DungeonSheetPending
        call DungeonGfxUpdate
        call $7000           ; DungeonKeysUpdate (dungeonkeys.asm, statusBar.py)
        jp   MainLoop

; Nightmare-Tür (Kacheln $A4/$A5) und Drehtür ($B1/$B2) zeigen auf dieselben vier Raum-Kacheln $00-$03 ($9000).
; Welche Tür man sieht, bestimmt der Raum-Kachelsatz. Der Farb-Dungeon lädt ihn nie (außer in seinem Eingang 312),
; dort bleibt die Grafik des zuletzt geladenen Satzes stehen (auch im Original). Und der Door Shuffle setzt Drehtüren
; auch in Räume, deren Kachelsatz dort etwas anderes hat. Deshalb: Ist der Raum fertig geladen und steht in seiner oberen
; Reihe eine dieser Türen, die passenden vier Kacheln aus dem Kachelsatz eines Original-Raums schreiben
; (Drehtür: Satz $0B wie D1 114, Nightmare-Tür: Satz $0A wie D1 10B; Bank $2D = DungeonsTiles auf dem GBC).
; Einmal je Raum und Kachelsatz ($DD8E Raum, $DD8F Karte, $DD90 Kachelsatz).
DungeonDoorTiles:
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   z, .forget
        ld   a, [$DB95]      ; wGameplayType
        cp   $0B
        jr   nz, .forget
        ld   a, [$DB96]      ; wGameplaySubtype: 0-3 = Raum wird nach einem Warp neu geladen. Das Laden des Kachelsatzes
        cp   $04             ; (Schritt 3) überschreibt die Tür-Kacheln noch, deshalb erst danach
        jr   c, .forget
        ld   a, [$C124]      ; wRoomTransitionState: Bildlauf läuft
        and  a
        ret  nz
        ldh  a, [$FF90]      ; hNeedsUpdatingBGTiles: Kacheln werden noch geladen
        and  a
        ret  nz
        ldh  a, [$FFF9]      ; hIsSideScrolling
        and  a
        ret  nz
        ld   hl, $DD8E
        ldh  a, [$FFF6]      ; hMapRoom
        cp   [hl]
        jr   nz, .new
        inc  hl
        ldh  a, [$FFF7]      ; hMapId
        cp   [hl]
        jr   nz, .new
        inc  hl
        ldh  a, [$FF94]      ; hWorldTileset
        cp   [hl]
        ret  z
.new:
        ldh  a, [$FFF6]
        ld   [$DD8E], a
        ldh  a, [$FFF7]
        ld   [$DD8F], a
        ldh  a, [$FF94]
        ld   [$DD90], a
        ld   hl, $D711       ; wRoomObjects, obere Reihe
        ld   c, $0A
.scan:
        ld   a, [hl+]
        cp   $B1
        jr   z, .oneway
        cp   $A4
        jr   z, .boss
        dec  c
        jr   nz, .scan
        ret
.oneway:
        ld   hl, $5B00
        jr   .go
.boss:
        ld   hl, $5A00
.go:
        ld   de, $9000
        ld   bc, $2D40       ; b = Bank, c = $40 Bytes (4 Kacheln)
.copy:
        ld   a, b
        rst  $28             ; a = [Bank b : hl]
        inc  hl
        push bc
        ld   b, a
        di
.wait:
        ldh  a, [$FF41]      ; rSTAT: Modus 2/3 -> VRAM evtl. gesperrt
        and  $02
        jr   nz, .wait
        ld   a, b
        ld   [de], a
        ei
        pop  bc
        inc  de
        dec  c
        jr   nz, .copy
        ret
.forget:
        ld   a, $FF
        ld   [$DD8E], a
        ret

; Schalterblöcke: Lädt ein Raumwechsel einen anderen Raum-Kachelsatz (bei gemischten Türen häufig), überschreibt er
; die Kacheln der Schalterblöcke ($9040-$90BF) mit der Grundstellung. Steht der Schalter anders, sähen hohe Blöcke
; niedrig aus und umgekehrt. Nach jedem Bildlauf in einen Raum mit Schalterblöcken die Kacheln neu setzen lassen
; (wie das Original beim Raumwechsel, nur nachdem der Kachelsatz sicher geladen ist).
DungeonSwitchBlockFix:
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   z, .reset
        ld   a, [$DB95]      ; wGameplayType
        cp   $0B
        jr   nz, .reset
        ld   a, [$C124]      ; wRoomTransitionState
        and  a
        jr   z, .settled
        ld   a, $01          ; Bildlauf in einen Nachbarraum läuft
        ld   [$DD8D], a
        ret

.settled:
        call $7E86           ; DungeonHasBlocks (dungeonbuttons.asm)
        jr   nz, .noBlocks
        ld   [$DD91], a      ; Kacheln der Schalterblöcke liegen im VRAM (siehe DungeonSwitchBlockTiles)
.noBlocks:
        ld   a, [$DD8D]      ; nur nach einem Bildlauf (Warps/Treppen/Betreten laden alles selbst neu)
        and  a
        ret  z
        xor  a
        ld   [$DD8D], a
        call $7E86           ; DungeonHasBlocks
        ret  nz
        ldh  a, [$FFBB]      ; hSwitchBlockNeedingUpdate
        and  a
        ret  nz
        ld   a, [$D6F8]      ; wSwitchableObjectAnimationStage (Umschalten läuft gerade?)
        and  a
        ret  nz
        ld   a, $02
        ldh  [$FFBB], a
        ret
.reset:
        xor  a
        ld   [$DD8D], a
        ret

; Raumwechsel, Kacheln laden (rst 8, Index $23), ersetzt in RoomTransitionLoadTiles 02:7B41 bis 02:7B4B.
; Die Schalterblöcke überschreiben die Raum-Kacheln $04-$0B. Dieselben Plätze brauchen andere Objekte (Zugbrücke in D5 186/188/199,
; Treppe nach unten, Teile im Farb-Dungeon). Hat der nächste Raum denselben Raum-Kachelsatz, lädt das Original ihn nicht neu, und
; dort bleiben die Schalterblöcke stehen (z.B. 21E -> 188). Im Original liegen solche Räume nie nebeneinander, mit gemischten
; Türen schon: dann den Kachelsatz neu laden lassen.
; Nicht in der Seitenansicht: Der Merker $DD91 bleibt beim Abstieg über eine Treppe stehen, und der Warp hat dort schon alles geladen.
DungeonSwitchBlockTiles:
        call $7E83           ; DungeonButtonRoom (dungeonbuttons.asm)
        call $7E86           ; DungeonHasBlocks (neuer Raum)
        jr   nz, .none
        ld   [$DD91], a
        ldh  [$FFBB], a      ; hSwitchBlockNeedingUpdate = 2 wie im Original
        ret
.none:
        ld   a, [$DD91]
        cp   $02
        ret  nz
        xor  a
        ld   [$DD91], a
        ldh  a, [$FFF9]      ; hIsSideScrolling: Seitenansicht hat eigene Kacheln, der Raum-Kachelsatz würde sie zerstören
        and  a
        ret  nz
        ldh  a, [$FF94]      ; hWorldTileset: $FF = kein eigener Satz, nichts zu laden
        inc  a
        ret  z
        ldh  a, [$FF90]      ; hNeedsUpdatingBGTiles: wird schon geladen?
        and  a
        ret  nz
        ldh  [$FF92], a      ; hBGTilesLoadingStage
        inc  a
        ldh  [$FF90], a
        ret

; Sprite-Kachelsätze beim Raumwechsel (statt des Originals in SelectRoomTilesets, Bank 0):
; $DD88 = Kachelsatz, $DD89 = Platz 0-3 (de geht im Sprung verloren), bc -> wLoadedEntitySpritesheets + Platz,
; hMultiPurpose0 = Anzahl bisher angefordert.
; Das Original kann pro Raumwechsel nur 2 Plätze laden (A und B); ab dem dritten wird der Platz hier als
; "offen" ($FE) markiert und der Kachelsatz in $DD84+Platz gemerkt. DungeonSheetPending lädt ihn danach.
DungeonSheetRequest:
        ld   a, [$DD88]
        ld   e, a
        ld   a, [$DD89]
        ld   d, a
        ld   a, e
        ld   [bc], a
        ldh  a, [$FFD7]      ; hMultiPurpose0
        inc  a
        ldh  [$FFD7], a
        dec  a
        jr   nz, .notA
        ld   a, d
        ld   [$C197], a      ; wEntityTilesSpriteslotIndexA
        ld   a, $01
        ldh  [$FF91], a      ; hNeedsUpdatingEntityTilesA
        ret
.notA:
        dec  a
        jr   nz, .later
        ld   a, d
        ld   [$C10D], a      ; wEntityTilesSpriteslotIndexB
        ld   a, $01
        ld   [$C10E], a      ; wNeedsUpdatingEntityTilesB
        ret
.later:
        ld   a, $FE
        ld   [bc], a
        ld   a, d
        add  a, $84
        ld   l, a
        ld   h, $DD
        ld   [hl], e
        ret

; Offene Sprite-Kachelsätze laden, sobald A und B fertig sind: beide auf einmal (über A und B, mehr als zwei können nicht
; offen sein). Nacheinander fiele der vierte Satz (z.B. Bossräume) auf das erste Bild des Bildlaufs: Der VBlank lädt dann
; nur Sprites, und die erste gezeichnete Kachelreihe geht verloren.
DungeonSheetPending:
        ldh  a, [$FF91]
        ld   hl, $C10E
        or   [hl]
        ret  nz
        ld   hl, $C193       ; wLoadedEntitySpritesheets
        ld   bc, $0000       ; b = schon angefordert, c = Platz
.loop:
        ld   a, [hl]
        cp   $FE
        jr   nz, .next
        ld   a, c
        add  a, $84
        ld   e, a
        ld   d, $DD
        ld   a, [de]
        ld   [hl], a
        ld   a, b
        and  a
        jr   nz, .second
        inc  b
        ld   a, c
        ld   [$C197], a      ; wEntityTilesSpriteslotIndexA
        ld   a, $01
        ldh  [$FF91], a      ; hNeedsUpdatingEntityTilesA
.next:
        inc  hl
        inc  c
        ld   a, c
        cp   $04
        jr   nz, .loop
        ret
.second:
        ld   a, c
        ld   [$C10D], a      ; wEntityTilesSpriteslotIndexB
        ld   a, $01
        ld   [$C10E], a      ; wNeedsUpdatingEntityTilesB
        ret

DungeonGfxUpdate:
        ld   a, [DungeonGfxTable + 4]
        and  a
        ret  z
        ld   a, [$DB95]      ; wGameplayType
        cp   $0B             ; GAMEPLAY_WORLD
        ret  nz
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        ret  z
        ldh  a, [$FFF7]      ; hMapId
        ld   hl, DungeonGfxTable + 5 + 45 + 256   ; Farb-Dungeon: Räume $3xx
        ld   c, $08          ; c = Kachelsatz des Dungeons
        cp   $FF
        jr   z, .group
        cp   $08
        ret  nc
        ld   c, a
        ld   hl, DungeonGfxTable + 5 + 45
        cp   $06
        jr   c, .group       ; D1-D6: Räume $1xx
        ld   hl, DungeonGfxTable + 5 + 45 + 128   ; D7/D8: Räume $2xx
.group:

        ; b = gewünschter Kachelsatz (Heimat des Raums)
        ldh  a, [$FFF6]      ; hMapRoom
        srl  a               ; 2 Räume je Byte
        ld   e, a
        ld   d, $00
        add  hl, de
        ldh  a, [$FFF6]
        rrca                 ; Carry = ungerader Raum (obere 4 Bit)
        ld   a, [hl]
        jr   nc, .even
        swap a
.even:
        and  $0F
        cp   $09
        jr   c, .haveWanted
        ld   a, c
.haveWanted:
        ld   b, a

        ; läuft gerade ein Nachladen?
        ld   a, [$DD82]
        cp   $10
        jr   nc, .idle
        ld   a, [$DD81]
        cp   b
        jr   z, .continue
.restart:
        ld   a, b
        ld   [$DD81], a
        ld   a, $03          ; erstes Häppchen (0 = auch Boden und Wände)
        ld   [$DD82], a
        jr   .continue

.idle:
        ld   a, [$DD80]
        cp   $09
        jr   c, .haveLoaded
        ld   a, c            ; $FF (oder ungültig): der Satz von hMapId ist geladen
.haveLoaded:
        cp   b
        ret  z
        jr   .restart

.continue:
        ld   a, [$DD82]
        cp   $03
        ld   a, b
        jr   nz, .copy
        ; Häppchen 3: nur vom Heimat-Dungeon, wenn einer der beiden der Farb-Dungeon ist
        cp   $08
        jr   z, .copy
        ld   a, c
        cp   $08
        jr   nz, .copy
        ld   a, b
.copy:
        call DungeonGfxStage
        ld   a, [$DD82]
        inc  a
        cp   $04
        jr   nz, .notFloor
        ld   a, $0C          ; Wände auslassen
.notFloor:
        ld   [$DD82], a
        cp   $10
        ret  nz
        ld   a, $FF
        ld   [$DD82], a
        ld   a, [$DD81]
        ld   [$DD80], a
        ret

; Ein Häppchen ($40 Bytes) des Kachelsatzes a, Nummer [$DD82], ins VRAM kopieren
DungeonGfxStage:
        ld   c, a
        add  a, a
        add  a, a
        add  a, c            ; *5
        ld   e, a
        ld   d, $00
        ld   hl, DungeonGfxTable + 5
        add  hl, de          ; hl -> Bank Boden/Wände, Seite Boden, Seite Wände, Bank Einrichtung, Seite Einrichtung

        ld   a, [$DD82]
        cp   $04
        jr   c, .floor
        cp   $0C
        jr   c, .walls
        ; Einrichtung: Häppchen 12-15 -> $8F00
        sub  $0C
        ld   c, a
        inc  hl
        inc  hl
        inc  hl
        ld   b, [hl]         ; Bank
        inc  hl
        ld   d, [hl]         ; Seite
        ld   a, $8F
        jr   .go
.walls:
        ; Wände: Häppchen 4-11 -> $9200
        sub  $04
        ld   c, a
        ld   b, [hl]
        inc  hl
        inc  hl
        ld   d, [hl]
        ld   a, $92
        jr   .go
.floor:
        ; Boden: Häppchen 0-3 -> $9100
        ld   c, a
        ld   b, [hl]
        inc  hl
        ld   d, [hl]
        ld   a, $91
.go:
        ; c = Häppchen im Teil (0-7), b = Bank, d = Quellseite, a = Zielseite
        push af
        ld   a, c
        swap a               ; *$40: (c & 3) * $40 -> niedriges Byte, (c >> 2) -> Seite
        add  a, a
        add  a, a
        and  $C0
        ld   e, a            ; niedriges Byte von Quelle und Ziel
        ld   a, c
        srl  a
        srl  a
        add  a, d
        ld   h, a
        ld   l, e            ; hl = Quelle
        pop  af
        ld   d, a
        ld   a, c
        srl  a
        srl  a
        add  a, d
        ld   d, a            ; de = Ziel

        ld   c, $40
.copy:
        ld   a, b
        rst  $28             ; a = [Bank b : hl]
        inc  hl
        push bc
        ld   b, a
        di
.wait:
        ldh  a, [$FF41]      ; rSTAT: Modus 2/3 -> VRAM evtl. gesperrt
        and  $02
        jr   nz, .wait
        ld   a, b
        ld   [de], a
        ei
        pop  bc
        inc  de
        dec  c
        jr   nz, .copy
        ret

DungeonGfxTable:
        db   $44, $47, $46, $58   ; "DGFX"
        ds   1 + 45 + 256 + 16
