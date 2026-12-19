cd /dev/shm/aio.xgGQq6/aio/esp32/components/muse
grep -n '"mic_gain\|"gain\|mic_gain=' muse_ble.c muse_input.c muse_settings.c | head
grep -rn 'define MUSE_MIC_GAIN_TUNED\|define MUSE_MIC_GAIN_MAX' --include=*.h .. | head -4
sed -n 295,310p headset.c
