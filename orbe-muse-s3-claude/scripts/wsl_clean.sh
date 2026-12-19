#!/bin/sh
cd /home/videl || exit 1
if pgrep -u videl -x 'rustup|cargo|rustc|npm|npx|pip|pip3' >/dev/null || pgrep -u videl -f 'idf_tools|idf.py' >/dev/null; then echo "BUSY: an install/build is running, nothing removed"; pgrep -a -u videl -f 'rustup|cargo|npm|npx|pip|idf'; exit 2; fi
df -h / | tail -1
for p in .rustup/tmp .espressif/dist .cache/pip .npm/_cacache .npm/_npx; do
  [ -e "$p" ] || continue
  printf '%s %s -> ' "$(du -sh "$p" | cut -f1)" "$p"
  if [ "$p" = .rustup/tmp ]; then find "$p" -mindepth 1 -delete; else rm -rf -- "$p"; fi && echo removed
done
df -h / | tail -1
