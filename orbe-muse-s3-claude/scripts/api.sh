H=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/api/include/api/esp_a2dp_api.h
grep -n -B2 -A14 "typedef struct {" $H | sed -n '/esp_a2d_cie_sbc_t/,+0p'
awk '/ESP_A2D_SBC_CIE|define ESP_A2D_SBC|cie_sbc_t;|ESP_A2D_MCT_SBC|AUDIO_STATE_|MAX_SEPS/' $H | head -40
grep -n -B30 "} esp_a2d_cie_sbc_t" $H | head -40
grep -rn "esp_a2d_source_register_stream_endpoint" /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/api/esp_a2dp_api.c | head -3
