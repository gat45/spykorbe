f=$(find /home/videl/.cache/Espressif/ComponentManager -path '*esp_codec_dev*' -name 'esp_codec_dev.c' 2>/dev/null | head -1); echo "$f"
grep -n -A22 '^int esp_codec_dev_set_out_vol' "$f" | head -30
g=$(dirname "$f")/device/es8311/es8311.c; grep -nE 'set_vol|0x32|ES8311_DAC_REG32|calc_vol|range' "$g" | head -10
