; void unpack(const unsigned char *packed, unsigned char *room)
; tools/pack.py made what this takes apart, and says how

        .export _unpack
        .import popax
        .importzp ptr1, ptr2, ptr3, ptr4, sreg, tmp1, tmp2, tmp3

from     = ptr1
to       = ptr2
source   = ptr3
end      = ptr4
distance = sreg
bits     = tmp1                 ; the next ones on the left, and a 1 after them
count    = tmp2                 ; and tmp3
        .assert tmp3 = tmp2 + 1, error

        .code
_unpack:
        sta     to
        stx     to+1
        jsr     popax
        sta     from
        stx     from+1
        jsr     byte
        clc
        adc     to
        sta     end
        jsr     byte
        adc     to+1
        sta     end+1
        lda     #$80
        sta     bits

literals:
        jsr     number
        lda     from
        sta     source
        lda     from+1
        sta     source+1
        jsr     copy
        lda     source
        sta     from
        lda     source+1
        sta     from+1
        jsr     at_end
        beq     done
        jsr     next_bit
        bcs     elsewhere
        jsr     number
back:   sec                     ; from as far back as distance
        lda     to
        sbc     distance
        sta     source
        lda     to+1
        sbc     distance+1
        sta     source+1
        jsr     copy
        jsr     at_end
        beq     done
        jsr     next_bit
        bcc     literals
elsewhere:
        jsr     number
        ldx     count
        dex
        stx     distance+1
        jsr     byte
        clc
        adc     #1
        sta     distance
        bcc     :+
        inc     distance+1
:       jsr     number
        inc     count
        bne     back
        inc     count+1
        bne     back            ; always
done:   rts

at_end: lda     to
        cmp     end
        bne     :+
        lda     to+1
        cmp     end+1
:       rts

; Copy count bytes from source, which stays behind them
copy:   ldy     #0
@next:  lda     (source),y
        sta     (to),y
        inc     source
        bne     :+
        inc     source+1
:       inc     to
        bne     :+
        inc     to+1
:       lda     count
        bne     :+
        dec     count+1
:       dec     count
        lda     count
        ora     count+1
        bne     @next
        rts

; The next number in count
number: lda     #0
        sta     count+1
        lda     #1
        sta     count
@digit: jsr     next_bit
        bcc     @done
        jsr     next_bit
        rol     count
        rol     count+1
        bcc     @digit          ; always
@done:  rts

; The next bit in the carry
next_bit:
        asl     bits
        bne     :+
        jsr     byte
        sec
        rol
        sta     bits
:       rts

; The next byte in A. Keeps the carry.
byte:   ldy     #0
        lda     (from),y
        inc     from
        bne     :+
        inc     from+1
:       rts
