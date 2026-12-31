#!/usr/bin/env bash
# boots out/rom.bin in Genesis Plus GX without a screen. GPGX_CORE=path/to/genesis_plus_gx_libretro.so skips building the core
set -e; cd "$(dirname "$0")/.."
if [ -z "$GPGX_CORE" ]; then
  export GPGX_CORE=$PWD/tests/.core/genesis_plus_gx_libretro.so
  if [ ! -f "$GPGX_CORE" ]; then mkdir -p tests/.core; git clone --depth 1 https://github.com/ekeeke/Genesis-Plus-GX.git tests/.core/src; make -C tests/.core/src -f Makefile.libretro platform=unix -j"$(nproc)"; cp tests/.core/src/genesis_plus_gx_libretro.so tests/.core/; fi
fi
python3 tests/rom_sanity.py out/rom.bin
python3 tests/scripts.py
[ ! -f build/vid/murk.rgb ] || python3 tests/pictures.py      # needs `python3 tools/encode.py --view`
python3 tests/soak.py 60000 1; python3 tests/soak.py 40000 2 pal
echo "ALL TESTS PASSED"
