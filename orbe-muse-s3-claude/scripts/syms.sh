#!/usr/bin/env bash
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
e=$(ls -t /dev/shm/s318.*/esp32/build-muse*/muse-gadget.elf 2>/dev/null | head -1)
echo "elf: $e"
xtensa-esp-elf-nm "$e" | grep -E " (muse_call_start_touch|muse_call_active|muse_call_start_from|muse_input_touch_talk)$"
