; chain -> chain_b -> chain_c: writes table[counter & 7] = counter
        .export _chain
        .import _counter, _table

        .code
_chain:
        jsr     chain_b
        rts

chain_b:
        jsr     chain_c
        nop
        rts

chain_c:
        lda     _counter
        and     #7
        tax
        lda     _counter
        sta     _table,x
        rts
