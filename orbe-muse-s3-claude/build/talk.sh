set -e
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
H=/mnt/h/memllm/spykorbe/firmware/esp32s3/.pio/muse
B=/dev/shm/orbe-talk; mkdir -p $B
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
idf.py -B $B -DIDF_TARGET=esp32 -DSDKCONFIG=$B/sdkconfig -DSDKCONFIG_DEFAULTS=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/sdkconfig.defaults -DMUSE_HEADERS=$H -DORB_EMULATOR=0 build > $B/build.log 2>&1 || { grep -E "error|Error" $B/build.log | head -20; exit 1; }
grep -E "warning: " $B/build.log | sort -u | head -5
ls -la $B/orb_stick_test.bin
grep -E "^CONFIG_PARTITION_TABLE_(SINGLE|CUSTOM)|^CONFIG_ESPTOOLPY_FLASHFREQ_" $B/sdkconfig
python3 $IDF_PATH/components/partition_table/gen_esp32part.py $B/partition_table/partition-table.bin 2>/dev/null | tail -4
size=$(stat -c %s $B/orb_stick_test.bin); echo size=$size; python3 $IDF_PATH/components/esptool_py/esptool/esptool.py --chip esp32 image-info $B/orb_stick_test.bin 2>/dev/null | grep -iE "checksum|hash|valid" ; idf.py -B $B size 2>/dev/null | grep -E "DRAM|IRAM|Flash|Total" | head -12; cp $B/orb_stick_test.bin /mnt/h/memllm/.wsl-tmp/orbe-talk.bin
