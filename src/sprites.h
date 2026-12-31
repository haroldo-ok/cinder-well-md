/* everything that is a hardware sprite. All of them use the panel's palette */
/* ally_tiles: 16 pictures of 4x4 tiles: 8 wisp, 4 Tam standing, 4 Tam swinging */
/* ui_big: 0-9, +, - and BLOCK as 2x2 tiles */
#define MOTES 20
static struct { s16 x, y, vx, vy; u8 t, life; } mote[MOTES]; static u8 air;
enum { AIR_NONE, AIR_DUST, AIR_DRIP, AIR_EMBER, AIR_SNOW };
static u16 rr = 0x1234;                /* a die of its own: the air must not touch the luck of a run */
static u8 rq(u8 n) { rr ^= rr << 7; rr ^= rr >> 9; rr ^= rr << 8; return (u8)(((rr >> 4) & 255) * n >> 8); }
void hide_sprites(void) { VDP_setSpriteFull(0, 0, -64, 0, 0, 0); VDP_updateSprites(1, DMA_QUEUE); }
static void new_mote(u8 i, bool anywhere) {
	mote[i].x = rq(160) * 32; mote[i].y = (anywhere ? rq(140) : air == AIR_EMBER ? 142 : air == AIR_DUST ? rq(130) : 0) * 16; mote[i].life = 90 + rq(120);
	switch (air) {
	case AIR_DUST: mote[i].vx = (s16)rq(9) - 4; mote[i].vy = (s16)rq(5) - 2; mote[i].t = rq(2); break;
	case AIR_DRIP: mote[i].vx = 0; mote[i].vy = 40 + rq(30); mote[i].t = 2 + rq(2); break;
	case AIR_EMBER: mote[i].vx = (s16)rq(13) - 6; mote[i].vy = -6 - rq(14); mote[i].t = 4 + rq(4); break;
	default: mote[i].vx = -4 - rq(10); mote[i].vy = 6 + rq(10); mote[i].t = 8 + rq(4);
	}
}
static void new_air(void) {            /* what hangs in the air of the scene that has just been cut to */
	u8 i, s = cur_set, a;
	if (s == SET_TITLE || s == SET_RIM || s == SET_CAMP || (s >= SET_HERO0 && s <= SET_HERO2) || s == SET_VICTORY || s == SET_WYRM || s == SET_CSKULL) a = AIR_EMBER;
	else if (s == SET_WINTER || s == SET_LOST || s == SET_RESCUE || s == SET_JUN3 || s == SET_WALK3 || s == SET_DEATH) a = AIR_SNOW;
	else if (s == SET_DAWN || s == SET_KROOM || s >= SET_RELIC0 || s == SET_VAULT) a = AIR_DUST;
	else a = zone == 1 ? AIR_DRIP : zone == 2 ? AIR_EMBER : zone == 3 ? AIR_SNOW : AIR_DUST;
	air = a; for (i = 0; i < MOTES; ++i) new_mote(i, TRUE);
}
static void float_num(u8 who, s16 v) {
	char b[6]; u8 i, n = 0; u8 k;
	if (v) {
		flt_s[n++] = v < 0 ? 10 : 11; if (v < 0) v = -v;
		num(b, v); for (i = 0; b[i]; ++i) flt_s[n++] = b[i] - '0';
	} else for (; n < 5; ++n) flt_s[n] = 12 + n;
	for (k = 0; k < n; ++k) DMA_queueDma(DMA_VRAM, (void *)(ui_big + (u16)flt_s[k] * 32), (T_BIG + k * 4) << 5, 64, 2);
	flt_n = n; flt_x = 160 - n * 6; flt_y = who ? 112 : 50; flt_t = 52;
}
static u8 ally_seen(void) {            /* beside you in fights, at doors and in corridors */
	if (!ally || !run_on || bright < 7 || (v_state == V_DONE && !looping && game_state != 4)) return 0;
	return cur_set <= SET_WINTER ? game_state == 4 : cur_set >= SET_JUN0 && cur_set <= SET_WALK3;
}
static void sprites(void) {
	u16 n = 0; u8 i; s16 y;
	if (flt_t) {
		--flt_t; y = flt_y - 14 + (flt_t > 38 ? flt_t - 38 : 0) + (flt_t > 46 ? 52 - flt_t : 0);
		for (i = 0; i < flt_n; ++i) { VDP_setSpriteFull(n, flt_x + i * 13, y, SPRITE_SIZE(2, 2), ATTR(3, T_BIG + i * 4), n + 1); ++n; }
	}
	if (ally_seen()) {
		if (++a_tick >= 7) {
			u16 f; a_tick = 0; a_fr = (a_fr + 1) & 7; a_page ^= 1;
			f = ally == ALLY_WISP ? a_fr : a_pose ? 12 + a_pose - 1 : 8 + (a_fr & 3);
			DMA_queueDma(DMA_VRAM, (void *)(ally_tiles + (f << 7)), (a_page ? T_ALLY_B : T_ALLY_A) << 5, 256, 2);
		}
		VDP_setSpriteFull(n, 26 + ally_dx, (ally == ALLY_WISP ? 74 + (a_fr > 4 ? 8 - a_fr : a_fr) : 110) + ally_dy, SPRITE_SIZE(4, 4), ATTR(3, a_page ? T_ALLY_B : T_ALLY_A), n + 1); ++n;
	}
	if (bright > 3 && !(sv.opt & OPT_CALM)) for (i = 0; i < MOTES; ++i) {
		s16 x = mote[i].x += mote[i].vx; y = mote[i].y += mote[i].vy; x >>= 4; y >>= 4;
		if (air == AIR_EMBER && !(rq(16))) mote[i].vx = -mote[i].vx;
		if (!--mote[i].life || y < 0 || y > 140 || x < 0 || x > 316) { new_mote(i, FALSE); continue; }
		if (mote[i].life < 24 && (mote[i].life & 2)) continue;       /* flickers out */
		VDP_setSpriteFull(n, x, y, SPRITE_SIZE(1, 1), ATTR(3, T_MOTE + mote[i].t), n + 1); ++n;
	}
	if (!n) { hide_sprites(); return; }
	vdpSpriteCache[n - 1].link = 0; VDP_updateSprites(n, DMA_QUEUE);
}
