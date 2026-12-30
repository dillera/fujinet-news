* More fonts: see ../fonts.asm. The makefile packs them with tools/pack.py.

_font_times     EXPORT
_font_schoolbook EXPORT
_font_cherry    EXPORT
_font_departure EXPORT
_font_courier   EXPORT

        SECTION rodata
_font_times     INCLUDEBIN "../../../../_cache/coco-fonts/timR10.pfz"
_font_schoolbook INCLUDEBIN "../../../../_cache/coco-fonts/ncenR10.pfz"
_font_cherry    INCLUDEBIN "../../../../_cache/coco-fonts/cherry11.pfz"
_font_departure INCLUDEBIN "../../../../_cache/coco-fonts/departure11.pfz"
_font_courier   INCLUDEBIN "../../../../_cache/coco-fonts/courR12.pfz"
        ENDSECTION
