; unsigned char extra_banks(void)
; How many banks of 16K an XL or XE has besides its 64K: 4 in a 130XE, and more with an
; expansion. PORTB chooses the one at $4000, with different bits for each kind of expansion, so
; try all of them. Each bank gets a number, and those that still have theirs at the end exist.
; Then everything is as it was. Call it with the screen off: ANTIC sees some of this too.

        .include "atari.inc"

        .export _extra_banks

WINDOW  = $4000                 ; not $5000, where some of the bits put the self test
CHOICES = 64
NONE    = $FF
KEEP    = %00000001             ; the OS stays, and bit 4 is 0, for the processor to see a bank

        .segment "LOWCODE"      ; below the window, like the 6502's stack
_extra_banks:
        php
        sei
        lda     #0
        sta     NMIEN
        lda     PORTB
        sta     port
        lda     WINDOW
        sta     own

        ldx     #CHOICES-1
@save:  jsr     choose
        lda     WINDOW
        pha
        dex
        bpl     @save

        ldx     #CHOICES-1
@mark:  jsr     choose
        stx     WINDOW
        dex
        bpl     @mark
        lda     port            ; without a bank, it was the program's own memory
        sta     PORTB
        lda     #NONE
        sta     WINDOW

        ldy     #0
        ldx     #CHOICES-1
@count: jsr     choose
        cpx     WINDOW
        bne     :+
        iny
:       dex
        bpl     @count

        ldx     #0
@restore:
        jsr     choose
        pla
        sta     WINDOW
        inx
        cpx     #CHOICES
        bne     @restore
        lda     port
        sta     PORTB
        lda     own
        sta     WINDOW

        lda     #$40
        sta     NMIEN
        plp
        tya
        ldx     #0
        rts

; Bits 0 to 5 of X are PORTB's 1, 2, 3, 5, 6 and 7. Keeps X and Y.
choose: txa
        and     #%00000111
        asl     a
        sta     bits
        txa
        and     #%00111000
        asl     a
        asl     a
        ora     bits
        ora     #KEEP
        sta     PORTB
        rts

port:   .res    1
own:    .res    1
bits:   .res    1
