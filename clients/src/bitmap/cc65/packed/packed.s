; More fonts: see ../data.s. The makefile packs them with tools/pack.py.

        .export _font_times, _font_schoolbook, _font_cherry, _font_departure, _font_courier

        .rodata
_font_times:    .incbin "timR10.pfz"
_font_schoolbook: .incbin "ncenR10.pfz"
_font_cherry:   .incbin "cherry11.pfz"
_font_departure: .incbin "departure11.pfz"
_font_courier:  .incbin "courR12.pfz"
