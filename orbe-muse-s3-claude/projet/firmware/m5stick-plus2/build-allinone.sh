#!/usr/bin/env bash
# Build "M5 tout-en-un" in RAM (/dev/shm) from the local SDK archive. No serial access.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sdk_tar=${SDK_TAR:-/mnt/h/memllm/enquetes/20261215-202510-muse/state/ble-sdk.tar.gz}
out=${OUT:-$here/images-claude}
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null
idf.py --version | grep -F 'v6.0.3'
if [[ -n ${REUSE:-} && -d $REUSE/aio/esp32 ]]; then W=$REUSE; echo "Workspace $W (reused)"; cd $W/aio/esp32; else
W=$(mktemp -d /dev/shm/aio.XXXXXX); echo "Workspace $W"
for d in ref aio; do mkdir -p $W/$d; tar xzf "$sdk_tar" -C $W/$d --strip-components=1; done
(cd $W/ref/esp32 && bash "$here/prepare.sh" M2.1 >/dev/null)
cd $W/aio/esp32
bash "$here/prepare.sh" M4.5 >/dev/null
python3 "$here/plus2_allinone.py" . $W/ref/esp32 "$here/allinone/nimble_compat"
[[ -n ${M6:-} ]] && python3 "$here/plus2_m6.py" .
fi
b=$W/build
idf.py -B "$b" -DIDF_TARGET=esp32 -DSDKCONFIG="$b/sdkconfig" \
    '-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-m5stack-stickc-plus2' build 2>&1 |
    tee "$W/build.log" | grep -E "error|warning: |FAILED|undefined reference|binary size|Project build complete" |
    grep -v -e "^-- " -e "Wdeprecated-declarations" || true
if [[ ! -f "$b/muse-gadget.bin" ]]; then
    echo "== all errors (ninja -k 0)"
    ninja -C "$b" -k 0 2>&1 | grep -E "error:|undefined reference" | sed "s|$W/aio/esp32/||" | sort -u | head -100 || true
    echo "Workspace kept for REUSE=$W"; exit 1
fi
for o in BTDM_CTRL_MODE_BTDM BT_BLE_ENABLED BT_CLASSIC_ENABLED BT_A2DP_ENABLE BT_HFP_AG_ENABLE BT_GATTS_ENABLE BT_BLE_SMP_ENABLE MUSE_REALTIME_VOICE HOMEHUB_OTA_ENABLED; do
    grep -q "^CONFIG_$o=y" "$b/sdkconfig" && echo "ok $o" || echo "MISSING $o"
done
grep -E '^CONFIG_(BTDM_CTRL_BLE_MAX_CONN|BTDM_CTRL_BR_EDR_MAX_SYNC_CONN|BT_SMP_MAX_BONDS)=' "$b/sdkconfig"
python3 "$here/bluetooth/test_recovery.py" . && echo "test_recovery ok" || echo "test_recovery FAILED"
idf.py -B "$b" size 2>&1 | sed -n '/Memory Type Usage/,/Total image/p'
name=Muse-Plus2-M5-toutenun${M6:+-M6}
mkdir -p "$out"; cp "$b/muse-gadget.bin" "$out/$name.bin"
cp "$b/sdkconfig" "$out/$name.sdkconfig"
(cd "$out" && sha256sum $name.bin | tee $name.sha256)
echo "Workspace kept: $W"
