#!/usr/bin/env bash
# Host and Xtensa checks. No serial port or hardware target.
set -euo pipefail
cd "$(dirname "$0")"
exe=$(mktemp)
trap 'rm -f "$exe"' EXIT
for d in sim/reference avatar; do
    gcc -O3 -DFIRST_SEED=18341 -I"$d" -Iavatar bench.c -lm -o "$exe"
    echo "$d"
    "$exe"
done
cd sim
: "${MUSE_HEADERS:?Absolute path to esp32/components/muse is required}"
idf.py -B opi -DIDF_TARGET=esp32s3 -DSDKCONFIG="$PWD/opi/sdkconfig" \
    -DSDKCONFIG_DEFAULTS="$PWD/octal.defaults" -DMUSE_HEADERS="$MUSE_HEADERS" build
(cd opi && esptool --chip esp32s3 merge-bin -o image.bin --pad-to-size 4MB @flash_args)
rc=0
timeout 20 qemu-system-xtensa -machine esp32s3 -m 8M -nic none -nographic -no-reboot \
    -global driver=ssi_psram,property=is_octal,value=true \
    -drive file=opi/image.bin,if=mtd,format=raw,snapshot=on </dev/null >opi/simulation.log 2>&1 || rc=$?
if [ "$rc" != 0 ] && [ "$rc" != 124 ]; then cat opi/simulation.log; exit "$rc"; fi
for check in OCTAL GRAPHICS UI SIM; do grep "ORB_${check}_PASS" opi/simulation.log; done
! grep -Eq 'panic|assert failed|Guru Meditation' opi/simulation.log
