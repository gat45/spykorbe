set -e
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
H=/dev/shm/aio.jctaK4/aio/esp32/components/muse
B=/dev/shm/orbe-solo; mkdir -p $B
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
idf.py -B $B -DIDF_TARGET=esp32 -DSDKCONFIG=$B/sdkconfig -DSDKCONFIG_DEFAULTS=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/sdkconfig.defaults -DMUSE_HEADERS=$H -DORB_EMULATOR=0 build > $B/build.log 2>&1 || { grep -E "error|Error" $B/build.log | head -20; exit 1; }
grep -E "warning: " $B/build.log | sort -u | head -5
ls -la $B/orb_stick_test.bin
grep -E "^CONFIG_PARTITION_TABLE_(SINGLE|CUSTOM)|^CONFIG_ESPTOOLPY_FLASHFREQ_" $B/sdkconfig
python3 $IDF_PATH/components/partition_table/gen_esp32part.py $B/partition_table/partition-table.bin 2>/dev/null | tail -4
