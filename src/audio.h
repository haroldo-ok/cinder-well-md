#ifndef AUDIO_H
#define AUDIO_H
typedef struct { const u8 *data; u16 len; u8 half, pri; } sfx_t;      /* half: 6650 Hz instead of 13300 */
extern const sfx_t sfx_tab[]; extern const u8 *const mus_tab[];
#endif
