; Truhen-Zähler im Status-Fenster (Start-Menü, SELECT halten):
; In einem Dungeon kommt unter "Herzteile" und "Fotos" eine dritte Zeile dazu: Truhen-Symbol und XX/YY
; (XX = schon geholte Item-Plätze dieses Dungeons, YY = alle Item-Plätze dieses Dungeons).
; Statt der Fotos steht dort im Dungeon: Schlüssel-Symbol und XX/YY (gefundene kleine Schlüssel, auch verbrauchte, von allen
; dieses Dungeons). Eine vierte Zeile geht nicht, dafür reichen die 40 Sprites nicht.
;
; Tabelle (wird von patches/dungeonChecks.py gefüllt, gefunden über die Kennung "DCHK"):
;   je Dungeon 0-8 (hMapId 0-7, Farb-Dungeon = 8) nacheinander: Anzahl n (Bit 7: im Seed gibt es keinen Kompass dafür),
;   dann n Einträge zu je 2 Bytes:
;     +0 Raum (niedriges Byte)
;     +1 Bit 4/5: Merker im Raum-Status ($10 Truhe/Schlüssel/Herzcontainer, $20 Eule),
;        Bit 0-1: Raumgruppe (0 = $D900, 1 = $DA00, 2 = $DDE0 Farb-Dungeon)
; Zweite Tabelle (Kennung "DKEY"): je Dungeon ein Byte, Anzahl aller kleinen Schlüssel dieses Dungeons im Seed.
;   0 = es gibt keine, dann bleiben die Fotos. Bit 7: im Seed gibt es keine Karte dafür.
; Die Gesamtzahl der Schlüssel steht erst mit der Karte da, die der Truhen erst mit dem Kompass, vorher "??". Gibt es das
; Item im Seed nicht (Bit 7), steht sie immer da.
; Gefundene Schlüssel zählt DungeonKeyFound (aufgerufen aus chest.asm, sobald ein Schlüssel gutgeschrieben wird), egal wo
; sie lagen. Der Zähler wird mitgespeichert: Er liegt im Raum-Status von neun leeren, unerreichbaren Räumen.
;
; Grafik: 8x16-Sprites aus VRAM-Bank 1, dort dauerhaft geladen (patches/dungeonChecks.py): Schlüssel $E0-$E3,
; Truhe $E4/$E5, Fragezeichen $E6/$E7. Nur GBC, auf dem DMG gibt es keine dritte Zeile.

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
        ld   hl, $7618 + 4   ; Tabelle "DCHK" (dungeonChecks.py: TABLES)
        and  a
        ret  z
        ld   c, a
.skip:
        ld   a, [hl]
        add  a, a            ; 2 Bytes je Eintrag (Bit 7 fällt dabei heraus)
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
        push af
        call DungeonKeysRender
        pop  af
        call DungeonChecksList
        call DungeonChecksCount
        ld   a, [$DBCD]      ; wHasDungeonCompass
        call DungeonChecksTotal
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
        call DungeonChecksXXYY
        ld   a, $7C
        call DungeonChecksSprite
        ld   a, $7C
        jp   DungeonChecksSprite

; b = Gesamtzahl, Bit 7 = in diesem Seed gibt es die Karte bzw. den Kompass dieses Dungeons nicht. a = Item vorhanden.
; Fehlt das Item, obwohl es eins gibt, wird b = $FF ("??")
DungeonChecksTotal:
        bit  7, b
        res  7, b
        ret  nz
        and  a
        ret  nz
        ld   b, $FF
        ret

; "XX/YY" aus c und b, b = $FF: "XX/??"
DungeonChecksXXYY:
        ld   a, c
        call DungeonChecksNumber
        ld   a, $7A          ; "/"
        call DungeonChecksSprite
        ld   a, b
        cp   $FF
        jp   nz, DungeonChecksNumber
        ld   de, StatusUnknown
        ld   c, $02
        jp   DungeonChecksSprites

; Zeile 2 im Dungeon: Schlüssel statt Fotos (Sprites 16-22 überschreiben), a = Dungeon-Nummer
DungeonKeysRender:
        ld   e, a
        add  a, $84          ; Tabelle "DKEY" bei $7180 (dungeonChecks.py: TABLES)
        ld   l, a
        ld   h, $71
        ld   b, [hl]         ; b = alle, Bit 7 = keine Karte im Seed
        ld   a, b
        and  $7F
        ret  z
        ld   a, [$DBCC]      ; wHasDungeonMap
        call DungeonChecksTotal
        ld   a, e
        call DungeonKeysCounter
        ld   a, [hl]
        and  $7F             ; Bit 7 würde das Spiel setzen, wenn man den Raum doch einmal beträte
        ld   c, a            ; c = gefunden
        ld   a, [$C040]      ; Position des Foto-Symbols
        ldh  [$FFE2], a
        ld   a, [$C041]
        ldh  [$FFE1], a
        ld   hl, $C040
        ld   de, StatusKeyHead
        push bc
        ld   c, $02
        call DungeonChecksSprites
        pop  bc
        jp   DungeonChecksXXYY

; Ein kleiner Schlüssel von Dungeon a (0-8) wurde gefunden, a bleibt erhalten
DungeonKeyFound:
        push af
        call DungeonKeysCounter
        inc  [hl]
        pop  af
        ret

; hl = Zähler des Dungeons a (0-8)
DungeonKeysCounter:
        ld   hl, DungeonKeysCounterTable
        add  a, a
        add  a, l
        ld   l, a
        jr   nc, .noCarry
        inc  h
.noCarry:
        ld   a, [hl+]
        ld   h, [hl]
        ld   l, a
        ret

DungeonKeysCounterTable:     ; Raum-Status der Räume 1AE 1AF 1DE 1DF 22F 277 278 279 2D4
        dw   $D9AE, $D9AF, $D9DE, $D9DF, $DA2F, $DA77, $DA78, $DA79, $DAD4

; Liste ab hl auszählen: b = alle (YY), c = davon geholt (XX)
DungeonChecksCount:
        ld   b, [hl]         ; b = Anzahl (YY), dient als Schleifenzähler
        push bc              ; YY merken, mit Bit 7 (kein Kompass im Seed)
        res  7, b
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
        ret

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
        db   $7C, $03, $E4, $0B, $E4, $2B
StatusKeyHead:        ; Schlüssel links, rechts, aus VRAM-Bank 1
        db   $E0, $0B, $E2, $0B
StatusUnknown:        ; "??", aus VRAM-Bank 1
        db   $E6, $0B, $E6, $0B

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

; Früher wurden hier beim Öffnen des Menüs Kacheln kopiert. Die Symbole sind jetzt dauerhaft geladen, der Eintrag in der
; Sprungtabelle (main.asm) bleibt frei.
DungeonChecksUnused:
        ret
