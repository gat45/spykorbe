set -e
b=/dev/shm/aio.AMcLl1/build; o=/mnt/h/memllm/M5-Muse-Plus2-M5-toutenun-20261216/complet
mkdir -p $o; cat $b/flash_args
cp $b/bootloader/bootloader.bin $b/partition_table/partition-table.bin $b/ota_data_initial.bin $b/muse-gadget.bin $b/flash_args $o/
cd $o; sha256sum *.bin | tee SHA256SUMS
python3 /home/videl/spykorbe-s3/idf/components/partition_table/gen_esp32part.py partition-table.bin
