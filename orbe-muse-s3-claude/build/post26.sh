. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
b=/dev/shm/aio.ryVa8x/build
python3 $IDF_PATH/components/partition_table/gen_esp32part.py $b/partition_table/partition-table.bin 2>/dev/null | grep -E "app|ota"
stat -c %s $b/muse-gadget.bin
grep -c "orb_talk_step\|ot_caption" $b/muse-gadget.map
grep -o "ot_talk[^ ]*" $b/muse-gadget.map | head -2; grep -B1 -A1 "ot_talk$" $b/muse-gadget.map | head -4
