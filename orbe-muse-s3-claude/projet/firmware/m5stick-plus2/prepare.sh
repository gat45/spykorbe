#!/usr/bin/env bash
# Apply one profile inside a fresh, disposable, pinned SDK esp32 directory.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
variant=${1:?profile}
defer_adv=0
if [[ "$variant" == M2.1 ]]; then
    defer_adv=1
    variant=M2
fi
stage=0
headset=0
mic=0
exclusive=0
if [[ "$variant" == M4.5 ]]; then exclusive=1; variant=M4.4; fi
route=0
if [[ "$variant" == M4.4 ]]; then
    route=1
    variant=M4.3
fi
keys=0
if [[ "$variant" == M4.3 ]]; then
    keys=1
    variant=M4.2
fi
quiet=0
if [[ "$variant" == M4.2 ]]; then
    quiet=1
    variant=M4.1
fi
reconnect=0
if [[ "$variant" == M4.1 ]]; then
    reconnect=1
    variant=M4-HFP
fi
if [[ "$variant" == M4-HFP ]]; then
    mic=1
    variant=M3-BT
    cp components/muse/muse_ble.c original_muse_ble.txt
fi
if [[ "$variant" == M3-BT ]]; then
    headset=1
    variant=M2
fi
if [[ "$variant" =~ ^M([1-2])$ ]]; then
    stage=${BASH_REMATCH[1]}
    variant=L
fi
[[ "$variant" =~ ^[A-L]$ ]] || { echo "Unknown Plus2 profile" >&2; exit 2; }
test -f main/main.c
test ! -e components/muse/avatar
if [[ "$variant" != A ]]; then
    python3 "$here/../esp32s3/integrate.py" "$PWD"
    # The classic ESP32 cannot relocate setup stacks with the S3 XIP options.
    cat >> devices/sdkconfig.muse-m5stack-stickc-plus2 <<'EOF'

CONFIG_ESP_WIFI_STATIC_TX_BUFFER_NUM=8
CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=1024
EOF
fi
if [[ "$variant" =~ ^[CDEFGHIJKL]$ ]]; then
    python3 "$here/patch_sdk.py" "$PWD"
    python3 "$here/diagnostic_overlay.py" "$PWD" --long-scan
fi
if [[ "$variant" == D ]]; then
    cp "$here/radio_test.h" main/
    grep -qx 'void app_main(void) {' main/main.c
    sed -i '/^void app_main(void) {/i #include "radio_test.h"' main/main.c
    sed -i '/^void app_main(void) {/a\    radio_test(); return;' main/main.c
fi
if [[ "$variant" =~ ^[EFGHIJKL]$ ]]; then
    python3 "$here/protect_scan.py" "$PWD"
fi
if [[ "$variant" =~ ^[FGHIJKL]$ ]]; then
    printf '\nCONFIG_MUSE_HATCH_COMPACT_BUFFERS=y\n' >> devices/sdkconfig.muse-m5stack-stickc-plus2
fi
if [[ "$variant" =~ ^[GHIJKL]$ ]]; then
    python3 "$here/plus2_audio.py" "$PWD"
fi
if [[ "$variant" =~ ^[HIJKL]$ ]]; then
    python3 "$here/plus2_dsp.py" "$PWD"
fi
if [[ "$variant" =~ ^[IJKL]$ ]]; then
    python3 "$here/plus2_ram.py" "$PWD"
fi
if [[ "$variant" =~ ^[JKL]$ ]]; then
    python3 "$here/plus2_mp3.py" "$PWD"
fi
if [[ "$variant" =~ ^[KL]$ ]]; then
    python3 "$here/plus2_call.py" "$PWD"
    cat >> devices/sdkconfig.muse-m5stack-stickc-plus2 <<'EOF'

CONFIG_MUSE_REALTIME_VOICE=y
CONFIG_MUSE_REALTIME_VOICE_GREETING=y
EOF
fi
if [[ "$variant" == L ]]; then
    python3 "$here/plus2_world.py" "$PWD"
fi
if ((stage)); then
    python3 "$here/plus2_m.py" "$PWD" "$stage"
fi
if ((headset)); then
    python3 "$here/plus2_headset.py" "$PWD"
fi
if ((mic)); then
    python3 "$here/plus2_mic.py" "$PWD"
fi
if ((reconnect)); then
    python3 "$here/plus2_reconnect.py" "$PWD"
fi
if ((quiet)); then
    python3 "$here/plus2_quiet.py" "$PWD"
fi
if ((keys)); then
    python3 "$here/plus2_keys.py" "$PWD"
fi
if ((route)); then
    python3 "$here/plus2_route.py" "$PWD"
fi
if ((defer_adv)); then
    python3 "$here/plus2_adv.py" "$PWD"
fi
if ((exclusive)); then
    python3 "$here/plus2_exclusive.py" "$PWD"
fi
