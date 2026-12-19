I=/home/videl/spykorbe-s3/idf
grep -rn -B2 -A8 'SPIRAM_TIMING_TUNING_POINT_VIA_TEMPERATURE_SENSOR' $I/components/esp_psram/esp32s3/Kconfig.spiram | head -20
grep -rn -A6 'config ESPTOOLPY_FLASHFREQ_120M' $I/components/esptool_py/Kconfig.projbuild | head -8
