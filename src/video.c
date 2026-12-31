/* Prerendered-animation player.
 *
 * A picture is a map of 40x18 numbers, each naming a tile in the scene's codebook. A clip is a chain of changes to that map.
 * There are two whole pages of tiles in VRAM. Cell c of page p always owns tile p*720+c, so "what is in VRAM" is just two more maps:
 * whatever differs from the wanted picture on the hidden page is unpacked and sent, a bit per frame, then the pages swap with one
 * register write at the start of the vertical blank. Nothing ever tears, any picture can follow any other, and a clip can be
 * abandoned half way. */
#include "video.h"

extern const u8 video_bin[];
volatile u8 v_clock;
u8 v_fast, v_state, v_event, v_stop; u16 v_dbg_flips;

enum { ST_DONE, ST_NEXT, ST_DRAW, ST_MAP, ST_WAIT, ST_FLIP };
enum { K_LOOP, K_BACK, K_END, K_ENTRY };

static u16 want[PIC_N], vram[2][PIC_N];                 /* palette << 13 | tile */
u32 dr_buf[PIC_N * 8]; u16 dr_in[PIC_N];     /* the newest unpacked tile of every cell: the other page takes it from here a picture later */
static u16 pmap[PIC_H][64];
static volatile u8 v_flip, page;     /* page: the one on screen */
static u8 cur, map_dirty; static u16 cell;
static u8 hold, curhold, timer, ev, left, home, going; static u8 frame_no;
static const clip_t *clip;
/* the scene */
static const u8 *base, *raw, *four, *two, *twoc, *table, *streams; static u16 n2, n4; static u16 cnt[3];
static const u8 *sp; static u16 codes[128];
extern const u8 *parse_cells(const u8 *s, u16 *want, u16 *cnt, const u16 *tab);
u32 expand[256], rep[16]; const u8 *dr_raw, *dr_four, *dr_two, *dr_twoc; u16 dr_n2, dr_n24, dr_mask;      /* for unpack.s */
extern u16 draw_cells(u16 *want, u16 *vram, u32 left, u16 *list, u32 room, u32 until);

static inline u16 be16(const u8 *p) { return *(const u16 *)p; }
void v_init(void) {
	u16 i, k; u32 m;
	for (i = 0; i < 256; ++i) { m = 0; for (k = 0; k < 8; ++k) { m <<= 4; if (i & (0x80 >> k)) m |= 15; } expand[i] = m; }
	for (i = 0; i < 128; ++i) codes[i] = i >= 64 ? ((i & 0x30) << 9) | ((i & 15) << 8) : i >= 16 ? (i & 3) << 13 : (i & 12) << 11;
	for (i = 0; i < 16; ++i) rep[i] = i * 0x11111111u;
	memsetU16(want, 0xFFFF, PIC_N); memsetU16(vram[0], 0xFFFF, PIC_N * 2); memsetU16(dr_in, 0xFFFF, PIC_N);
}
static void open_set(u8 set) {
	const u8 *p; u16 n16;
	cur = set; base = p = video_bin + set_off[set];
	n2 = be16(p); n4 = be16(p + 2); n16 = be16(p + 4);
	raw = p + 104; four = raw + ((u32)n16 << 5); two = four + (u32)n4 * 18; twoc = two + ((u32)n2 << 3);
	table = twoc + n2; if ((u32)table & 1) ++table;
	streams = table + be16(p + 6) * 12;
	dr_n2 = n2; dr_n24 = n2 + n4; dr_raw = raw - ((u32)dr_n24 << 5); dr_four = four - (u32)n2 * 18; dr_two = two; dr_twoc = twoc;
}
const u16 *v_palette(u8 set) { return (const u16 *)(video_bin + set_off[set] + 8); }

static u16 open_stream(u8 k) {                          /* returns how many pictures it holds */
	const u8 *t = table + k * 6u; const u8 *s = streams + *(const u32 *)t;
	cnt[0] = be16(s); cnt[1] = be16(s + 2) + n2; cnt[2] = be16(s + 4) + n2 + n4; sp = s + 6;
	return be16(t + 4);
}
/* apply one picture's changes to the map */
static void parse(void) { sp = parse_cells(sp, want, cnt, codes); cell = 0; }
/* Tiles go to VRAM through a transfer list of our own: SGDK's queue takes 1200 cycles per entry to fill, this about 200.
 * It has the same layout, so SGDK's own flushQueue() can send it */
extern void flushQueue(u16 n); extern DMAOpInfo *dmaQueues;
static DMAOpInfo ops[190]; static volatile u16 n_ops; static u16 built, sent;
/* start of the vertical blank: tiles first, then the page swap that may need them. The main program touches the VDP only in
 * SYS_doVBlankProcess, which waits for this interrupt */
void v_vint(void) {
	u16 n = n_ops;
	++v_clock;
	if (n) { DMAOpInfo *q = dmaQueues; n_ops = 0; dmaQueues = ops; flushQueue(n); dmaQueues = q; }
	if (v_flip) { *((vu16 *)VDP_CTRL_PORT) = 0x8400 | ((page ? A_PAGE0 : A_PAGE1) >> 13); page ^= 1; v_flip = 0; ++v_dbg_flips; }
}
static inline void op(DMAOpInfo *o, u16 src, u16 to, u16 len) {         /* src: RAM address / 2, len in words */
	o->regLenL = 0x9300 | (len & 0xFF); o->regLenH = 0x9400 | (len >> 8);
	((u16 *)&o->regAddrMStep)[0] = 0x9600 | (src >> 8); ((u16 *)&o->regAddrMStep)[1] = 0x8F02;
	((u16 *)&o->regAddrHAddrL)[0] = 0x977F; ((u16 *)&o->regAddrHAddrL)[1] = 0x9500 | (src & 0xFF);
	((u16 *)&o->regCtrlWrite)[0] = 0x4000 | (to & 0x3FFF); ((u16 *)&o->regCtrlWrite)[1] = 0x80 | (to >> 14);
}
/* bring the hidden page closer to the wanted picture until the beam reaches line `until` or `room` tiles are on their way; 1 = done */
static bool draw(u8 until, u8 room) {
	static u16 list[384]; u8 hid = page ^ 1; u16 left, n = 0, a, len; const u16 vbase = hid ? PIC_N * 32 : 0, lo = (u16)((u32)dr_buf >> 1); const u16 *l = list + 1; DMAOpInfo *o = ops;
	list[0] = 0xFFFF; sent = 0;
	left = draw_cells(want + cell, vram[hid] + cell, PIC_N - cell, list + 1, room, until);
	if (dr_mask & 0xE000) map_dirty |= 1 << hid;
	for (; (a = *l++) != 0xFFFF; ++o, ++n) { len = *l++ - a; sent += len; op(o, lo + (a << 4), vbase + (a << 5), len << 4); }
	built = n; cell = PIC_N - left; return !left;
}
/* which palette every cell of the hidden page uses. Goes on the same list as the tiles */
static void add_map(void) {
	u8 hid = page ^ 1; u16 x, y, t = hid ? PIC_N : 0; const u16 *w = want; u16 *m;
	map_dirty &= ~(1 << hid);
	for (y = 0; y < PIC_H; ++y) { m = pmap[y]; for (x = PIC_W / 4; x; --x) { *m++ = (*w++ & 0x6000) | t++; *m++ = (*w++ & 0x6000) | t++; *m++ = (*w++ & 0x6000) | t++; *m++ = (*w++ & 0x6000) | t++; } }
	op(&ops[built++], (u16)((u32)pmap >> 1), hid ? A_PAGE1 : A_PAGE0, PIC_H * 64 - 24); sent += 72;
}
static inline void publish(void) { n_ops = built; }     /* only now may the interrupt send it: tiles, map and swap always go out in that order */
static void show_now(void) {                            /* finish the wanted picture without waiting for its turn */
	while (v_flip) ;
	while (!draw(200, 188)) { publish(); while (n_ops) ; }
	add_map(); publish(); while (n_ops) ;
	v_flip = 1; while (v_flip) ;
}
void v_load(u8 set, u8 hub) {
	u16 i; while (v_flip) ;
	open_set(set); open_stream(set_hub[set][hub] << 1);
	for (i = 0; i < PIC_N; ++i) want[i] = 0; memsetU16(vram[0], 0xFFFF, PIC_N * 2); memsetU16(dr_in, 0xFFFF, PIC_N); map_dirty = 3;
	parse(); show_now();
	v_state = ST_DONE; v_event = 0; timer = 0; curhold = 0; going = 0; clip = NULL;
}
void v_goto(u8 hub) {
	open_stream(set_hub[cur][hub] << 1); parse(); home = hub;
	hold = 1; ev = 0; left = 0; going = 1; clip = NULL; v_stop = 0; v_state = ST_DRAW;
}
void v_start(u16 n) {
	clip = &clips[n]; v_stop = 0; going = 0; frame_no = 0; left = clip->n;
	if (clip->own) {                                    /* its first picture is on screen already */
		--left; hold = clip->hold; ev = clip->ev ? clip->ev[0] : 0; cell = 0; frame_no = 1;
		open_stream((clip->idx << 1) | 1); v_state = ST_DRAW;
	} else { open_stream((clip->idx << 1) | 1); v_state = ST_NEXT; }
}
static bool next(void) {                                /* 0 = the clip is over */
	if (!clip) return FALSE;
	if (left) { parse(); --left; hold = clip->hold; ev = clip->ev ? clip->ev[frame_no] : 0; ++frame_no; return TRUE; }
	if (clip->kind == K_LOOP) {
		open_stream(clip->idx << 1); parse(); hold = clip->hold; ev = clip->ev ? clip->ev[0] : 0; frame_no = 1; left = clip->n - 1;
		open_stream((clip->idx << 1) | 1); return TRUE;
	}
	if (clip->kind == K_END) return FALSE;
	open_stream(set_hub[cur][0] << 1); parse(); hold = 1; ev = 0; clip = NULL; return TRUE;      /* back to rest */
}
void v_tick(void) {
	static u8 five; bool x;
	if (timer < 250) { ++timer; if (IS_PAL_SYSTEM && ++five >= 5) { five = 0; ++timer; } }
	if (v_stop && v_state != ST_DONE && v_state != ST_FLIP && !going) { v_state = ST_DONE; return; }
	switch (v_state) {
	case ST_DONE: return;
	case ST_FLIP:
		if (v_flip) return;
		if (ev) v_event = ev;
		if (v_stop && !going) { v_state = ST_DONE; return; }
		v_state = ST_NEXT; /* fall through */
	case ST_NEXT:
		if (!next()) { if (timer < (v_fast ? 2 : curhold) && !going) return; v_state = ST_DONE; return; }
		v_state = ST_DRAW; /* fall through */
	case ST_DRAW:
		x = draw(190, 185); if (x && (map_dirty & (1 << (page ^ 1)))) add_map();
		publish(); if (!x) return;
		v_state = ST_WAIT;
		if (sent * 32 + DMA_getQueueTransferSize() > 5200) return;          /* let it land first; a little can go in the same blank as the swap */
		/* fall through */
	case ST_WAIT:
		if (timer >= (v_fast && curhold > 2 ? 2 : curhold)) { timer = 0; curhold = hold; v_flip = 1; v_state = ST_FLIP; }
	}
}
