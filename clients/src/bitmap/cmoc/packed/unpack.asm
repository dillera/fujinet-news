* void unpack(const unsigned char *packed, unsigned char *room)
* tools/pack.py made what this takes apart, and says how

        EXPORT  _unpack

        SECTION bss
bits    rmb     1               the next ones on the left, and a 1 after them
end     rmb     2
distance rmb    2
        ENDSECTION

        SECTION code
* U = what is packed, Y = where to put it
_unpack EQU     *
        pshs    y,u
        ldu     6,s
        ldy     8,s
        ldb     ,u+
        lda     ,u+
        leax    d,y
        stx     >end
        lda     #$80
        sta     >bits

literals
        bsr     number
literal lda     ,u+
        sta     ,y+
        leax    -1,x
        bne     literal
        cmpy    >end
        beq     done
        bsr     bit
        bcs     elsewhere
        bsr     number
copy    pshs    u               X bytes from as far back as distance
        tfr     y,d
        subd    >distance
        tfr     d,u
copied  lda     ,u+
        sta     ,y+
        leax    -1,x
        bne     copied
        puls    u
        cmpy    >end
        beq     done
        bsr     bit
        bcc     literals
elsewhere
        bsr     number
        tfr     x,d
        decb
        tfr     b,a
        ldb     ,u+
        addd    #1
        std     >distance
        bsr     number
        leax    1,x
        bra     copy
done    puls    y,u,pc

* The next number in X
number  ldd     #1
digit   bsr     bit
        bcc     whole
        bsr     bit
        rolb
        rola
        bra     digit
whole   tfr     d,x
        rts

* The next bit in the carry. Keeps the other registers.
bit     asl     >bits
        bne     has_bit
        pshs    a
        lda     ,u+
        orcc    #1
        rola
        sta     >bits
        puls    a
has_bit rts
        ENDSECTION
