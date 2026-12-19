W=/dev/shm/aio.xgGQq6
cp $W/build/sdkconfig $W/sdkconfig.radio.failed
cp $W/sdkconfig.s20.keep $W/build/sdkconfig && echo restored
grep -E "WIFI_TASK_PINNED|LWIP_TCP_(SND_BUF|WND)_DEFAULT" $W/build/sdkconfig
cd $W/aio/esp32 2>/dev/null || cd $W
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
cp $W/sdkconfig.radio.failed /tmp/sdkconfig.radio
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
sed -n 1,25p build-allinone.sh
