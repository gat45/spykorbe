I=/home/videl/spykorbe-s3/idf
grep -rn "120" $I/components/esp_hw_support/mspi_timing_tuning/port/esp32s3/mspi_timing_config.h 2>/dev/null | head -8
grep -rln "FLASHFREQ_120M" $I/components/esptool_py/ 2>/dev/null | head -3
