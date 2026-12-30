* Made by make_colors.py. Each theme has HSCREEN 1's four colors, and then what is
* different in HSCREEN 2: its colors 3 to 15.

        EXPORT  _themes

        SECTION rodata
_themes EQU     *
        FCB     $09,$34,$3B,$3F    Blue
        FCB     $36,$34,$26,$3B,$08,$3F,$36,$1F,$09,$25,$2C,$2D,$3F
        FCB     $00,$34,$19,$38    Night
        FCB     $36,$34,$26,$19,$01,$38,$37,$18,$00,$25,$2C,$2D,$38
        FCB     $3F,$24,$09,$00    Paper
        FCB     $34,$26,$24,$09,$3B,$00,$20,$07,$3F,$25,$28,$0D,$00
        FCB     $00,$36,$10,$12    Green
        FCB     $36,$32,$16,$10,$02,$17,$36,$10,$00,$12,$13,$1A,$12
        FCB     $00,$26,$22,$34    Amber
        FCB     $37,$36,$34,$22,$04,$34,$37,$22,$00,$26,$22,$20,$34
        ENDSECTION
