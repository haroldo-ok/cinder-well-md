# Cinderwell (Mega Drive / Genesis)

A prerendered roguelite choose-your-own-adventure. This is the Mega Drive version of
[cinder-well-sms](https://github.com/haroldo-ok/cinder-well-sms): the same rules, rooms, text and odds, with new pictures, music and sound.
4 MB cartridge (no mapper), battery RAM, 60 and 50 Hz.

## Controls
D-pad: menus and doors. A or C: confirm. B: back, and in plain text also confirm. Hold B to hurry animations you have already seen.
START: status, relics, options, save and quit.

## What is new
- **Pictures**: all 1,665 frames rendered again at 320x144 (was 256x112) with relief on the stone, moss, cracks and reflections on metal;
  45 colours per scene out of 512 (was 16 out of 64). Dust, drips, embers and snow drift in front at 60 Hz. Big damage numbers, screen shake, seven-step fades,
  a new logo and a stone panel around the text. "Flashes: soft" in the options turns off flashes, shake and motes.
- **Music**: SGDK's XGM2 driver. The original tunes are the A sections; they now have FM instruments, chords, echoes, sampled drums, and most have a new B section.
- **Sound**: all 38 effects are new samples (13.3 or 6.65 kHz) on PCM channels 2 and 3, each creature with its own voice. Drums use channel 1.

## Build
You need [SGDK](https://github.com/Stephane-D/SGDK) 2.x, and Python 3 with numpy (scipy and Pillow for the art and sound tools).

    make GDK=/path/to/sgdk        out/rom.bin
    make bot                      92,000 runs of the rules on the PC (same results as the original's bot)
    make play                     the rules in a terminal
    make test                     scripted playtests, a picture-by-picture check and random play in Genesis Plus GX

The packed footage is in `build/video.bin`, so a normal build renders nothing. `make footage` renders everything (about 40 minutes on two cores) and packs it again.
If you change the pictures or sounds a lot, the ROM must stay within 4 MB: `VIDEO_KB=3300 make encode` picks the quality that fits.

## Layout
- `game/` enemies, rooms, levels, heroes, relics, numbers, story: plain text, turned into C by `tools/content.py`. See MODDING.md
- `src/main.c` state, combat, saves, the run loop; `src/rooms.c`, `src/meta.c` as in the original
- `src/engine.h` text, HUD, menus, sound; `src/sprites.h` companions, numbers, motes
- `src/video.c`, `src/unpack.s` the animation player
- `tools/render.c` the 3D renderer, `tools/vq.cpp` + `encode.py` palettes, codebooks and streams, `music.py` + `audio.py` soundtrack and effects, `ui.py`, `logo.py`

## How the player works
Each scene has three palettes and a codebook of up to 8,191 tiles (2, 4 or 16 colours each). A picture is a 40x18 map of tile numbers and a clip is a chain of changes to it.
Two whole pages of tiles sit in VRAM. Whatever differs from the wanted picture is unpacked by an assembly loop until the beam nears the end of the frame, sent in the next blank,
and the pages swap with one register write. Battery RAM covers the upper half of the cartridge while it is mapped, so all sound data and code are kept in the first 2 MB.

## Credits
Original game: see LICENSE (MIT). Logo typeface: Cinzel Decorative, SIL Open Font License (`art_src/`).
