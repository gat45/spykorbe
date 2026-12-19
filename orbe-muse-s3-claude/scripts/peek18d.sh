I=/home/videl/spykorbe-s3/idf/components/bt
grep -n -i "sniff\|link_policy\|power_mode\|pm_mode" $I/host/bluedroid/api/include/api/esp_gap_bt_api.h | head
grep -rn -i "BTA_DM_PM_SNIFF\b\|BTA_ID_AG" $I/host/bluedroid/bta/dm/bta_dm_cfg.c | head -12
M=/dev/shm/aio.xgGQq6/aio/esp32/components/muse
n=$(grep -n "static void call_input" $M/muse_voice.c | cut -d: -f1); sed -n "${n},$((n+40))p" $M/muse_voice.c | grep -n -E "hung_up|plus2_take_key|static void call_input|press" | head -20
