cd /dev/shm/aio.ryVa8x/aio/esp32
grep -rnE 'ROUTE_[A-Z_]+' components/muse --include=*.h | grep -E 'define|=|,' | head -12
echo ----; grep -rnE 'config MUSE_.*(ROUTE|PHONE|SPEAKER)' -A6 components/muse/Kconfig | head -40
