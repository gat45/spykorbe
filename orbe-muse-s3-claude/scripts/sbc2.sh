B=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid
sed -n 95,110p $B/btc/profile/std/a2dp/bta_av_co.c; echo ----; sed -n 395,445p $B/btc/profile/std/a2dp/bta_av_co.c
echo ----; sed -n 570,610p $B/api/include/api/esp_a2dp_api.h
grep -rn "bitpool\|BitPool\|u16BitRate\|get_sbc_rate" $B/btc/profile/std/a2dp/btc_a2dp_source.c | head -12
