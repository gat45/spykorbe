#!/usr/bin/env bash
# Copy every file flasher_args.json names (flat) into out-s318, then report checks.
set -euo pipefail
b=$(ls -d /dev/shm/s318.*/esp32/build-muse-waveshare-s3-18* | head -1); cd "$b"
out=/mnt/h/memllm/.wsl-tmp/out-s318; mkdir -p "$out"
python3 - "$out" <<'EOF'
import json, shutil, sys, os
out = sys.argv[1]; fa = json.load(open("flasher_args.json"))
for off, f in fa["flash_files"].items():
    shutil.copy(f, os.path.join(out, os.path.basename(f))); print(off, f, os.path.getsize(f))
print("write_flash_args", fa["write_flash_args"])
shutil.copy("flasher_args.json", out)
EOF
grep -cE ' orb_worker$' symbols.txt | sed 's/^/orb_worker symbols: /'
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
python3 $IDF_PATH/components/partition_table/gen_esp32part.py partition_table/partition-table.bin | grep -v '^#'
grep -E '^CONFIG_(ESPTOOLPY_FLASHSIZE|ESPTOOLPY_FLASHMODE|SPIRAM_MODE|MUSE_BOARD_WAVESHARE_S3_18|MUSE_DEVICE_MODEL_ID)' sdkconfig
grep -iE 'MUSE_TOKEN|WIFI_SSID|WIFI_PASSWORD' sdkconfig | grep -v '=""$' | grep -v '^#' || echo "pas de secret dans sdkconfig"
cd /mnt/h/memllm/.wsl-tmp/out-s318 && sha256sum *.bin
