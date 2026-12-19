cd /dev/shm/aio.ryVa8x
for f in $(find . -maxdepth 4 -name sdkconfig -newer /dev/shm 2>/dev/null) $(find . -maxdepth 4 -name sdkconfig); do
  grep -q PARTITION_TABLE_CUSTOM_FILENAME "$f" && { echo "cfg=$f"; grep -E '^CONFIG_PARTITION_TABLE_CUSTOM_FILENAME|^CONFIG_ESPTOOLPY_FLASHSIZE=' "$f"; break; }
done
b=$(find . -path '*out26*' -name partition-table.bin | head -1); echo "bin=$b"
[ -n "$b" ] && python3 /home/videl/spykorbe-s3/idf/components/partition_table/gen_esp32part.py "$b" 2>/dev/null | grep -v '^#'
