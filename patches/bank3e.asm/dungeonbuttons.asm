; Eigenes Stück ab $7E80 in Bank $3E (im Programm von bank3e.py ist kein Platz mehr), eingebaut von patches/bank3e.py.
; Einsprünge: $7E80 in jedem Bild (Hauptschleife), $7E83 beim Bildlauf, sobald die Objekte des neuen Raums geladen sind,
; $7E86 fragt, ob im Raum Schalterblöcke stehen.
; Bodenknöpfe (113, 139, 173, 191, 1C1, 253, 258): wSwitchButtonPressed ($C1CB) gilt im Original für die ganze Etage, bis man eine
; Treppe nimmt. Mit gemischten Räumen liegen oft mehrere Knöpfe auf einer Etage, dann wäre nach dem ersten auch jeder andere
; gedrückt (Truhe schon da, Türen schon offen). Deshalb merken, in welchen Räumen gedrückt wurde: $DD98-$DD9E, 0 = frei
; (Raum 0 gibt es nicht). Das Laden nach einem Warp löscht die Liste, wie das Original $C1CB.
        jp   DungeonButtonRemember
        jp   DungeonButtonRoom
        jp   DungeonHasBlocks

DungeonButtonRemember:
        ld   a, [$DB95]      ; wGameplayType
        cp   $0B
        ret  nz
        ld   a, [$DB96]      ; wGameplaySubtype: 0-3 = Raum wird nach einem Warp geladen
        cp   $04
        jr   c, .clear
        ld   a, [$C124]      ; wRoomTransitionState
        and  a
        ret  nz
        ld   a, [$C1CB]
        and  a
        ret  z
        call DungeonButtonFind
        ret  z
        ld   a, c            ; freier Platz?
        and  a
        ret  z
        ldh  a, [$FFF6]
        ld   [hl], a
        ret
.clear:
        ld   hl, $DD98
        ld   c, $07
        xor  a
.clearLoop:
        ld   [hl+], a
        dec  c
        jr   nz, .clearLoop
        ret

; Aktuellen Raum in der Liste suchen: Z = gefunden, sonst hl = freier Platz (c = 0: keiner frei)
DungeonButtonFind:
        ldh  a, [$FFF6]      ; hMapRoom
        ld   b, a
        ld   hl, $DD98
        ld   c, $07
.loop:
        ld   a, [hl]
        cp   b
        ret  z
        and  a
        jr   z, .free
        inc  hl
        dec  c
        jr   nz, .loop
.free:
        or   $01             ; NZ
        ret

; Bildlauf: Merker auf den Stand des neuen Raums setzen, in Räumen mit Knopf auch dessen Kacheln ($9140). In anderen Räumen
; bleiben die Kacheln, sonst spränge der Knopf im alten Raum noch im Bild wieder hoch.
DungeonButtonRoom:
        ld   a, [$DBA5]      ; wIsIndoor
        and  a
        ret  z
        call DungeonButtonFind
        ld   a, $60
        ld   b, $32          ; gedrückt: Bank $32, $7F00 (wie ReplaceTilesButtonPressed)
        ld   hl, $7F00
        jr   z, .set
        xor  a
        ld   b, $2D          ; oben: Bank $2D, $4C40 (wie ReplaceTiles_04)
        ld   hl, $4C40
.set:
        ld   [$C1CB], a
        ld   a, [$D6FA]      ; wRoomSwitchableObject (neuer Raum): 1 = Knopf. In 1C1 steht dort 2 (Schalterblöcke),
        dec  a
        jr   z, .tiles
        ld   a, [$C18E]      ; wRoomEvent: deshalb auch nach dem Auslöser "Knopf" (3) sehen
        and  $1F
        cp   $03
        ret  nz
.tiles:
        ld   de, $9140
        ld   c, $40
.copy:
        ld   a, b
        rst  $28             ; a = [Bank b : hl] (dungeonGfx.installReadHelper)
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

; Stehen im Raum Schalterblöcke? Z und a = 2: ja. Das Spiel merkt sich in wRoomSwitchableObject nur das letzte Objekt: 2 = Blöcke,
; 1 = Knopf. In 139 gibt es beides, dort steht 1. Im Original blieben die Blöcke deshalb beim Bildlauf in der Grundstellung
; stehen, wenn der Schalter anders stand (hohe Blöcke sahen niedrig aus und umgekehrt).
DungeonHasBlocks:
        ld   a, [$D6FA]      ; wRoomSwitchableObject
        cp   $02
        ret  z
        dec  a
        ret  nz              ; weder Knopf noch Blöcke
        ld   hl, $D711       ; wRoomObjects: 8 Reihen zu 16, davon 10 sichtbar (der Rest enthält keine Blöcke)
        ld   c, $80
.loop:
        ld   a, [hl+]
        cp   $DB             ; Blöcke $DB und $DC
        jr   z, .found
        cp   $DC
        jr   z, .found
        dec  c
        jr   nz, .loop
        inc  c               ; NZ
        ret
.found:
        ld   a, $02
        cp   a
        ret
