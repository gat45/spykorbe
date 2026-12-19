I=/home/videl/spykorbe-s3/idf
d=$I/components/esp_hw_support/mspi/mspi_timing_tuning
[ -d $d ] || d=$(dirname $(grep -rl "PSRAM_120M\|PSRAM.*120" $I/components/esp_hw_support --include=*.h | head -1))
echo DIR=$d
grep -rnE "FLASH_[0-9]+M.*PSRAM_[0-9]+M|PSRAM_120|120M" $d --include=*.h | grep -iE "if|define" | head -20
grep -rn "SPIRAM_SPEED_120M" $I/components/bootloader* $I/components/esp_system/port/cpu_start.c 2>/dev/null | head -5
grep -rln "temperature_sensor\|tsens" $I/components/esp_psram 2>/dev/null | head -3
