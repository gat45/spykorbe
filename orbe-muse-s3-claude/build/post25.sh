W=/dev/shm/aio.XgDZ2Y; b=$W/build; here=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
cd $here
grep -c "i2s_new_channel" $W/aio/esp32/components/muse/boards/board_m5stack_stickc_plus2.c
grep -c "local audio disabled" $W/aio/esp32/components/muse/boards/board_m5stack_stickc_plus2.c
python3 bluetooth/test_recovery.py $W/aio/esp32 && echo "test_recovery ok"
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
python3 bluetooth/test_sbc.py "$IDF_PATH" $b/plus2_sbc.c
grep -c "warning: " $W/build.log
idf.py -B $b size 2>&1 | grep -E "IRAM|DRAM|Total image"
n=Muse-Plus2-M5-toutenun-M6-s25-micbuzzer
cp $b/muse-gadget.bin images-claude/$n.bin; cp $b/sdkconfig images-claude/$n.sdkconfig
(cd images-claude && sha256sum $n.bin | tee $n.sha256)
