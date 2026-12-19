cd /dev/shm/aio.xgGQq6/aio/esp32/components/muse
grep -n 'autopilot' headset.c | head
echo ===; grep -n 'mic_gain' muse_settings.c | head
echo ===; grep -rn 'muse_settings_mic_gain()' --include=*.c --include=*.cpp . | head
echo ===; grep -n 'gain %' muse_voice.c | head -3
