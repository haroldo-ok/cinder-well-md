#ifndef VIDEO_H
#define VIDEO_H
#include <genesis.h>
#include "video_data.h"
#define NONE 0xFFFFu
/* VRAM, in tiles unless it says address */
#define PIC_W 40
#define PIC_H 18
#define PIC_N 720
#define T_FONT 1440                    /* 96 letters, icons and bars */
#define T_ALLY_A 1648                  /* the companion, two copies of 16 so a new pose never tears */
#define T_ALLY_B 1776
#define T_PANEL2 1904
#define T_PANEL 1972
#define T_BIG 2016                     /* up to 5 big digits */
#define T_MOTE 2036
#define A_PAGE0 0xC000
#define A_PAGE1 0xE000
#define A_WINDOW 0xD000
#define A_HSCROLL 0xF000
#define A_SPRITES 0xF400
extern volatile u8 v_clock;
extern u8 v_fast;                      /* hurry: footage you have seen, with B held */
extern u8 v_state, v_event, v_stop;
extern u16 v_dbg_flips;
#define V_DONE 0
void v_init(void);
void v_vint(void);
void v_load(u8 set, u8 hub);           /* cut to a scene at once (the palette must be black) */
void v_goto(u8 hub);                   /* next picture: this resting picture of the same scene */
void v_start(u16 clip);
void v_tick(void);                     /* once per frame: unpacks the next picture bit by bit, shows it when due */
const u16 *v_palette(u8 set);          /* 3 x 16 colours */
#endif
