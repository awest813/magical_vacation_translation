.gba
.open "hacked.gba", 0x08000000

; Regular level up
.org 0x08016224 ; Don't display "になった"
nop
nop

; Magic level up
.org 0x08016504 ; Don't display "になった"
nop
nop
; Store a byte instead of a halfword. The value is used to calculate where the
; tiles of the text go. As a halfword it is too high and the tiles overwrite
; background graphics. Reported by dingledoop. Also in tools/update_patch.py.
.org 0x0801650C
strb r0, [r6]
.org 0x0801B5A0 ; position of LV
mov r2, 0xD0
lsl r2, r2, 0x0F

.close
