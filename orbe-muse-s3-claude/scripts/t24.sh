W=/dev/shm/aio.ikgCmo
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
python3 bluetooth/test_recovery.py $W/aio/esp32 && echo "test_recovery ok"
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
python3 bluetooth/test_sbc.py "$IDF_PATH" $W/build/plus2_sbc.c
grep -c "warning" $W/build.log; grep -n "headset.c.*warning" $W/build.log | head -5
grep -n "set_pref_mcc\|A2DP parked\|SBC mono request" $W/aio/esp32/components/muse/headset.c | head
strings -n 12 /mnt/e/temp/claude/s/601345956270/scratchpad/out24/Muse-Plus2-M5-toutenun-M6.bin | grep -c "A2DP parked"
