H=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/api/include/api/esp_a2dp_api.h
sed -n 55,74p $H
sed -n 382,410p /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/api/esp_a2dp_api.c
grep -rn "register_stream_endpoint\|BTC_AV_SRC_API_REG_SEP\|reg_sep" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/btc/profile/std/a2dp/*.c | head -8
