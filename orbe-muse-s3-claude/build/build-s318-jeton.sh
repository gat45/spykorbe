#!/usr/bin/env bash
# Muse 5e011153 + SpykOrbe avatar for Waveshare ESP32-S3-Touch-AMOLED-1.8 (board.sh s3-18). Build only.
set -euo pipefail
here=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/esp32s3
out=/mnt/h/memllm/backups/firmware-prive-jeton   # PRIVATE: the image holds the SDK token
: "${MUSE_SDK_TOKEN:?no token in MUSE_SDK_TOKEN}"
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null
idf.py --version | grep -F 'v6.0.3'
dest=$(mktemp -d /dev/shm/s318.XXXXXX); echo "SDK $dest"
tar xzf /mnt/h/memllm/enquetes/20261215-202510-muse/state/ble-sdk.tar.gz -C "$dest" --strip-components=1
cd "$dest/esp32"
test ! -e components/muse/avatar
python3 "$here/integrate.py" "$PWD"
python3 "$here/s3_18.py" "$PWD"
printf '\nCONFIG_GADGET_SDK_TOKEN="%s"\n' "$MUSE_SDK_TOKEN" >> devices/sdkconfig.muse-waveshare-s3-18
unset MUSE_SDK_TOKEN
trap 'rm -rf "$dest"' EXIT   # the tree and its sdkconfig hold the token
gcc -std=c11 -O2 -Wall -Wextra -Werror -Icomponents/muse "$here/check.c" -lm -o "$dest/check"
"$dest/check"
tools/muse/board.sh build s3-18
b=$(ls -d build-muse-waveshare-s3-18* | head -1); cd "$b"
xtensa-esp-elf-nm muse-gadget.elf > symbols.txt
grep -q ' orb_worker$' symbols.txt && echo "orb_worker present"
mkdir -p "$out"; cp muse-gadget.bin "$out"/ 2>/dev/null || true
sha256sum muse-gadget.bin bootloader/bootloader.bin partition_table/partition-table.bin
