# CINDERWELL for the Sega Mega Drive / Genesis.  Needs SGDK 2.x (GDK=...), python3 with numpy, scipy, Pillow.
#   make            the ROM (out/rom.bin), from the footage packed in build/video.bin
#   make check      looks over game/ and explains any mistake      make bot     balance bot on the PC (92,000 runs)
#   make play       the rules in this terminal                     make test    scripted playtests of the ROM (see tests/)
#   make audio      re-synthesise music and effects                make ui      letters, panel, companions
#   make footage    render all pictures again (about 40 minutes) and pack them      make encode   pack only (VIDEO_KB=3300)
GDK ?= /opt/sgdk
override EXTRA_FLAGS += -fno-store-merging -Ibuild/content -Isim -Wno-unused-function -Wno-parentheses -Wno-implicit-fallthrough -Wno-sign-compare -Wno-misleading-indentation -Wno-type-limits
CONTENT := $(shell mkdir -p build/content; [ -f src/video_data.h ] && python3 tools/content.py 1>&2 || echo FAIL)
ifneq ($(filter FAIL,$(CONTENT)),)
$(error see the message above)
endif
include $(GDK)/makefile.gen
LIBGCC := $(GDK)/lib/libgcc.a -Wl,--build-id=none
.PHONY: room check bot play test audio ui footage encode render
room:
	@python3 tools/newroom.py $(NAME)
check:
	@python3 tools/content.py
HOSTCC = gcc -w -DHOST -Isim -Isrc -Ibuild/content
play: check
	@$(HOSTCC) -O1 sim/play.c -o build/play && ./build/play $(ROOM) $(SEED)
bot: check
	$(HOSTCC) -O2 -fsanitize=address,undefined sim/bot.c -o build/bot && ./build/bot
audio:
	python3 tools/audio.py
ui: render
	python3 tools/ui.py
render:
	gcc -O3 -march=native -ffast-math -w tools/render.c -o build/render -lm
	g++ -O3 -march=native -ffast-math -fopenmp -std=c++17 -w tools/vq.cpp -o build/vq
footage: render
	python3 tools/render_all.py
	python3 tools/encode.py
encode: render
	python3 tools/encode.py
test:
	bash tests/run.sh
