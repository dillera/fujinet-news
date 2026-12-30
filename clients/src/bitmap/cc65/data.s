; The fonts. On the Apple II the makefile converts them to its own format first.
; Those that only articles have are in serif or packed.

        .export _font_body, _font_bold, _font_small, _font_logo

        .rodata
_font_body:     .incbin "helvR10.pf"
_font_bold:     .incbin "helvB10.pf"
_font_small:    .incbin "helvR08.pf"
_font_logo:     .incbin "logo.pf"
