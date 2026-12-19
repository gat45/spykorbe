#!/bin/sh
cd /home/videl
echo "== espressif tools"; for t in .espressif/tools/*; do printf '%s: ' "$t"; ls "$t" | tr '\n' ' '; du -sh "$t" | cut -f1; done
du -sh .espressif/python_env/* .espressif/dist 2>/dev/null
echo "== rustup"; du -sh .rustup/toolchains/* 2>/dev/null; du -sh .rustup/downloads .rustup/tmp 2>/dev/null
echo "== npm"; du -sh .npm/_cacache .npm/_npx 2>/dev/null
echo "== spykorbe temp dirs"; ls -ld --time-style=+%F spykorbe-s3/muse*.* spykorbe-s3/* 2>/dev/null | awk '{print $6, $7}'
echo "== dates"; for d in hexagon_sdk gshock-butterfly-build fwbuild rea-tools ab-wt radio.r1xgPM jadx llvm-hex inkling-master llama-master venvs esp; do printf '%s %s\n' "$(date -r $d +%F)" "$d"; done
