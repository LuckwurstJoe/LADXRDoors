; Door Shuffle: Wo kommt Link im Zielraum an? Fester Platz 3E:7F40 (patches/bank3e.py).
; Die Lage im verlassenen Durchgang wird anteilig auf den Zieldurchgang übertragen: links bleibt links, rechts bleibt rechts.
; Steckt Link am Rand in der Wand (Wallclip: 2 Pixel tiefer als beim seitlichen Drücken, in der Höhe 3), steckt er drüben genauso tief.
; Umrechnungen: Bank $37 ab $5D00 (hoch/runter) und $7E00 (rechts/links), je 8 Bytes (patches/doorShuffle.py, _arrival_class). Alles in Pixeln:
;   +0 von der äußersten Stelle im verlassenen Durchgang bis zu seiner Mitte   +1 Wandtiefe
;   +2 Breite des Bereichs ohne Wandtiefe   +3 / +4 Verhältnis der Breiten (Ziel / verlassen)
;   +5 von der Mitte des Ziels zurück bis zum Anfang seines Bereichs ohne Wandtiefe
;   +6 / +7 von der Mitte des Ziels bis zur äußersten Stelle davor / danach
;
; Eingabe: hl zeigt auf +6 des Eintrags, b = Links Koordinate beim Verlassen. Ausgabe: a = neue Koordinate
DoorShuffleArrival:
        push de
        push bc
        ld   a, $37
        rst  $28
        ld   d, a            ; d = Mitte des Zieldurchgangs
        inc  l
        ld   a, $37
        rst  $28
        and  $FC
        jr   z, .center
        ld   e, a            ; Nummer * 4
        ld   a, l
        sub  $05             ; +2: Mitte des verlassenen Durchgangs
        ld   l, a
        ld   a, $37
        rst  $28
        ld   h, $5D
        bit  1, a
        jr   nz, .vertical
        ld   h, $7E
.vertical:
        and  $7C
        add  a, a
        ld   c, a
        ld   a, h
        sla  e               ; Nummer * 8
        adc  a, $00
        ld   h, a
        ld   l, e
        ; q = Abstand von der äußersten Stelle
        call .next
        add  a, b
        sub  c
        jr   nc, .notBelow   ; Übertrag aus der Addition kommt nicht vor (höchstens $90 + $58)
        xor  a
.notBelow:
        ld   b, a            ; b = q
        call .next
        ld   e, a            ; e = Wandtiefe
        ld   a, b
        cp   e
        jr   c, .low
        sub  e
        ld   b, a            ; b = Stelle im Bereich ohne Wandtiefe
        call .next
        cp   b
        jr   c, .high
        ; Anteilig: b * +3 / +4, davor steht der Anfang des Bereichs
        call .next
        ld   c, a            ; c = Zähler
        call .next
        push af
        call .next
        cpl
        inc  a
        add  a, d
        ld   d, a            ; d = Anfang
        pop  af
        ld   e, a            ; e = Nenner
        xor  a
        inc  b
        jr   .scaleTest
.scale:
        add  a, c
.reduce:
        cp   e
        jr   c, .scaleTest
        sub  e
        inc  d
        jr   .reduce
.scaleTest:
        dec  b
        jr   nz, .scale
.center:
        ld   a, d
        pop  bc
        pop  de
        ret
.low:
        ld   a, l            ; von +2 nach +6
        add  a, $04
        ld   l, a
        call .next
        cpl
        inc  a
        add  a, d
        add  a, b
        jr   .done
.high:
        cpl                  ; b - Breite = wie tief in der Wand (1 bis Wandtiefe)
        inc  a
        add  a, b
        cp   e
        jr   c, .depth
        ld   a, e
.depth:
        sub  e
        ld   b, a            ; 0 = ganz tief, sonst negativ
        ld   a, l            ; von +3 nach +7
        add  a, $04
        ld   l, a
        call .next
        add  a, d
        add  a, b
.done:
        pop  bc
        pop  de
        ret
.next:
        ld   a, $37
        rst  $28
        inc  hl
        ret
