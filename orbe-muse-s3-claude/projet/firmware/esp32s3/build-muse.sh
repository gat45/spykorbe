#!/usr/bin/env bash
# Build only. Use a fresh SDK directory to isolate generated files and avatars.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
rev=5e011153dca517d7f75ac530ab868f083f38880d
idf.py --version | grep -F 'v6.0.3'
dest=$(mktemp -d "$HOME/spy-muse-XXXXXXXX")
echo "SDK $dest"
curl -fsSL "https://codeload.github.com/facebookincubator/muse-gadget-sdk/tar.gz/$rev" |
    tar xz -C "$dest" --strip-components=1
cd "$dest/esp32"
test ! -e components/muse/avatar
python3 "$here/integrate.py" "$PWD"
gcc -std=c11 -O2 -Wall -Wextra -Werror -Icomponents/muse "$here/check.c" -lm -o "$dest/check"
"$dest/check"
tools/muse/board.sh build s3-206
cd build-muse-waveshare-s3-206
xtensa-esp-elf-nm muse-gadget.elf > symbols.txt
grep -E ' (orb_worker|muse_pixel_render)$' symbols.txt
grep -q ' orb_worker$' symbols.txt
sha256sum muse-gadget.bin bootloader/bootloader.bin partition_table/partition-table.bin
