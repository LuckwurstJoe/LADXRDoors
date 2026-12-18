; Wird von patches/statusBar.py an feste Stelle in Bank $3E gelegt ($7000) und aus der Hauptschleife aufgerufen.
; Leiste unten in Dungeons (wie in Oracle of Ages/Seasons): statt des Rubin-Symbols ein Schlüssel mit der Anzahl der
; kleinen Schlüssel dieses Dungeons (mehr als 9: X), links daneben das Symbol des Nightmare Keys, sobald man ihn hat.
; Außerhalb kommt das Rubin-Symbol zurück. Nur GBC.
; Platz für den Nightmare Key schafft patches/statusBar.py ("B[ ... A[ ..." statt "B[ ... ] A[ ... ]").
; Die fünf Kacheln liegen dauerhaft in VRAM-Bank 1 (patches/statusBar.py): $D8/$D9 Nightmare Key, $DA X, $DB Schlüssel,
; $DC x. Läuft in jedem Bild, geschrieben wird nur, wenn die Leiste nicht stimmt.
DungeonKeysUpdate:
        ldh  a, [$FFFE]      ; hIsGBC
        and  a
        ret  z
        ld   a, [$DB95]      ; wGameplayType
        cp   $0B             ; GAMEPLAY_WORLD
        ret  nz
        ld   a, [$DB96]      ; wGameplaySubtype
        cp   $07
        ret  nz
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        jp   z, .outside
        ldh  a, [$FFF7]      ; hMapId
        inc  a               ; Farb-Dungeon = $FF
        cp   $09
        jp   nc, .outside

        ; d = Kachel der Anzahl, c = obere Kachel neben den Items ($D8 Nightmare Key, $7F leer)
        ld   a, [$DBD0]      ; wSmallKeysCount
        ld   d, $DA          ; X
        cp   $0A
        jr   nc, .count
        add  a, $B0
        ld   d, a            ; Ziffer
.count:
        ld   a, [$DBCF]      ; wHasDungeonBossKey
        and  a
        ld   c, $7F
        jr   z, .noBossKey
        ld   c, $D8
.noBossKey:
        ld   hl, $9C09
        call .read
        cp   c
        jr   nz, .draw
        inc  l
        call .read
        cp   $DB
        jr   nz, .draw
        ld   l, $0C
        call .read
        cp   d
        ret  z
.draw:
        ld   a, $01
        ldh  [$FF4F], a      ; rVBK
        ; Attribute: eigene Kacheln aus Bank 1, Nightmare Key Palette 3 (in allen Dungeons gleich), sonst Palette 1
        ld   a, c
        cp   $7F
        ld   a, $01
        jr   z, .attrBoss
        ld   a, $0B
.attrBoss:
        ld   hl, $9C29
        call .write
        ld   l, $09
        ld   a, e            ; wie eben geschrieben
        call .write
        ld   a, $09
        call .write
        ld   a, $09
        call .write
        ld   a, d
        cp   $DA
        ld   a, $09
        jr   z, .attrLast
        ld   a, $01          ; Ziffern aus Bank 0
.attrLast:
        call .write
        xor  a
        ldh  [$FF4F], a
        ld   l, $09
        ld   a, c
        call .write
        ld   a, $DB
        call .write
        ld   a, $DC
        call .write
        ld   a, d
        call .write
        ld   l, $29
        ld   a, c
        cp   $7F
        jr   z, .write       ; leer
        inc  a               ; untere Hälfte
        jr   .write

.outside:
        ld   hl, $9C0A
        call .read
        cp   $DB
        ret  nz              ; nicht unsere Anzeige
        ld   a, $01
        ldh  [$FF4F], a
        ld   l, $29
        call .write
        ld   l, $09
        ld   a, $01
        call .write
        ld   a, $02
        call .write
        ld   a, $02
        call .write
        ld   a, $02
        call .write
        xor  a
        ldh  [$FF4F], a
        ld   l, $29
        ld   a, $7F
        call .write
        ld   l, $09
        ld   a, $7F
        call .write
        ld   a, $CF          ; Rubin-Symbol
        call .write
        ld   a, $7F
        call .write
        ld   a, $7F
.write:                      ; a -> [hl+], sobald der Grafikspeicher frei ist
        ld   e, a
        di
.waitWrite:
        ldh  a, [$FF41]
        and  $02
        jr   nz, .waitWrite
        ld   a, e
        ldi  [hl], a
        ei
        ret
.read:
        di
.waitRead:
        ldh  a, [$FF41]
        and  $02
        jr   nz, .waitRead
        ld   a, [hl]
        ei
        ret
