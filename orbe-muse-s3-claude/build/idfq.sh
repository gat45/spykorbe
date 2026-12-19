I=/home/videl/spykorbe-s3/idf
grep -n -A14 'config SPIRAM_SPEED_120M' $I/components/esp_psram/esp32s3/Kconfig.spiram | head -22
echo ---; grep -n -A10 'config ESPTOOLPY_FLASHFREQ_120M' $I/components/esptool_py/Kconfig.projbuild | head -12
echo ---; grep -rnE 'define (IP_STATS|LINK_STATS|IPFRAG_STATS)' $I/components/lwip/port/include/lwipopts.h $I/components/lwip/lwip/src/include/lwip/opt.h | head
echo ---; grep -n 'task_caps' $I/components/esp_http_server/include/esp_http_server.h | head -2
echo ---; grep -n 'vTaskDeleteWithCaps' $I/components/freertos/esp_additions/include/freertos/idf_additions.h | head -2
