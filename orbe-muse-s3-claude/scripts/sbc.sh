B=/home/videl/spykorbe-s3/idf/components/bt
grep -rn -E "BTC_SBC_DEFAULT|bta_av_co_sbc_caps|A2D_SBC_IE_CH_MD_(JOINT|MONO)|MAX_BITPOOL|MIN_BITPOOL|BTA_AV_CO_SBC_MAX_BITPOOL" $B/host/bluedroid/btc/profile/std/a2dp/bta_av_co.c 2>/dev/null | head -20
f=$(grep -rl "bta_av_co_sbc_caps" $B/host/bluedroid | head -3); echo "$f"
grep -rn -E "esp_a2d_source_(set|register)|esp_a2d_.*(codec|mcc|sep)" $B/host/bluedroid/api/include/api/esp_a2dp_api.h | head -20
grep -rn "bitpool\|BITPOOL" /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/bluetooth/*.c /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/bluetooth/*.h 2>/dev/null | head
