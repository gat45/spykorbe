#!/usr/bin/env bash
# No serial access. All output is built in a separate Linux workspace.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "$HOME/plus2-XXXXXXXX")
echo "Build $work"
idf.py --version | grep -F 'v6.0.3'
mkdir -p "$work/sdk"
curl -fsSL https://codeload.github.com/facebookincubator/muse-gadget-sdk/tar.gz/5e011153dca517d7f75ac530ab868f083f38880d |
    tar xz -C "$work/sdk" --strip-components=1
sdk="$work/sdk/esp32"
# Default to the installed profile. Explicit legacy diagnostics still work.
variant=${1:-L}
if [[ -n ${ORB_DIAGNOSTIC:-} ]]; then
    [[ $# == 0 ]] || { echo "Choose a profile or ORB_DIAGNOSTIC, not both" >&2; exit 2; }
    python3 "$here/../esp32s3/integrate.py" "$sdk"
    python3 "$here/patch_sdk.py" "$sdk"
    case "${ORB_DIAGNOSTIC:-off}" in
        off) ;;
        trace) python3 "$here/diagnostic_overlay.py" "$sdk" ;;
        scan) python3 "$here/diagnostic_overlay.py" "$sdk" --long-scan ;;
        *) echo "ORB_DIAGNOSTIC must be off, trace or scan" >&2; exit 2 ;;
    esac
else
    (cd "$sdk" && bash "$here/prepare.sh" "$variant")
fi
export MUSE_HEADERS="$sdk/components/muse"
cd "$here"
for mode in hardware simulation; do
    value=0
    if [[ $mode == simulation ]]; then value=1; fi
    idf.py -B "$work/$mode" -DIDF_TARGET=esp32 -DSDKCONFIG="$work/$mode/sdkconfig" \
      -DMUSE_HEADERS="$MUSE_HEADERS" -DORB_EMULATOR="$value" build
done
cd "$sdk"
tools/muse/board.sh build plus2
