#!/usr/bin/env bash
set -e
here=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/esp32s3
gcc -std=gnu11 -O2 -Wall -Wextra -Werror "$here/check-pop.c" -lm -o /tmp/popcheck && /tmp/popcheck
