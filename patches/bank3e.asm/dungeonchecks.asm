; Truhen-Zähler im Status-Fenster (Start-Menü, SELECT halten):
; In einem Dungeon kommt unter "Herzteile" und "Fotos" eine dritte Zeile dazu: Truhen-Symbol und XX/YY
; (XX = schon geholte Item-Plätze dieses Dungeons, YY = alle Item-Plätze dieses Dungeons).
;
; Tabelle (wird von patches/dungeonChecks.py gefüllt, gefunden über die Kennung "DCHK"):
;   je Dungeon 0-8 (hMapId 0-7, Farb-Dungeon = 8) nacheinander: Anzahl n, dann n Einträge zu je 2 Bytes:
;     +0 Raum (niedriges Byte)
;     +1 Bit 4/5: Merker im Raum-Status ($10 Truhe/Schlüssel/Herzcontainer, $20 Eule),
;        Bit 0-1: Raumgruppe (0 = $D900, 1 = $DA00, 2 = $DDE0 Farb-Dungeon)
;
; Grafik: Truhen-Symbol als 8x16-Sprite in VRAM-Bank 1 an Kachel $40 (nur GBC; dort ist der Bereich
; $8000-$87FF nur für Sprites und im Menü frei). Auf dem DMG gibt es keine dritte Zeile.

; Liefert in a die Dungeon-Nummer 0-8 oder $FF (kein Dungeon / kein GBC)
DungeonChecksIndex:
        ldh  a, [$FFFE]      ; hIsGBC
        and  a
        jr   z, .none
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jr   z, .none
        ldh  a, [$FFF7]      ; hMapId
        cp   $FF
        jr   z, .color
        cp   $08
        ret  c
.none:
        ld   a, $FF
        ret
.color:
        ld   a, $08
        ret

; hl = Anfang der Liste des Dungeons a (0-8)
DungeonChecksList:
        ld   hl, DungeonCheckTable + 4
        and  a
        ret  z
        ld   c, a
.skip:
        ld   a, [hl]
        add  a, a            ; 2 Bytes je Eintrag
        inc  a               ; plus Anzahl-Byte
        add  a, l
        ld   l, a
        jr   nc, .noCarry
        inc  h
.noCarry:
        dec  c
        jr   nz, .skip
        ret

; Rendering am Ende von RenderInventoryStatus (ersetzt dort die letzten 5 Sprites "/12" und das ret)
DungeonChecksRender:
        ld   hl, $C050       ; wOAMBuffer: die 5 ersetzten Sprites
        ld   de, StatusPhotoTail
        ld   c, $05
        call DungeonChecksSprites

        call DungeonChecksIndex
        cp   $FF
        ret  z
        push hl              ; OAM-Zeiger
        call DungeonChecksList
        ld   b, [hl]         ; b = Anzahl (YY), dient als Schleifenzähler
        push bc              ; YY merken
        ld   c, $00          ; c = geholt (XX)
        ld   a, b
        and  a
        jr   z, .countDone
        inc  hl
.count:
        ld   e, [hl]         ; Raum (niedriges Byte)
        inc  hl
        ld   a, [hl]         ; Merker | Gruppe
        inc  hl
        push hl
        ld   d, a
        and  $03
        ld   h, $D9
        jr   z, .group
        ld   h, $DA
        dec  a
        jr   z, .group
        ld   h, $DD          ; Farb-Dungeon: $DDE0 + Raum
        ld   a, e
        add  a, $E0
        ld   e, a
.group:
        ld   l, e
        ld   a, d
        and  $F0
        and  [hl]
        jr   z, .notTaken
        inc  c
.notTaken:
        pop  hl
        dec  b
        jr   nz, .count
.countDone:
        pop  de              ; d = YY
        ld   b, d
        pop  hl              ; OAM-Zeiger

        ; Zeile 3: Y = wDE0A + $20, X ab $53
        ld   a, [$DE0A]
        add  a, $20
        ldh  [$FFE2], a      ; hMultiPurposeB (Y)
        ld   a, $53
        ldh  [$FFE1], a      ; hBGMapOffsetLow (X)
        ld   de, StatusChestHead
        push bc
        ld   c, $03
        call DungeonChecksSprites
        pop  bc
        ld   a, c
        call DungeonChecksNumber
        ld   a, $7A          ; "/"
        call DungeonChecksSprite
        ld   a, b
        call DungeonChecksNumber
        ld   a, $7C
        call DungeonChecksSprite
        ld   a, $7C
        jp   DungeonChecksSprite

; Zweistellige Zahl a (0-99) als zwei Sprites
DungeonChecksNumber:
        push bc
        ld   c, $00
.tens:
        cp   10
        jr   c, .tensDone
        sub  10
        inc  c
        jr   .tens
.tensDone:
        ld   b, a
        ld   a, c
        add  a, a
        add  a, $66          ; Ziffer 0 = Kachel $66
        call DungeonChecksSprite
        ld   a, b
        add  a, a
        add  a, $66
        call DungeonChecksSprite
        pop  bc
        ret

; Ein Sprite mit Kachel a, Attribut 3 an [hl] schreiben, X weiterzählen
DungeonChecksSprite:
        ld   e, a
        ldh  a, [$FFE2]
        ld   [hl+], a
        ldh  a, [$FFE1]
        ld   [hl+], a
        add  a, $08
        ldh  [$FFE1], a
        ld   a, e
        ld   [hl+], a
        ld   a, $03
        ld   [hl+], a
        ret

; c Sprites aus [de] (Kachel, Attribut) an [hl] schreiben
DungeonChecksSprites:
        ldh  a, [$FFE2]
        ld   [hl+], a
        ldh  a, [$FFE1]
        ld   [hl+], a
        add  a, $08
        ldh  [$FFE1], a
        ld   a, [de]
        ld   [hl+], a
        inc  de
        ld   a, [de]
        ld   [hl+], a
        inc  de
        dec  c
        jr   nz, DungeonChecksSprites
        ret

StatusPhotoTail:      ; wie im Original: "/12" und zwei leere Felder
        db   $7A, $03, $68, $03, $6A, $03, $7C, $03, $7C, $03
StatusChestHead:      ; leeres Feld, Truhe links, Truhe rechts (gespiegelt), aus VRAM-Bank 1
        db   $7C, $03, $40, $0B, $40, $2B

; Hochfahren des Status-Fensters: im Dungeon eine Zeile höher (Ziel $68 statt $78)
DungeonChecksSlideIn:
        call DungeonChecksIndex
        cp   $FF
        ld   b, $78
        jr   z, .limit
        ld   b, $68
.limit:
        ld   a, [$DE0A]
        sub  $04
        cp   b
        jr   nc, .store
        ld   hl, $DB96       ; wGameplaySubtype
        inc  [hl]
        ld   a, b
.store:
        ld   [$DE0A], a
        ret

; Beim Öffnen des Menüs (Bildschirm aus): Truhen-Kacheln nach VRAM-Bank 1 kopieren, dann Bildschirm an
DungeonChecksLoadTiles:
        ldh  a, [$FFFE]      ; hIsGBC
        and  a
        jr   z, .lcdOn
        ld   a, $01
        ldh  [$FF4F], a      ; VBK = 1
        ; Die Kacheln gehören eigentlich zu Links Gegenständen (z.B. Feuerstab beim Ausholen):
        ; Original einmal sichern, DungeonChecksRestore schreibt es nach dem Menü zurück
        ld   a, [$DD8F]
        and  a
        jr   nz, .saved
        ld   hl, $8400
        ld   de, $DDA0
        ld   c, $20
.save:
        ld   a, [hl+]
        ld   [de], a
        inc  de
        dec  c
        jr   nz, .save
        ld   a, $01
        ld   [$DD8F], a
.saved:
        ld   hl, StatusChestTiles
        ld   de, $8400
        ld   c, $20
.copy:
        ld   a, [hl+]
        ld   [de], a
        inc  de
        dec  c
        jr   nz, .copy
        xor  a
        ldh  [$FF4F], a      ; VBK = 0
.lcdOn:
        ld   a, [$D6FD]      ; wLCDControl
        ldh  [$FF40], a      ; rLCDC
        ret

; Hauptschleife: zurück im Spiel (nicht mehr im Menü) -> gesicherte Kacheln wieder nach VRAM-Bank 1
DungeonChecksRestore:
        ld   a, [$DD8F]
        and  a
        ret  z
        ld   a, [$DB95]      ; wGameplayType
        cp   $0B             ; GAMEPLAY_WORLD
        ret  nz
        ld   hl, $DDA0
        ld   de, $8400
        ld   c, $20
.copy:
        ld   b, [hl]
        inc  hl
        di
.wait:
        ldh  a, [$FF41]      ; rSTAT: Modus 2/3 -> VRAM evtl. gesperrt
        and  $02
        jr   nz, .wait
        ld   a, $01
        ldh  [$FF4F], a      ; VBK = 1
        ld   a, b
        ld   [de], a
        xor  a
        ldh  [$FF4F], a      ; VBK = 0
        ei
        inc  de
        dec  c
        jr   nz, .copy
        xor  a
        ld   [$DD8F], a
        ret

StatusChestTiles:
        ; linke Hälfte einer Truhe (rechts gespiegelt), Farben wie das Foto-Symbol:
        ; 1 = schwarz (Hintergrund), 2 = grau, 3 = weiß
        db   $FF, $00, $FF, $00, $FF, $00, $FF, $3F, $C0, $7F, $C0, $7F, $FF, $7F, $C1, $7F
        db   $C3, $7F, $C1, $7F, $C0, $7F, $C0, $7F, $FF, $7F, $FF, $00, $FF, $00, $FF, $00

DungeonCheckTable:
        db   $44, $43, $48, $4B   ; "DCHK"
        ds   $180
