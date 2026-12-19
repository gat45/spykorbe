f=$(find /home/videl/spykorbe-s3/idf/components/bt -name btc_a2dp_source.c | head -1); echo $f
grep -n -E "QUEUE_SZ|BUF_SIZE|osi_malloc\(|TxCnt|fixed_queue_length|PER_TICK|TIME_TICK" $f | head -30
grep -rn -E "define BT_DEFAULT_BUFFER_SIZE" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid | head -3
a=$(find /home/videl/spykorbe-s3/idf/components/bt -name allocator.c | head -1); echo $a; grep -n -E "SPIRAM|heap_caps" $a | head
grep -n -E "BT_ALLOCATION_FROM_SPIRAM_FIRST|BT_BLE_DYNAMIC_ENV_MEMORY|BTDM_CTRL_MODE|BT_A2DP|BT_HFP_AUDIO_DATA" /dev/shm/aio.*/aio/esp32/sdkconfig* 2>/dev/null | head
ls -d /dev/shm/aio.* 2>/dev/null
