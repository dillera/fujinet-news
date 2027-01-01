; Turning the KERNAL off and on, to get at the RAM under it, and leaving for good

        .export _kernal_off, _kernal_on, _catch_nmi, _restart

PORT    = $01
KERNAL  = $36                   ; the KERNAL and the I/O, but not BASIC
RAM     = $35                   ; only the I/O
ALL     = $37

NMINV   = $0318
NMI     = $FFFA                 ; above the bitmap, which ends at $FF3F
RESET   = $FCE2

        .code
_kernal_off:
        sei
        lda     #RAM
        sta     PORT
        rts

_kernal_on:
        lda     #KERNAL
        sta     PORT
        cli
        rts

; RESTORE gives an interrupt that can't be turned off. Do nothing, with the KERNAL or without.
_catch_nmi:
        lda     #<nothing
        ldx     #>nothing
        sta     NMINV
        stx     NMINV+1
        sta     NMI             ; writing goes to the RAM
        stx     NMI+1
        rts
nothing:
        rti

; Propfont has BASIC's part of the zero page, so start the C64 again
_restart:
        sei
        lda     #ALL
        sta     PORT
        jmp     RESET
