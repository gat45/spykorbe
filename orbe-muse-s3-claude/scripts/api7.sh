D=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid
sed -n 1420,1440p $D/btc/profile/std/a2dp/bta_av_co.c
sed -n 1540,1650p $D/btc/profile/std/a2dp/bta_av_co.c
grep -n -B3 -A30 "^esp_err_t esp_a2d_source_set_pref_mcc" $D/api/esp_a2dp_api.c | head -45
grep -n "SET_PREF_MCC\|set_pref_mcc" $D/btc/profile/std/a2dp/btc_av.c | head
