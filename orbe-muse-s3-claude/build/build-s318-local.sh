#!/usr/bin/env bash
# Muse 5e011153 + SpykOrbe + OpenAI voice mode (Amal97) pointed at a LOCAL server, Waveshare S3 1.8. Build only.
set -euo pipefail
here=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/esp32s3
diff=/mnt/e/temp/claude/s/601345956270/scratchpad/amal97-diff/openai.diff
out=/mnt/h/memllm/.wsl-tmp/out-s318-local
CHAT_URL=${CHAT_URL:-http://192.168.1.20:11434/v1}
AUDIO_URL=${AUDIO_URL:-http://192.168.1.20:8000/v1}
CHAT_MODEL=${CHAT_MODEL:-qwen2.5:3b}
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null
dest=$(mktemp -d /dev/shm/s318l.XXXXXX); echo "SDK $dest"
tar xzf /mnt/h/memllm/enquetes/20261215-202510-muse/state/ble-sdk.tar.gz -C "$dest" --strip-components=1
cd "$dest"; git init -q .; git apply --check -p1 "$diff" && git apply -p1 "$diff" && echo "fork diff applied"
cd esp32
python3 "$here/openai_local.py" "$PWD"
python3 "$here/integrate.py" "$PWD"
python3 "$here/s3_18.py" "$PWD"
gcc -std=c11 -O2 -Wall -Wextra -Werror -Icomponents/muse "$here/check.c" -lm -o "$dest/check" && "$dest/check" | tail -2
cat > devices/sdkconfig.openai-local <<EOF
CONFIG_MUSE_OPENAI_BASE_URL="$CHAT_URL"
CONFIG_MUSE_OPENAI_AUDIO_URL="$AUDIO_URL"
CONFIG_MUSE_OPENAI_CHAT_MODEL="$CHAT_MODEL"
EOF
b=build-openai-waveshare-s3-18
idf.py -B $b -DSDKCONFIG=$b/sdkconfig \
  -DSDKCONFIG_DEFAULTS="sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-waveshare-s3-18;devices/sdkconfig.openai;devices/sdkconfig.openai-local" build 2>&1 | tail -5
grep -E '^CONFIG_MUSE_OPENAI[A-Z_]*=' $b/sdkconfig
mkdir -p "$out"; cd $b
cp muse-gadget.bin bootloader/bootloader.bin partition_table/partition-table.bin sdkconfig flasher_args.json "$out"/
sha256sum muse-gadget.bin
