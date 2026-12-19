#!/usr/bin/env bash
# Build-only and emulation-only workflow. No device I/O.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
rev=5e011153dca517d7f75ac530ab868f083f38880d
idf.py --version | grep -F 'v6.0.3'
qemu-system-xtensa --version | grep -F '20261109'
dest=$(mktemp -d "$HOME/spy-qemu-XXXXXXXX")
echo "Simulation $dest"
curl -fsSL "https://codeload.github.com/facebookincubator/muse-gadget-sdk/tar.gz/$rev" |
    tar xz -C "$dest" --strip-components=1
cd "$dest/esp32"
python3 "$here/integrate.py" "$PWD"
if [[ ${1:-panel} == panel ]]; then
    python3 "$here/sim/virtualize.py" "$PWD"
fi
tools/muse/board.sh build s3-206
cd build-muse-waveshare-s3-206
esptool --chip esp32s3 merge-bin -o virtual-only.bin --pad-to-size 16MB @flash_args --flash-size 16MB
rc=0
timeout 20 qemu-system-xtensa -machine esp32s3 -m 8M -nic none -nographic -no-reboot \
    -global driver=ssi_psram,property=is_octal,value=true \
    -drive file=virtual-only.bin,if=mtd,format=raw,snapshot=on </dev/null >qemu.log 2>&1 || rc=$?
grep -aE 'Found 8MB|Calling app_main|orb_panel|orb_scene|UI up|abort|assert|panic|failed' qemu.log | tail -25
if [[ $rc != 0 && $rc != 124 ]]; then exit "$rc"; fi
grep -aq 'Found 8MB PSRAM' qemu.log
grep -aq 'Calling app_main' qemu.log
if [[ ${1:-panel} == panel ]]; then
    grep -aq 'orb_panel: chunks=' qemu.log
    grep -aq 'orb_scene: .*neurons=[12]00' qemu.log
    ! grep -aqE 'assert failed|abort\(\)|Guru Meditation' qemu.log
fi
