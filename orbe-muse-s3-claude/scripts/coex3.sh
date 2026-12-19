I=/home/videl/spykorbe-s3/idf
grep -n -E 'ESP_COEX_BT_ST|ESP_COEX_BLE_ST|ESP_COEX_ST_TYPE|status_bit_set' $I/components/esp_coex/include/esp_coexist.h | head -20
grep -rn -E 'esp_coex_status_bit_(set|clear)' $I/components/bt --include=*.c | cut -c1-200 | head -15
grep -n -E 'COEX|SCO' $I/components/bt/Kconfig* $I/components/bt/controller/esp32/Kconfig* 2>/dev/null | grep -i -E 'sco|coex' | cut -c1-200 | head -20
