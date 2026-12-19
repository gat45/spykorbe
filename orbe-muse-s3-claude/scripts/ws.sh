W=/dev/shm/aio.xgGQq6/aio/esp32
grep -n -E "btc_get_num_aa_frame|plus2_sbc|SBC backport" $W/CMakeLists.txt
grep -rn "define BTC_MEDIA_AA_SBC_OFFSET" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid | head -2
grep -n "define BTC_MEDIA_AA_BUF_SIZE" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/btc/profile/std/a2dp/btc_a2dp_source.c | cat -A | cut -c1-90
grep -E "SPIRAM_MALLOC_ALWAYSINTERNAL|BT_ALLOCATION_FROM_SPIRAM" /dev/shm/aio.xgGQq6/build/sdkconfig
ls /dev/shm/aio.xgGQq6/build/muse-gadget.bin
