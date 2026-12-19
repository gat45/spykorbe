f=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/btc/profile/std/a2dp/btc_a2dp_source.c
sed -n 1155,1200p $f; echo ----; sed -n 1370,1395p $f; echo ----; sed -n 1455,1490p $f; echo ----; sed -n 805,825p $f
grep -n "BTC_MEDIA_AA_SBC_OFFSET" -r /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid | head -3
grep -n "BTC_MEDIA_AA_BUF_SIZE" $f
grep -n -A3 "SBC_OFFSET\|define AVDT_MEDIA_OFFSET" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/stack/include/stack/avdt_api.h | head
