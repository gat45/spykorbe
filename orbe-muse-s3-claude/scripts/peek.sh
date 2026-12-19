set -e
W=$(mktemp -d /dev/shm/aiopeek.XXXX); tar xzf /mnt/h/memllm/enquetes/20261215-202510-muse/state/ble-sdk.tar.gz -C $W
cd $W; ls; E=$(find . -maxdepth 3 -name esp32 -type d | head -1); echo "esp32=$E"; cd $E
echo "== muse CMake"; cat components/muse/CMakeLists.txt | head -60
echo "== main CMake"; cat main/CMakeLists.txt
echo "== factory_test.h"; grep -n "(" main/factory_test.h
echo "== nimble users"; grep -rln "host/ble_hs.h\|nimble/" --include=*.c --include=*.h main components | head -20
echo "== Kconfig deps on NIMBLE"; grep -rn "BT_NIMBLE" --include=Kconfig* main components | head -20
rm -rf $W
