H=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/common/include/common/bt_target.h
sed -n 85,100p $H; sed -n 700,710p $H
grep -n -A6 "typedef struct {" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/api/include/api/esp_a2dp_api.h | sed -n '/esp_a2d_mct_t type/,+12p'
grep -E "A2DP_USE_EXTERNAL|BT_A2DP_ENABLE" /dev/shm/aio.ikgCmo/build/sdkconfig
