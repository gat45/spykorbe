d=/home/videl/.cache/Espressif/ComponentManager/service_d92d8f1e/espressif__esp_codec_dev_1.5.11_df70f10a
sed -n 145,160p $d/device/es8311/es8311.c; sed -n 398,413p $d/device/es8311/es8311.c
grep -n -A12 'static float _get_vol_db' $d/esp_codec_dev.c | head -16
grep -rn -B2 -A10 'esp_codec_dev_vol_map_t default\|default_vol\|vol_curve.count == 0\|\.db_value = -' $d/esp_codec_dev.c | head -20
