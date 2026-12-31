/* text, HUD, frame loop, animation control, sound and menus (console build only; the PC bot has its own in host.h).
 * Rooms and menus think in the original 32-letter rows 14 to 23; here row 14 is screen row 18 and letters start one column in. */
#include "ui_data.h"
#include "audio_data.h"
#include "audio.h"
u8 cur_set, cur_idle, looping, in_pause; u16 pressed; u8 hud_dirty, hud_on;
static u16 keys; static u8 hud_wipe, flt_t, flt_x, flt_y, flt_n, flash, bright, tint, shake; static char flt_s[6];
static u16 seen[NSETS]; static u8 seen_now; /* clips already watched may be hurried */
static u8 a_fr, a_tick, a_pose, a_page; s8 ally_dx, ally_dy;
static void impact(void);
#define ATTR(pal, tile) ((u16)(0x8000 | ((pal) << 13) | (tile)))

u8 rnd(u8 n) {                          /* inside a run the clock plays no part: a resumed run must unfold exactly as it did */
	rnd_s ^= rnd_s << 7; rnd_s ^= rnd_s >> 9; rnd_s ^= rnd_s << 8;
	return (u8)(((u16)(u8)(run_on ? rnd_s >> 3 : rnd_s ^ v_clock) * n) >> 8);
}
/* ------------------------------------------------------------------ sound: XGM2, music with drums on PCM 1, effects on PCM 2 and 3 */
static u8 mus, fx_ch, fx_pri[2];
void sfx(u8 n) {
	const sfx_t *f = &sfx_tab[n]; u8 c, o;
	if (!n || replay) return;
	c = fx_ch ^= 1; o = c ^ 1;          /* take turns, but a small sound does not cut a big one short */
	if (XGM2_isPlayingPCM(c ? SOUND_PCM_CH3_MSK : SOUND_PCM_CH2_MSK) && fx_pri[c] > f->pri) {
		if (!XGM2_isPlayingPCM(o ? SOUND_PCM_CH3_MSK : SOUND_PCM_CH2_MSK) || fx_pri[o] <= f->pri) fx_ch = c = o; else return;
	}
	fx_pri[c] = f->pri;
	XGM2_playPCMEx(f->data, f->len, c ? SOUND_PCM_CH3 : SOUND_PCM_CH2, 10, f->half, FALSE);
}
static void tune(u8 m, u8 once) {
	mus = m; if (sv.opt & OPT_MUTE) return;
	XGM2_setLoopNumber(once ? 0 : -1); XGM2_play(mus_tab[m]);
}
void music(u8 m) { if (m != mus) tune(m, 0); }
void jingle(u8 m) { tune(m, 1); }
void apply_mute(void) { if (sv.opt & OPT_MUTE) XGM2_stop(); else tune(mus, 0); }

/* ------------------------------------------------------------------ text */
#define ROWS 10
static u16 txt[ROWS][40]; static u16 txt_dirty; static u16 kept[ROWS][40];
#define BLANK ATTR(3, T_FONT)
static void glyphs(u8 x, u8 y, const char *s, u8 n) {   /* x, y in screen cells of the panel */
	u8 c; u16 *d = &txt[y][x];
	if (replay) return;
	while (n-- && x < 40) { c = *s; if (c) { c -= 32; ++s; } *d++ = BLANK + c; ++x; }
	txt_dirty |= 1 << y;
}
void put_at(u8 x, u8 y, const char *s, u8 n) { glyphs(x + 1, y - 14, s, n > 38 ? 38 : n); }
u8 fetch(char *d, const char *s, u8 max) { u8 n = 0; while (*s && n < max) { *d++ = *s++; ++n; } *d = 0; return n; }
static u8 slen(const char *s) { u8 n = 0; while (*s++) ++n; return n; }
void put(u8 x, u8 y, const char *s) { put_at(x, y, s, slen(s)); }
static char tb[64];
void put_t(u8 x, u8 y, const char *s) { put(x, y, s); }
void clear_rows(u8 y, u8 n) { while (n--) { glyphs(0, y - 14, "", 40); ++y; } }
char *num(char *d, u16 v) {
	u16 p = 1000; u8 st = 0, c;
	while (p) { c = '0'; while (v >= p) { v -= p; ++c; } if (c != '0' || st || p == 1) { *d++ = c; st = 1; } p = p == 1000 ? 100 : p == 100 ? 10 : p == 10 ? 1 : 0; }
	*d = 0; return d;
}
static void bar(u8 x, u8 y, u8 w, s16 v, s16 m) {
	char b[20]; u8 i; s16 q;
	if (v < 0) v = 0;
	q = v ? (v * (w << 2)) / m : 0; if (v && !q) q = 1;
	for (i = 0; i < w; ++i) { b[i] = (char)(123 + (q > 4 ? 4 : q)); q = q > 4 ? q - 4 : 0; }
	glyphs(x, y, b, w);
}
void hud(void) {
	char b[12], *e;
	hud_dirty = 0; if (replay) return;
	if (!hud_on) { hud_wipe = 1; clear_rows(14, 2); return; }
	if (hud_wipe) { hud_wipe = 0; clear_rows(14, 1); }
	glyphs(1, 0, "#", 1); bar(2, 0, 8, hp, maxhp);
	e = num(b, hp < 0 ? 0 : hp); *e++ = '/'; num(e, maxhp); glyphs(11, 0, b, 7);
	glyphs(19, 0, "&", 1); e = num(b, oil); *e++ = '/'; num(e, maxoil); glyphs(20, 0, b, 5);
	glyphs(26, 0, "$", 1); num(b, gold); glyphs(27, 0, b, 4);
	glyphs(31, 0, "*", 1); num(b, tonics); glyphs(32, 0, b, 2);
	b[0] = 'W'; b[1] = '1' + zone; b[2] = '-'; b[3] = room_no > LAST_ROOM ? '!' : '0' + room_no; b[4] = 0; glyphs(35, 0, b, 4);
	if (game_state == 4) { u8 k = fetch(tb, trait_name[trait], 9); fetch(tb + k, enemies[en].name, 20); glyphs(2, 1, tb, 24); bar(27, 1, 11, ehp, emax); }
	else clear_rows(15, 1);
}
/* the companion, floating numbers and the dust, embers and snow in the air: hardware sprites */
#include "sprites.h"

/* ------------------------------------------------------------------ frame */
/* elites are the same footage under different light. Colours are 0000bbb0ggg0rrr0 */
static u16 shade(u16 c, u8 l) {
	s16 r = (c >> 1) & 7, g = (c >> 5) & 7, b = (c >> 9) & 7, m;
	if (tint) {
		m = r > g ? r : g; if (b > m) m = b;
		switch (tint) {
		case TR_FROZEN: r >>= 1; g = (g + m) >> 1; b = m; break;
		case TR_ROTTEN: r = (r + 1) >> 1; g = m; b >>= 1; break;
		case TR_BURNING: g = (g + b) >> 1; b = m == 7 ? b >> 1 : b >> 2; r = m; break;
		case TR_GILDED: r = m; g = m - (m > 1) - (m > 4); b = m > 5 ? m - 4 : 0; break;
		case 6: r = r >> 2; g = g > 1 ? g - 1 : 0; b = m; break;       /* the long night */
		case TR_HOLLOW: r = g = b = (r + g + g + b + 1) >> 2; break;
		}
	}
	if (l < 7) { static const u8 lv[8][8] = { { 0 }, { 0, 0, 0, 0, 0, 1, 1, 1 }, { 0, 0, 0, 1, 1, 1, 2, 2 }, { 0, 0, 1, 1, 2, 2, 3, 3 }, { 0, 0, 1, 2, 2, 3, 3, 4 }, { 0, 1, 1, 2, 3, 4, 4, 5 }, { 0, 1, 2, 3, 3, 4, 5, 6 }, { 0, 1, 2, 3, 4, 5, 6, 7 } }; r = lv[l][r]; g = lv[l][g]; b = lv[l][b]; }
	else if (l > 7) { l -= 7; r += l; g += l; b += l; if (r > 7) r = 7; if (g > 7) g = 7; if (b > 7) b = 7; }
	return (r << 1) | (g << 5) | (b << 9);
}
static u16 cram[48];
static void light(u8 l) {               /* 0 black .. 7 full, more = overexposed */
	const u16 *p = v_palette(cur_set); u16 i;
	for (i = 0; i < 48; ++i) cram[i] = shade(p[i], l);
	cram[0] = 0; PAL_setColors(0, cram, 48, DMA_QUEUE);
}
void set_pal_level(u8 l) { static const u8 q[4] = { 0, 2, 5, 7 }; bright = q[l]; light(bright); }     /* 0 black .. 3 full */
static void impact(void) {
	if (imp_who == 2) return;
	if (!replay) float_num(imp_who, imp_val);
	if (imp_who == 0) { ehp -= imp_val; if (ehp < 0) ehp = 0; }
	else { hp -= imp_val; if (hp < 0) hp = 0; }
	if (imp_who && imp_val && !replay && !(sv.opt & OPT_CALM)) shake = 14;
	imp_who = 2; hud_dirty = 1; if (!(sv.opt & OPT_CALM) && !replay) flash = 6;
}
static const u8 made_of[11] = { SFX_HIT_SOFT, SFX_HIT_SHELL, SFX_HIT_METAL, SFX_HIT_GHOST, SFX_HIT_SOFT, SFX_HIT_STONE, SFX_HIT_WOOD, SFX_HIT_SHELL, SFX_HIT_SHELL, SFX_HIT_ICE, SFX_HIT_ICE };
static u8 voice(u8 n) {                 /* every enemy cries out, and rings, in its own way */
	if (cur_set > SET_WINTER) return n;
	return n == SFX_GROWL ? SFX_CRY_MURK + cur_set : n == SFX_HIT ? made_of[cur_set] : n;
}
static void vblank(void) {              /* send what changed, wait for the picture to end, read the pad */
	static const s8 sh[14] = { 0, 1, -1, 1, -2, 2, -2, 3, -3, 3, -4, 4, -5, 5 }; static s16 hs[PIC_H]; u16 k; u8 y;
	for (y = 0; y < ROWS; ++y) if (txt_dirty & (1 << y)) DMA_queueDma(DMA_VRAM, txt[y], A_WINDOW + ((18 + y) << 7), 40, 2);
	txt_dirty = 0;
	if (shake) { s16 v = sh[--shake]; for (y = 0; y < PIC_H; ++y) hs[y] = v; VDP_setHorizontalScrollTile(BG_B, 0, hs, PIC_H, DMA_QUEUE); }
	SYS_doVBlankProcess();
	k = JOY_readJoypad(JOY_1); pressed = k & ~keys; keys = k;
}
static void wait_frames(u8 n) { while (n--) vblank(); }
void frame_lite(void) {                 /* the clock keeps ticking, the animation holds still */
	vblank(); if (pressed & KEY_START) pressed |= KEY_B;
}
volatile u8 test_tune, test_fx;           /* the tests write a number here to hear one tune or effect */
void frame(void) {
	vblank();
	if (test_tune) { XGM2_setLoopNumber(-1); XGM2_play(mus_tab[test_tune]); test_tune = 0; }
	if (test_fx) { if (test_fx == 255) XGM2_stop(); else sfx(test_fx); test_fx = 0; }
	if ((pressed & KEY_START) && !in_pause && (run_on || game_state == 1)) {
		in_pause = 1; memcpy(kept, txt, sizeof(txt)); pause_menu(); memcpy(txt, kept, sizeof(txt)); txt_dirty = 0x3FF;
		while (keys) frame_lite(); pressed = 0; in_pause = 0;
	}
	if (v_event) { u8 e = v_event; v_event = 0; sfx(voice(e & 0x7F)); if (e & 0x80) impact(); }
	if (flash) { --flash; if (flash == 5) light(bright + 2); else if (flash == 2) light(bright + 1); else if (!flash) light(bright); }
	sprites();
	if (hud_dirty) hud();
	v_fast = seen_now && (keys & KEY_B);
	v_tick();                           /* last: it uses up what is left of the frame */
}
void wait(u8 n) { if (replay) return; while (n--) { frame(); if ((keys & KEY_B) && n > 2) n -= 2; } }
static void watch(u8 set, u8 clip) { seen_now = (seen[set] >> clip) & 1; seen[set] |= 1u << clip; }

/* ------------------------------------------------------------------ animation control */
static void fade_out(void) { flash = 0; while (bright) { light(--bright); frame(); } }
void fade_in(void) { if (replay) return; while (bright < 7) { light(++bright); wait(2); } }
static void finish(void) { while (v_state != V_DONE) frame(); }
void to_hub(u8 target) {         /* leave the idle loop at the very next frame, landing on the action pose */
	if (replay) return;
	if (!looping) { finish(); return; }
	v_goto(target); finish(); looping = 0;
}
void idle(void) { if (looping || held || replay) return; finish(); v_start(set_clip[cur_set][cur_set >= SET_JUN0 && cur_set <= SET_JUN3 ? CL_LEFT + cur_idle : CL_IDLE]); looping = 1; }
void scene(u8 set, u8 snap) {    /* cut to another set: snap 0 = resting pose, 1 = entrance */
	held = 0; if (replay) { cur_set = set; return; }
	fade_out();  if (looping) { v_stop = 1; } finish(); looping = 0;
	tint = set <= SET_WINTER ? (phase && set == SET_WINTER ? 6 : trait ? trait : look) : set == SET_STAIRS && zone == 3 ? TR_FROZEN : 0;
	cur_set = set; cur_idle = 0;
	set_pal_level(0); hide_sprites();
	if (set >= SET_JUN0 && set <= SET_JUN3) cur_idle = snap;
	v_load(set, snap); new_air();
}
void act(u8 clip) {
	u8 dim = (sv.opt & OPT_CALM) && cur_set <= SET_WINTER && clip != CL_CHARGE && clip != CL_DIE;
	if (replay) { impact(); held = clip == CL_DIE || clip == CL_FINISH || cur_set == SET_CHEST || cur_set == SET_BLADES || cur_set == SET_RESCUE; return; }
	watch(cur_set, clip); to_hub(0); if (dim) set_pal_level(2); v_start(set_clip[cur_set][clip]); finish(); if (dim) set_pal_level(3);
	held = clip == CL_DIE || clip == CL_FINISH || cur_set == SET_CHEST || cur_set == SET_BLADES || cur_set == SET_RESCUE; }
void show(u8 set) { scene(set, 0); idle(); fade_in(); }

void one_shot(u8 set, u8 snap) {
	scene(set, snap); if (replay) return;
	watch(set, CL_ACT); v_start(set_clip[set][CL_ACT]);
	fade_in(); finish();
}
/* the companion leaps at the enemy and back */
static void leap(void) {
	u8 i; if (replay) return;
	sfx(SFX_ALLY); for (i = 1; i < 11; ++i) { ally_dx = i * 10; ally_dy = ally == ALLY_WISP ? 0 - i : 0 - (i < 6 ? i << 2 : (11 - i) << 2) - i; a_pose = 1 + (i >> 2); a_tick = 7; wait(1); }
	a_pose = 4;
}
static void leap_back(void) { u8 i; if (replay) return; for (i = 9; i; --i) { ally_dx = i * 10; ally_dy = 0 - i; a_pose = 0; wait(1); } ally_dx = ally_dy = 0; }
static void retint(void) { if (replay) return; tint = 6; set_pal_level(3); }
static void tonic_scene(void) { one_shot(SET_TONIC, 0); }
static void enter_fight(u8 set) {
	scene(set, 1); game_state = 4; hud(); if (replay) return;
	watch(set, CL_APPEAR);
	v_start(set_clip[set][CL_APPEAR]); fade_in(); finish();
	idle();
}
static void back_to_fight(u8 set) { scene(set, 0); idle(); fade_in(); }

void loop_scene(u8 set) { scene(set, 0); if (replay) return; watch(set, CL_ACT); v_start(set_clip[set][CL_ACT]); looping = 1; fade_in(); }

/* ------------------------------------------------------------------ dialogue & menus */
#define TX 1
#define TW 36
static char sb[420];
void para(u8 y, const char *s, u8 rows) { /* wrapped text at once, no typing */
	static char pb[202]; u8 n = fetch(pb, s, 200), i = 0, k, st;
	while (rows-- && i < n) {
		st = i; for (k = i; k < n && pb[k] != '\n'; ++k) ;
		if (k - st > TW) { k = st + TW; while (pb[k] != ' ') --k; }
		put_at(1, y++, pb + st, k - st); i = k + 1;
	}
}
static void status(void) {              /* afflictions, on the row above the menu */
	char *e = tb;
	if (st_poison) { e += fetch(e, T("Poison "), 9); e = num(e, st_poison); *e++ = ' '; *e++ = ' '; }
	if (st_burn) { e += fetch(e, T("Burning "), 9); e = num(e, st_burn); *e++ = ' '; *e++ = ' '; }
	if (st_acid) e += fetch(e, T("Acid  "), 9);
	if (st_dark) e += fetch(e, T("Snuffed  "), 9);
	if (st_frost) e += fetch(e, T("Frozen"), 9);
	*e = 0; put_at(1, 19, tb, TW);
}
static const char *last_s;
void say(const char *s) {        /* word-wrapped typewriter; '%' number, '~' name; pages of 4 rows */
	u8 x = 0, y = 0, n, i, fast = sv.opt & OPT_INSTANT, an = 0; char *d = sb; const char *p, *w;
	last_s = s; if (replay) return; if (keys & KEY_B) fast = 1;
	p = s;
	for (;;) {                          /* put the numbers in */
		i = *p++;
		if (!i) break;
		if (i == '%') d = num(d, arg_n[an++]);
		else if (i == '~') d += fetch(d, arg_s, 30);
		else *d++ = i;
	}
	*d = 0; w = sb;
	clear_rows(16, 8);
	while (*w) {
		if (*w == '\n') { x = 0; ++y; ++w; continue; }
		if (*w == ' ') { ++x; ++w; continue; }
		n = 0; while (w[n] && w[n] != ' ' && w[n] != '\n') ++n;
		if (x + n > TW) { x = 0; ++y; }
		if (y > 3) {
			i = 0;
			do { frame(); ++i; put(36, 19, (i & 16) ? "<" : " "); } while (!(pressed & (KEY_A | KEY_B)));
			clear_rows(16, 4); y = 0; fast = sv.opt & OPT_INSTANT;
		}
		for (i = 0; i < n; ++i) {
			put_at(TX + x, 16 + y, w + i, 1); ++x;
			if (!fast && ((i & 1) || (sv.opt & OPT_SLOW))) { frame(); if (pressed & (KEY_A | KEY_B)) fast = 1; }
		}
		w += n;
	}
}
void ok(void) {
	u8 i = 0; if (replay) return;
	idle();
	do { frame(); ++i; put(18, 23, (i & 16) ? "<" : " "); } while (!(pressed & (KEY_A | KEY_B)));
	put(18, 23, " "); sfx(SFX_CURSOR);
}
void ok_still(void) {            /* like ok(), for clips that hold their last picture */
	u8 i = 0; if (replay) return;
	do { frame(); ++i; put(18, 23, (i & 16) ? "<" : " "); } while (!(pressed & (KEY_A | KEY_B)));
	put(18, 23, " "); sfx(SFX_CURSOR);
}
/* resuming: the choices made since the last save are played back unseen, then the picture and the question return */
static void replay_show(void) {
	const char *s = last_s; replay = 0; hud_wipe = 1; clear_rows(14, 10); hud();
	if (held || set_clip[cur_set][CL_IDLE] == NONE) loop_scene(SET_WALK0 + zone); else show(cur_set);
	if (s) say(s);
}
u8 menu(u8 n) {
	u8 sel = 0, top = 0, i, dirty = 1;
	if (rp_menu(&sel)) return sel;
	clear_rows(20, 4); in_menu = 1;
	idle();
	for (;;) {
		menu_sel = sel;
		if (dirty) {
			if (sel < top) top = sel; if (sel > top + 3) top = sel - 3;
			for (i = 0; i < 4 && i < n; ++i) { put_at(1, 20 + i, i + top == sel ? ">" : " ", 1); put_at(3, 20 + i, mitem[i + top], 34); }
			dirty = 0;
		}
		frame();
		if (pressed & BUTTON_UP) { sel = sel ? sel - 1 : n - 1; dirty = 1; }
		if (pressed & BUTTON_DOWN) { sel = sel + 1 == n ? 0 : sel + 1; dirty = 1; }
		if (dirty) sfx(SFX_CURSOR);
		if (pressed & (KEY_A | KEY_B)) { sfx(SFX_OK); in_menu = 0; clear_rows(20, 4); rp_log(sel); return sel; }
	}
}


/* ------------------------------------------------------------------ power on */
static void engine_init(void) {
	u16 x, y, i, m[64];
	VDP_setEnable(FALSE); DMA_initEx(48, 0, 1024);
	VDP_setScreenWidth320(); VDP_setPlaneSize(64, 32, FALSE);
	VDP_setBGAAddress(A_PAGE0); VDP_setBGBAddress(A_PAGE0); VDP_setWindowAddress(A_WINDOW); VDP_setHScrollTableAddress(A_HSCROLL); VDP_setSpriteListAddress(A_SPRITES);
	VDP_setScrollingMode(HSCROLL_TILE, VSCROLL_PLANE); VDP_setBackgroundColor(0);
	DMA_doVRamFill(0, 0, 0, 1); VDP_waitDMACompletion();            /* 0 = all 64 KB */
	VDP_setWindowFullScreen();
	for (i = 0; i < 48; ++i) cram[i] = 0;
	PAL_setColors(0, cram, 48, CPU); PAL_setColors(48, ui_pal, 16, CPU);
	VDP_loadTileData((const u32 *)ui_font, T_FONT, 96, CPU);
	VDP_loadTileData((const u32 *)ui_panel, T_PANEL, PANEL_N > 44 ? 44 : PANEL_N, CPU);
	if (PANEL_N > 44) VDP_loadTileData((const u32 *)ui_panel + 44 * 8, T_PANEL2, PANEL_N - 44, CPU);
	VDP_loadTileData((const u32 *)ui_motes, T_MOTE, 12, CPU);
	for (x = 0; x < 64; ++x) m[x] = BLANK;
	for (y = 0; y < 28; ++y) VDP_setTileMapData(A_WINDOW, m, y << 6, 64, 2, CPU);
	for (y = 0; y < ROWS; ++y) {        /* the stone panel under the text sits on both pages */
		for (x = 0; x < 64; ++x) { i = x < 40 ? ui_map[y * 40 + x] : 0; m[x] = 0x6000 | (i < 44 ? T_PANEL + i : T_PANEL2 + i - 44); }
		VDP_setTileMapData(A_PAGE0, m, (18 + y) << 6, 64, 2, CPU); VDP_setTileMapData(A_PAGE1, m, (18 + y) << 6, 64, 2, CPU);
	}
	for (y = 0; y < ROWS; ++y) for (x = 0; x < 40; ++x) txt[y][x] = BLANK;
	v_init(); SYS_setVIntCallback(v_vint);
	JOY_setSupport(PORT_1, JOY_SUPPORT_6BTN);
	XGM2_setFMVolume(80); XGM2_setPSGVolume(80);       /* leave the effects some room */
	hide_sprites(); VDP_setEnable(TRUE); SYS_doVBlankProcess();
}
