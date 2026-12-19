#!/usr/bin/env bash
# Run only against the synthetic ESP32 test image created by build.sh.
set -euo pipefail
cd "$1/simulation"
grep -q 'ORB_EMULATOR:.*=1' CMakeCache.txt
esptool --chip esp32 merge-bin -o stick-sim.bin --pad-to-size 8MB @flash_args
python3 -c "open('eco3.bin','wb').write(((1<<111)|(1<<180)).to_bytes(124,'little'))"
rc=0
timeout 52 qemu-system-xtensa -machine esp32 -m 2M -nic none -nographic -no-reboot \
    -drive file=eco3.bin,if=none,format=raw,id=efuse,snapshot=on \
    -global driver=nvram.esp32.efuse,property=drive,value=efuse \
    -drive file=stick-sim.bin,if=mtd,format=raw,snapshot=on </dev/null >demo.log 2>&1 || rc=$?
if [[ "$rc" != 0 && "$rc" != 124 ]]; then exit "$rc"; fi
grep ORB_STICK_PASS demo.log
grep 'n=200 .*pulse=8' demo.log
! grep -Eq 'assert failed|abort\(\)|Guru Meditation' demo.log
