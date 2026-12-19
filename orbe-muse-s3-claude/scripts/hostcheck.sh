#!/usr/bin/env bash
# Host check of the Orbe sources (check.c), against the newest SDK copy's headers.
set -e
d=$(ls -dt /dev/shm/s318.*/esp32 | head -1)
here=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/esp32s3
gcc -std=c11 -O2 -Wall -Wextra -Werror -I"$d/components/muse" "$here/check.c" -lm -o /tmp/orbcheck && /tmp/orbcheck
