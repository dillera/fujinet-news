* From the shadow, with 8 pixels in a byte, to the screen, with 4 or 2

        EXPORT  _spread
        EXPORT  _spread_16
        EXPORT  _tint
        EXPORT  _and_bytes
        EXPORT  _color_logo

* Tables that screen.c makes: for each byte from $80 to $FF, and then from 0 to $7F, what its
* left four bits become, and its right ones
LEFT    EQU     $0400
RIGHT   EQU     $0500

HALF    MACRO
        lda     ,u+
        ldb     a,x
        stb     ,y++
        ENDM

* 40 of them, 8 at a time
HALVES  MACRO
        ldb     #5
        pshs    b
@next   equ     *
        HALF
        HALF
        HALF
        HALF
        HALF
        HALF
        HALF
        HALF
        dec     ,s
        bne     @next
        leas    1,s
        ENDM

        SECTION code
* void spread(const unsigned char *from, unsigned char *to)
* Copy a line of 40 bytes to one of 80: every bit becomes two. First what the left four bits of
* each byte become, and then the right four. 38 cycles for a byte.
_spread EQU     *
        ldd     2,s
        ldx     4,s
        pshs    y,u
        tfr     x,y
        tfr     d,u
        ldx     #LEFT+128       offsets are signed: from the middle they reach all of a table
        HALVES
        leau    -40,u
        leay    -79,y
        ldx     #RIGHT+128
        HALVES
        puls    y,u,pc

* void spread_16(const unsigned char *from, unsigned char *to, const unsigned *style,
*                unsigned char count)
* Every bit becomes four. The style has what the 16 values of four bits become: two bytes.
* 59 cycles for a byte.
_spread_16 EQU  *
        pshs    y,u
        ldu     6,s
        ldy     8,s
        ldx     10,s
        lda     13,s
        pshs    a
@next   ldb     ,u
        andb    #$F0
        lsrb
        lsrb
        lsrb
        ldd     b,x
        std     ,y++
        ldb     ,u+
        andb    #$0F
        aslb
        ldd     b,x
        std     ,y++
        dec     ,s
        bne     @next
        puls    a,y,u,pc

* void color_logo(unsigned char *at, const unsigned char *mask, const unsigned char *pairs,
*                 unsigned char count)
* For each byte of the mask, which has four pixels, two bytes of the screen lose the bits that
* they don't have in pairs, which has a byte for each two pixels
_color_logo EQU *
        pshs    y,u
        ldy     6,s
        ldu     8,s
        ldx     10,s
        lda     13,s
        pshs    a
@next   ldb     ,u
        lsrb
        lsrb
        lsrb
        lsrb
        ldb     b,x
        andb    ,y
        stb     ,y+
        ldb     ,u+
        andb    #$0F
        ldb     b,x
        andb    ,y
        stb     ,y+
        dec     ,s
        bne     @next
        puls    a,y,u,pc

* void tint(unsigned char *at, unsigned char words, unsigned char mask)
* Take a bit from the pixels that are 3, with $55 in the mask to make them 1, or $AA for 2
_tint   EQU     *
        ldx     2,s
        ldb     5,s
        lda     7,s
        pshs    d
        ldd     ,x
@next   anda    ,s
        andb    ,s
        std     ,x++
        ldd     ,x
        dec     1,s
        bne     @next
        puls    d,pc

* void and_bytes(unsigned char *at, const unsigned char *mask, unsigned char count)
_and_bytes EQU  *
        ldx     2,s
        ldb     7,s
        pshs    u
        ldu     6,s
@next   lda     ,u+
        anda    ,x
        sta     ,x+
        decb
        bne     @next
        puls    u,pc
        ENDSECTION
