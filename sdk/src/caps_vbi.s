; a8caps.h: the deferred vertical-blank routine. It applies what caps.c queued
; (the shown buffer, the scroll, the players) and collects the player collisions.
; While caps_lock is set it does neither; GTIA keeps the collisions latched.
        .export         _caps_vbi_install
        .export         _caps_lock, _caps_flip_req, _caps_hit_bits
        .export         _caps_scroll_dirty, _caps_off, _caps_hsc, _caps_vsc, _caps_bottom
        .export         _caps_spr_dirty, _caps_hpos, _caps_src_lo, _caps_src_hi
        .export         _caps_dst, _caps_len, _caps_mask

VVBLKD  = $0224
SETVBV  = $E45C
SDLSTL  = $0230
HPOSP0  = $D000
P0PL    = $D00C
HITCLR  = $D01E
DLISTL  = $D402
HSCROL  = $D404
VSCROL  = $D405
PLAYER0 = $9C00                 ; A8_PMG_ADDR + $400; player n one page up
DL0     = $A400
DL1     = $A480
ROWS    = 25

.zeropage
src:    .res 2                  ; the routine's own: it interrupts anything
dst:    .res 2

.bss
_caps_lock:             .res 1
_caps_flip_req:         .res 1
_caps_hit_bits:         .res 1
_caps_scroll_dirty:     .res 1
_caps_off:              .res 2
_caps_hsc:              .res 1
_caps_vsc:              .res 1
_caps_bottom:           .res 1
_caps_spr_dirty:        .res 1
_caps_hpos:             .res 4
_caps_src_lo:           .res 4
_caps_src_hi:           .res 4
_caps_dst:              .res 4
_caps_len:              .res 4
_caps_mask:             .res 4
shown:                  .res 1
addr:                   .res 2
old_dst:                .res 4
old_len:                .res 4
old_vbi:                .res 2
installed:              .res 1

.code
_caps_vbi_install:
        ldx     #3
        lda     #0
:       sta     old_len,x
        sta     _caps_len,x
        sta     _caps_hpos,x
        dex
        bpl     :-
        sta     _caps_hit_bits
        sta     HITCLR
        lda     installed
        bne     done
        inc     installed
        lda     VVBLKD
        sta     old_vbi
        lda     VVBLKD+1
        sta     old_vbi+1
        ldy     #<vbi
        ldx     #>vbi
        lda     #7              ; the deferred vector
        jsr     SETVBV
done:   rts

vbi:    cld
        lda     _caps_lock
        beq     :+
        jmp     leave
:       ; collisions: bit n = player n touched another
        ldx     #3
hit:    lda     P0PL,x
        and     #$0F
        beq     :+
        lda     bits,x
        ora     _caps_hit_bits
        sta     _caps_hit_bits
:       dex
        bpl     hit
        sta     HITCLR

        ldx     _caps_flip_req
        beq     scroll
        dex
        stx     shown
        lda     #0
        sta     _caps_flip_req
        inc     _caps_scroll_dirty      ; the other list needs the scroll too

scroll: lda     _caps_scroll_dirty
        beq     sprites
        lda     #0
        sta     _caps_scroll_dirty
        ; addr = map of the shown buffer ($A800 / $B800) + offset
        lda     _caps_off
        sta     addr
        ldx     shown
        lda     _caps_off+1
        clc
        adc     map_hi,x
        sta     addr+1
        lda     dl_lo,x
        sta     dst
        lda     dl_hi,x
        sta     dst+1
        ldy     #4              ; the first LMS address (3 blanks + opcode)
        ldx     #0
row:    lda     addr
        sta     (dst),y
        iny
        lda     addr+1
        sta     (dst),y
        iny
        iny                     ; past the next opcode
        inx
        cpx     #ROWS
        beq     rows_done
        cpx     #ROWS-1
        bne     next
        lda     _caps_bottom
        bne     row             ; at the bottom the spare line repeats the last row
next:   clc
        lda     addr
        adc     #64
        sta     addr
        bcc     row
        inc     addr+1
        bne     row             ; (always)
rows_done:
        lda     _caps_hsc
        sta     HSCROL
        lda     _caps_vsc
        sta     VSCROL
        lda     dst
        sta     DLISTL
        sta     SDLSTL
        lda     dst+1
        sta     DLISTL+1
        sta     SDLSTL+1

sprites:
        lda     _caps_spr_dirty
        beq     leave
        lda     #0
        sta     _caps_spr_dirty
        ; clear every old shape first, then draw the new ones
        ldx     #3
clear:  ldy     old_len,x
        beq     cleared
        lda     old_dst,x
        sta     dst
        txa
        clc
        adc     #>PLAYER0
        sta     dst+1
        lda     #0
:       dey
        sta     (dst),y
        bne     :-              ; sta keeps dey's flags
cleared:
        dex
        bpl     clear

        ldx     #3
player: lda     _caps_hpos,x
        sta     HPOSP0,x
        lda     _caps_len,x
        sta     old_len,x
        beq     drawn
        lda     _caps_dst,x
        sta     old_dst,x
        sta     dst
        txa
        clc
        adc     #>PLAYER0
        sta     dst+1
        lda     _caps_src_lo,x
        sta     src
        lda     _caps_src_hi,x
        sta     src+1
        ldy     old_len,x
copy:   dey
        lda     (src),y
        and     _caps_mask,x
        sta     (dst),y
        cpy     #0
        bne     copy
drawn:  dex
        bpl     player

leave:  jmp     (old_vbi)

.rodata
bits:   .byte   1, 2, 4, 8
map_hi: .byte   $A8, $B8
dl_lo:  .byte   <DL0, <DL1
dl_hi:  .byte   >DL0, >DL1
