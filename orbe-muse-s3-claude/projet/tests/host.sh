#!/usr/bin/env bash
# Optional argument is a pristine Muse SDK esp32 directory. No device I/O.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$repo/firmware/esp32s3"
cc=(gcc -std=c11 -O2 -Wall -Wextra -Werror)
"${cc[@]}" ../m5stick-plus2/test_world.c -lm -o "$tmp/world"
"$tmp/world"
"${cc[@]}" -Iavatar ../m5stick-plus2/test_budget.c -lm -o "$tmp/budget"
"$tmp/budget"
"${cc[@]}" -Iavatar ../m5stick-plus2/test_worker.c -lm -o "$tmp/worker"
"$tmp/worker"
python3 -B ../m5stick-plus2/test_ble_monitor.py
bt=../m5stick-plus2/bluetooth
python3 "$bt/test_route.py"
"${cc[@]}" "$bt/test_hf.c" -o "$tmp/hf"
"$tmp/hf"
"${cc[@]}" -I"$bt/main" "$bt/test_voice.c" "$bt/main/voice.c" "$bt/main/player.c" -o "$tmp/voice"
"$tmp/voice"
(cd ../m5stick-plus2/images && sha256sum -c SHA256SUMS)
"${cc[@]}" check-memory.c -lm -o "$tmp/memory"
"$tmp/memory"
python3 audit.py > "$tmp/results"
python3 ../../tests/compare_audit.py audit-results.txt "$tmp/results"
if [[ $# -eq 1 ]]; then
    sdk=$(cd "$1" && pwd)
    python3 -B ../m5stick-plus2/test_phone_setup.py "$sdk"
    mkdir -p "$tmp/adv/main"
    cp "$sdk/main/ble_server.c" "$tmp/adv/main/"
    python3 -B ../m5stick-plus2/plus2_adv.py "$tmp/adv"
    python3 -B ../m5stick-plus2/test_adv.py "$tmp/adv"
    bash ../m5stick-plus2/test_pixels.sh "$sdk"
    "${cc[@]}" -I"$sdk/components/muse" check.c -lm -o "$tmp/render"
    "$tmp/render"
    for variant in trace scan; do
        tree="$tmp/$variant"
        mkdir -p "$tree/main"
        cp "$sdk/main/ble_server.c" "$sdk/main/wifi_mgr.c" "$tree/main/"
        python3 ../m5stick-plus2/patch_sdk.py "$tree"
        flags=()
        if [[ $variant == scan ]]; then flags+=(--long-scan); fi
        python3 ../m5stick-plus2/diagnostic_overlay.py "$tree" "${flags[@]}"
        grep -q 'sub_ever=' "$tree/main/ble_server.c"
        grep -q 'orb_wifi ms=' "$tree/main/wifi_mgr.c"
        if [[ $variant == trace ]]; then
            ! grep -q 'sc.scan_time.active.max = 180' "$tree/main/wifi_mgr.c" || exit 1
        else
            grep -q 'sc.scan_time.active.max = 180' "$tree/main/wifi_mgr.c"
        fi
    done
fi
echo "Tests OK"
