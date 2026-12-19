#!/usr/bin/env bash
# Build-only probe. No serial port or OTA access.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sdk=$(cd "${1:?Pass the Muse SDK esp32 directory}" && pwd)
idf.py --version | grep -F 'v6.0.3'
(
    cd "$sdk"
    sha256sum -c <<'HASHES'
2a9dc804c86705fe01bfef4f56b51ae7221ddc6b53622df853a94ede1fcb8009  partitions_muse_8mb.csv
d219062cdbf9ed59b149266653c2ba0e0f8517840de68272c7bdf5f9bedbc10f  components/muse/test_reply.mp3
HASHES
)
dir=$(mktemp -d)
echo "Workspace $dir"
cd "$dir"
cp -r "$here/main" "$here"/{sdkconfig.defaults,CMakeLists.txt,sbc_format.c} "$sdk/partitions_muse_8mb.csv" .
cp "$here/../"{orb_world,orb_budget}.h "$here/../../esp32s3/avatar/"{model,cortex}.h main/
gcc -O2 -I"$sdk/components/minimp3/include" "$here/fixture.c" -lm -o fixture
./fixture < "$sdk/components/muse/test_reply.mp3" > main/reply.pcm
gcc -O2 -std=c11 -Wall -Wextra -Werror -Imain "$here/test_voice.c" main/voice.c main/player.c -o test_voice
./test_voice main/reply.pcm
idf.py -DIDF_TARGET=esp32 reconfigure
for option in BT_BLUEDROID_ENABLED BTDM_CTRL_MODE_BTDM BT_CLASSIC_ENABLED BT_A2DP_ENABLE \
              BT_BLE_ENABLED BT_GATTS_ENABLE BT_ALLOCATION_FROM_SPIRAM_FIRST ESP_COEX_SW_COEXIST_ENABLE; do
    grep -qx "CONFIG_${option}=y" sdkconfig
done
python3 "$here/test_sbc.py" "$IDF_PATH" build/plus2_sbc.c
ninja -C build -j "${JOBS:-6}"
grep -Fq 'libbt.a(plus2_sbc.c.obj)' build/plus2_a2dp.map
if grep -Fq 'libbt.a(btc_a2dp_source.c.obj)' build/plus2_a2dp.map; then exit 1; fi
grep -qx 'CONFIG_BTDM_CTRL_BR_EDR_MAX_ACL_CONN=1' sdkconfig
grep -qx 'CONFIG_BTDM_CTRL_BR_EDR_MAX_SYNC_CONN=0' sdkconfig
xtensa-esp32-elf-nm -S build/plus2_a2dp.elf > build/symbols.txt
grep -E '^3f8[0-9a-f]{5} 00000c80 [bB] mono$' build/symbols.txt
sha256sum build/plus2_a2dp.bin
