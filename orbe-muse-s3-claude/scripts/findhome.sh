#!/bin/bash
# The S3 1.8 board's UI task: name, stack, priority, core.
t=/mnt/h/memllm/enquetes/20261215-202510-muse/state/ble-sdk.tar.gz
tmp=$(mktemp -d /dev/shm/uiprio.XXXXXX)
tar xzf "$t" -C "$tmp" --wildcards --no-anchored '*components/muse/boards/*' 2>/dev/null
ls "$tmp"/*/esp32/components/muse/boards/ | grep -i -E "18|amoled" | head
for f in $(grep -rl -i "amoled_1\?8\|S3_18\|s3_18" "$tmp" --include=*.c | head -3); do
  echo "== $f"; grep -n -i "xTaskCreate\|task_priority\|task_prio\|lv_timer_handler\|lvgl_port_init\|core\b" "$f" | head -12
done
grep -rn "task_priority\|LVGL_PORT_INIT_CONFIG\|lvgl_task" "$tmp" --include=*.c --include=*.h | head -8
tar xzf "$t" -C "$tmp" --wildcards --no-anchored "*components/muse/*.h" 2>/dev/null; grep -rn "define MUSE_UI_PRIORITY\|define MUSE_UI_CORE" "$tmp" | head -4; grep -n "task_core_id\|task_priority\|xTaskCreate" "$tmp"/*/esp32/components/muse/boards/board_waveshare_s3_18.c | head
rm -rf "$tmp"
