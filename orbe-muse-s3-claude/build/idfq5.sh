I=/home/videl/spykorbe-s3/idf
sed -n 95,150p $I/components/esp_hw_support/mspi_timing_tuning/port/esp32s3/mspi_timing_tuning_configs.h
grep -rn "SPIRAM_SPEED_120M" $I/components/esp_psram/esp32s3/Kconfig.spiram $I/components/esp_hw_support/Kconfig* 2>/dev/null | head
