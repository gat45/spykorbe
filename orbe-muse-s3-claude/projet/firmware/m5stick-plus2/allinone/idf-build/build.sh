#!/bin/bash
# Build the probe in RAM (/dev/shm): almost nothing written to the WSL disk.
set -e
SRC=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/allinone
W=$(mktemp -d /dev/shm/ncprobe.XXXXXX); echo "work: $W"
cp -r $SRC/idf-build/. $W/; rm -f $W/build.sh
mkdir -p $W/components/nimble_compat
cp -r $SRC/nimble_compat/include $SRC/nimble_compat/*.c $W/components/nimble_compat/
cat > $W/components/nimble_compat/CMakeLists.txt <<'X'
idf_component_register(SRCS "nimble_compat.c" "bt_core.c" INCLUDE_DIRS "include" REQUIRES bt esp_timer)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Wno-unused-parameter -Wno-missing-field-initializers -Werror)
X
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
cd $W
export IDF_COMPONENT_MANAGER=0 CCACHE_DISABLE=1
idf.py -B /dev/shm/$(basename $W)-build set-target esp32 >/dev/null 2>&1 || true
idf.py -B /dev/shm/$(basename $W)-build build 2>&1 | grep -E "error|warning:|Project build complete|bytes|FAILED" | head -60
idf.py -B /dev/shm/$(basename $W)-build size 2>&1 | tail -25
