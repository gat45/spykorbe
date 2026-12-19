#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sdk=$(cd "${1:?Muse SDK esp32 directory}" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
base="$tmp/components/muse"
mkdir -p "$base"
cp -r "$here/../esp32s3/avatar" "$base/"
for mode in original native; do
    if [[ $mode == native ]]; then python3 "$here/plus2_m.py" "$tmp" 1; fi
    gcc -std=c11 -O2 -Wall -Wextra -Werror -I"$base" -I"$sdk/components/muse" \
        "$here/test_pixels.c" -lm -o "$tmp/check"
    "$tmp/check" > "$tmp/$mode"
done
test "$(wc -c < "$tmp/native")" -eq 8388608
cmp "$tmp/original" "$tmp/native"
echo "256 frames, 4194304 native RGB565 pixels identical"
