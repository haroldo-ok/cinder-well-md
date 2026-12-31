/* The inner loop of the footage player (68000).
 *
 * u16 draw_cells(u16 *want, u16 *vram, u16 left, u16 *list, u16 room, u16 until)
 * Walks the last `left` cells of the map. Wherever the page differs from the wanted picture: notes the new tile, unpacks it into
 * dr_buf unless it is there already, and adds the cell to `list`, runs of (first, last + 1) ended by 0xFFFF; list[-1] must be 0xFFFF. Stops after `room` tiles or when the beam
 * is on a line from `until` to 223. Returns how many cells are still to be looked at. dr_mask collects changed bits (palettes). */
        .text
        .globl  draw_cells
draw_cells:
        movem.l %d2-%d7/%a2-%a6,-(%sp)
        movem.l 48(%sp),%a3-%a4                 /* want, page */
        move.l  56(%sp),%d7                     /* cells left */
        subq.w  #1,%d7
        move.l  60(%sp),%a2                     /* list */
        move.l  64(%sp),%d6                     /* room */
        move.l  68(%sp),%d4                     /* line to stop at */
        lea     dr_in,%a5
        lea     dr_buf,%a6
        moveq   #0,%d5
        bra.s   scan
next:   subq.w  #1,%d7
        bmi     done
scan:   move.w  (%a3)+,%d0
        cmp.w   (%a4)+,%d0
        dbne    %d7,scan
        beq     done                            /* ran out of cells */
        move.b  0xC00008,%d1
        cmp.b   %d4,%d1
        bcs.s   1f
        cmp.b   #224,%d1
        bcc.s   1f
        btst    #3,0xC00005                     /* at 50 Hz the counter passes these numbers again inside the blank */
        beq     stop
1:      subq.w  #1,%d6
        bmi     stop
        move.w  -(%a4),%d1
        eor.w   %d0,%d1
        or.w    %d1,%d5
        move.w  %d0,(%a4)+
        move.w  #719,%d1
        sub.w   %d7,%d1                         /* the cell's number */
        cmp.w   -2(%a2),%d1
        bne.s   2f
        addq.w  #1,-2(%a2)                      /* right after the last one: a longer run */
        bra.s   3f
2:      move.w  %d1,(%a2)+
        move.w  %d1,(%a2)
        addq.w  #1,(%a2)+
3:      add.w   %d1,%d1
        cmp.w   (%a5,%d1.w),%d0
        beq     next
        move.w  %d0,(%a5,%d1.w)
        lsl.w   #4,%d1
        lea     (%a6,%d1.w),%a1
        moveq   #0,%d1
        move.w  %d0,%d1
        and.w   #0x1FFF,%d1
        cmp.w   dr_n2,%d1
        bcs     two
        cmp.w   dr_n24,%d1
        bcs     four
/* 16 colours, as they are */
        lsl.l   #5,%d1
        move.l  dr_raw,%a0
        add.l   %d1,%a0
        .rept 8
        move.l  (%a0)+,(%a1)+
        .endr
        bra     next
/* 4 colours in two bit planes: row = c0 ^ (b & x2) ^ (a & (x1 ^ (b & x3))) */
four:   movem.l %d4-%d7/%a2,-(%sp)
        move.l  %d1,%d0
        lsl.l   #3,%d1
        add.l   %d0,%d1
        add.l   %d1,%d1
        move.l  dr_four,%a0
        add.l   %d1,%a0
        lea     rep,%a2
        move.w  (%a0)+,%d0
        rol.w   #6,%d0
        moveq   #0x3C,%d1
        and.w   %d0,%d1
        move.l  (%a2,%d1.w),%d4
        rol.w   #4,%d0
        moveq   #0x3C,%d1
        and.w   %d0,%d1
        move.l  (%a2,%d1.w),%d5
        eor.l   %d4,%d5
        rol.w   #4,%d0
        moveq   #0x3C,%d1
        and.w   %d0,%d1
        move.l  (%a2,%d1.w),%d6
        move.l  %d6,%d7
        eor.l   %d4,%d6
        eor.l   %d5,%d7
        rol.w   #4,%d0
        moveq   #0x3C,%d1
        and.w   %d0,%d1
        move.l  (%a2,%d1.w),%d1
        eor.l   %d1,%d7
        lea     expand,%a2
        .rept 8
        moveq   #0,%d0
        move.b  (%a0)+,%d0
        add.w   %d0,%d0
        add.w   %d0,%d0
        move.l  (%a2,%d0.w),%d1
        moveq   #0,%d0
        move.b  (%a0)+,%d0
        add.w   %d0,%d0
        add.w   %d0,%d0
        move.l  (%a2,%d0.w),%d2
        move.l  %d2,%d3
        and.l   %d7,%d3
        eor.l   %d5,%d3
        and.l   %d1,%d3
        and.l   %d6,%d2
        eor.l   %d2,%d3
        eor.l   %d4,%d3
        move.l  %d3,(%a1)+
        .endr
        movem.l (%sp)+,%d4-%d7/%a2
        bra     next
/* 2 colours */
two:    movem.l %d4-%d5/%a2,-(%sp)
        move.l  dr_twoc,%a0
        moveq   #0,%d0
        move.b  (%a0,%d1.l),%d0
        lsl.l   #3,%d1
        move.l  dr_two,%a0
        add.l   %d1,%a0
        lea     rep,%a2
        ror.w   #2,%d0
        moveq   #0x3C,%d1
        and.w   %d0,%d1
        move.l  (%a2,%d1.w),%d4
        rol.w   #4,%d0
        moveq   #0x3C,%d1
        and.w   %d0,%d1
        move.l  (%a2,%d1.w),%d5
        eor.l   %d4,%d5
        lea     expand,%a2
        .rept 8
        moveq   #0,%d0
        move.b  (%a0)+,%d0
        add.w   %d0,%d0
        add.w   %d0,%d0
        move.l  (%a2,%d0.w),%d1
        and.l   %d5,%d1
        eor.l   %d4,%d1
        move.l  %d1,(%a1)+
        .endr
        movem.l (%sp)+,%d4-%d5/%a2
        bra     next
done:   moveq   #0,%d0
        bra.s   out
stop:   moveq   #0,%d0                          /* this cell is still to do */
        move.w  %d7,%d0
        addq.w  #1,%d0
out:    move.w  #-1,(%a2)
        move.w  %d5,dr_mask
        movem.l (%sp)+,%d2-%d7/%a2-%a6
        rts

/* const u8 *parse_cells(const u8 *s, u16 *want, u16 *cnt, const u16 *tab)
 * Applies one picture's changes to the map. 1-127: skip cells; 128+pal*4+type: the next new tile of that type; 144+pal, 2 bytes: any known
 * tile; 192+pal*16+high bits, 1 byte: a known tile below 4096; 0: end. tab gives the palette and high bits for each code from 128 up */
        .globl  parse_cells
parse_cells:
        movem.l %d2-%d6/%a2-%a3,-(%sp)
        movem.l 32(%sp),%a0-%a3
        movem.w (%a2),%d4-%d6
        moveq   #0,%d0
1:      move.b  (%a0)+,%d0
        bmi.s   3f
        beq.s   9f
        add.w   %d0,%d0
        add.w   %d0,%a1
        moveq   #0,%d0
        bra.s   1b
3:      move.w  %d0,%d2
        add.b   %d2,%d2                         /* 2 * (code - 128) */
        bmi.s   5f                              /* 192 and up */
        move.w  (%a3,%d2.w),%d1
        btst    #4,%d0
        bne.s   6f
        lsr.w   #1,%d0
        bcs.s   7f
        lsr.w   #1,%d0
        bcs.s   8f
        or.w    %d4,%d1                         /* new, 2 colours */
        addq.w  #1,%d4
        move.w  %d1,(%a1)+
        moveq   #0,%d0
        bra.s   1b
7:      or.w    %d5,%d1                         /* new, 4 colours */
        addq.w  #1,%d5
        move.w  %d1,(%a1)+
        moveq   #0,%d0
        bra.s   1b
8:      or.w    %d6,%d1                         /* new, 16 colours */
        addq.w  #1,%d6
        move.w  %d1,(%a1)+
        moveq   #0,%d0
        bra.s   1b
5:      move.w  (%a3,%d2.w),%d1
        move.b  (%a0)+,%d1
        move.w  %d1,(%a1)+
        bra.s   1b
6:      move.b  (%a0)+,%d2
        lsl.w   #8,%d2
        move.b  (%a0)+,%d2
        or.w    %d2,%d1
        move.w  %d1,(%a1)+
        bra.s   1b
9:      movem.w %d4-%d6,(%a2)
        move.l  %a0,%d0
        movem.l (%sp)+,%d2-%d6/%a2-%a3
        rts
