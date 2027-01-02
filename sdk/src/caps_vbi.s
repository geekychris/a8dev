; a8caps.h: the deferred vertical-blank routine. It applies what caps.c queued
; (the shown buffer, the scroll, the players) and collects the player collisions.
; While caps_lock is set it does neither; GTIA keeps the collisions latched.
;
; The players are double buffered: copying four tall shapes takes longer than
; the blank, so caps_pm_build (called by caps_sprite_commit, not from the blank)
; draws them into the PMG area that is not shown, and the blank only switches
; PMBASE and writes the positions and colours.
        .export         _caps_vbi_install
        .export         _caps_lock, _caps_flip_req, _caps_hit_bits
        .export         _caps_scroll_dirty, _caps_off, _caps_hsc, _caps_vsc, _caps_bottom
        .export         _caps_pm_req, _caps_hpos, _caps_col, _caps_src_lo, _caps_src_hi
        .export         _caps_dst, _caps_len, _caps_mask, _caps_pm_build

VVBLKD  = $0224
SETVBV  = $E45C
SDLSTL  = $0230
HPOSP0  = $D000
COLPM0  = $D012
PCOLR0  = $02C0
PMBASE  = $D407
P0PL    = $D00C
HITCLR  = $D01E
DLISTL  = $D402
HSCROL  = $D404
VSCROL  = $D405
PMG0    = $9800                 ; A8_PMG_ADDR, as pmg_init sets it
PMG1    = $B000                 ; the second area, between MAP0 and MAP1
PLAYERS = $0400                 ; in an area: player n one page up each
DL0     = $A400
DL1     = $A480
ROWS    = 25

.zeropage
dst:    .res 2                  ; the routine's own: it interrupts anything
pm_src: .res 2                  ; caps_pm_build's own: not used in the blank
pm_dst: .res 2

.bss
_caps_lock:             .res 1
_caps_flip_req:         .res 1
_caps_hit_bits:         .res 1
_caps_scroll_dirty:     .res 1
_caps_off:              .res 2
_caps_hsc:              .res 1
_caps_vsc:              .res 1
_caps_bottom:           .res 1
_caps_pm_req:           .res 1          ; the hidden players are ready to show
_caps_hpos:             .res 4
_caps_col:              .res 4
_caps_src_lo:           .res 4
_caps_src_hi:           .res 4
_caps_dst:              .res 4
_caps_len:              .res 4
_caps_mask:             .res 4
shown:                  .res 1
addr:                   .res 2
pm_shown:               .res 1          ; 0 = PMG0, 1 = PMG1
pm_slot:                .res 1
pm_old:                 .res 1
old_dst:                .res 8          ; what each area holds: 4 players x 2
old_len:                .res 8
old_vbi:                .res 2
installed:              .res 1

.code
_caps_vbi_install:
        ldx     #7
        lda     #0
:       sta     old_len,x
        dex
        bpl     :-
        ldx     #3
:       sta     _caps_len,x
        sta     _caps_hpos,x
        dex
        bpl     :-
        sta     pm_shown                ; pmg_init set PMBASE to PMG0
        sta     _caps_pm_req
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
        lda     _caps_pm_req
        beq     leave
        lda     #0
        sta     _caps_pm_req
        lda     pm_shown
        eor     #1
        sta     pm_shown
        tax
        lda     pm_page,x
        sta     PMBASE
        ldx     #3
show:   lda     _caps_hpos,x
        sta     HPOSP0,x
        lda     _caps_col,x             ; the register and the OS shadow
        sta     COLPM0,x
        sta     PCOLR0,x
        dex
        bpl     show

leave:  jmp     (old_vbi)

; Draw the queued shapes into the hidden PMG area. The caller waits for
; caps_pm_req = 0 first, so the blank does not switch areas meanwhile.
_caps_pm_build:
        lda     pm_shown
        eor     #1
        asl     a
        asl     a
        sta     pm_slot                 ; the hidden area's old_* entries: 0 or 4
        ldx     #3
player: ldy     pm_slot
        beq     first
        txa
        clc
        adc     #>(PMG1 + PLAYERS)
        bne     paged                   ; (always)
first:  txa
        clc
        adc     #>(PMG0 + PLAYERS)
paged:  sta     pm_dst+1
        txa
        clc
        adc     pm_slot
        sta     pm_old
        ; clear what this area showed last, unless the new shape covers it
        tay
        lda     old_dst,y
        sta     pm_dst
        cmp     _caps_dst,x
        bne     clear
        lda     _caps_len,x
        cmp     old_len,y
        bcs     cleared
clear:  lda     old_len,y
        tay
        beq     cleared
        lda     #0
:       dey
        sta     (pm_dst),y
        bne     :-                      ; sta keeps dey's flags
cleared:
        ldy     pm_old
        lda     _caps_len,x
        sta     old_len,y
        beq     drawn
        lda     _caps_dst,x
        sta     old_dst,y
        sta     pm_dst
        lda     _caps_src_lo,x
        sta     pm_src
        lda     _caps_src_hi,x
        sta     pm_src+1
        ldy     _caps_len,x
copy:   dey
        lda     (pm_src),y
        and     _caps_mask,x
        sta     (pm_dst),y
        cpy     #0
        bne     copy
drawn:  dex
        bpl     player
        rts

.rodata
bits:   .byte   1, 2, 4, 8
pm_page: .byte  >PMG0, >PMG1
map_hi: .byte   $A8, $B8
dl_lo:  .byte   <DL0, <DL1
dl_hi:  .byte   >DL0, >DL1
